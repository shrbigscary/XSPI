"""FastAPI dependencies: authentication, authorization, tenant isolation.

Tenant isolation contract (enforced here, not in the frontend):
- Dashboard endpoints resolve the caller's membership in the target
  organization; a non-member gets 404 (existence is never leaked).
- Game sub-resources are always fetched through the org-owned game, so a
  member of org A can never address org B's players, sessions, events or bans.
- Game-client endpoints authenticate with short-lived game-audience JWTs that
  carry (oid, gid, pid, sid) issued by the backend — a client can never claim
  another tenant because the claims are signed.
- Game-server endpoints authenticate with the game's API key (hashed compare).
- Platform endpoints use a separate platform-audience JWT; customer tokens are
  rejected before touching any admin logic.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from fastapi import Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import security
from app.core.errors import ApiError, not_found
from app.core.rate_limit import client_ip
from app.database import get_db, utcnow
from app.models import (
    Ban, Game, GameApiKey, GamePlayer, GameSession, Organization,
    OrganizationMember, PlatformAdmin, User,
)

# ---------------------------------------------------------------------------
# Permission matrices
# ---------------------------------------------------------------------------

ORG_ROLE_PERMISSIONS: dict[str, set[str]] = {
    "owner": {
        "games:read", "games:write", "games:delete", "config:read", "config:write",
        "credentials:manage", "members:read", "members:manage", "security:read",
        "security:manage", "bans:read", "bans:manage", "usage:read", "org:manage",
        "audit:read",
    },
    "admin": {
        "games:read", "games:write", "games:delete", "config:read", "config:write",
        "credentials:manage", "members:read", "members:manage", "security:read",
        "security:manage", "bans:read", "bans:manage", "usage:read", "org:manage",
        "audit:read",
    },
    "developer": {
        "games:read", "games:write", "config:read", "config:write",
        "credentials:manage", "members:read", "security:read", "security:manage",
        "bans:read", "usage:read",
    },
    "security_analyst": {
        "games:read", "config:read", "members:read", "security:read",
        "security:manage", "bans:read", "bans:manage", "usage:read",
    },
    "read_only": {
        "games:read", "config:read", "members:read", "security:read",
        "bans:read", "usage:read",
    },
}

PLATFORM_ROLE_PERMISSIONS: dict[str, set[str]] = {
    "super_admin": {
        "orgs:read", "orgs:write", "games:read", "plans:read", "plans:write",
        "subscriptions:read", "subscriptions:write", "licenses:read",
        "licenses:write", "security:read", "audit:read", "maintenance:run",
    },
    "security_ops": {
        "orgs:read", "games:read", "security:read", "audit:read", "maintenance:run",
    },
    "support": {
        "orgs:read", "games:read", "subscriptions:read", "subscriptions:write",
    },
    "billing": {
        "orgs:read", "plans:read", "plans:write", "subscriptions:read",
        "subscriptions:write", "licenses:read", "licenses:write",
    },
}


def _bearer_token(request: Request) -> str:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "unauthorized",
                       "Missing bearer token.")
    return header[7:].strip()


# ---------------------------------------------------------------------------
# Dashboard (developer) authentication
# ---------------------------------------------------------------------------

def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    try:
        claims = security.decode_token(_bearer_token(request),
                                       security.AUD_DASHBOARD)
    except security.TokenError as exc:
        code = exc.args[0] if exc.args else "invalid_token"
        raise ApiError(status.HTTP_401_UNAUTHORIZED, code,
                       "Authentication failed.") from exc
    user = db.get(User, int(claims.get("sub", 0)))
    if user is None or user.status != "active":
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "unauthorized",
                       "Account is not active.")
    return user


@dataclass
class OrgAccess:
    org: Organization
    member: OrganizationMember
    role: str

    def has(self, perm: str) -> bool:
        return perm in ORG_ROLE_PERMISSIONS.get(self.role, set())


def org_access_for(db: Session, user: User, org_id: int) -> OrgAccess:
    """Resolve and verify a user's membership in an organization (404 if not
    a member — existence is never leaked across tenants)."""
    member = db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == user.id,
        )
    ).scalar_one_or_none()
    # 404 (not 403) so membership in other orgs is never revealed.
    if member is None:
        raise not_found("Organization")
    org = db.get(Organization, org_id)
    if org is None:
        raise not_found("Organization")
    return OrgAccess(org=org, member=member, role=member.role)


# Backwards-compatible alias used inside this module.
_org_access_for = org_access_for


def get_org_access(
    organization_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrgAccess:
    """Org access for routes with {organization_id} in the path."""
    return _org_access_for(db, user, organization_id)


def get_org_access_query(
    orgId: int = Query(..., description="Organization workspace id"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrgAccess:
    """Org access with org_id as a query parameter (flat routes)."""
    return _org_access_for(db, user, orgId)


def require_org_permission(perm: str):
    def _dep(access: OrgAccess = Depends(get_org_access)) -> OrgAccess:
        if not access.has(perm):
            raise ApiError(status.HTTP_403_FORBIDDEN, "forbidden",
                           "Your role does not permit this action.")
        return access
    return _dep


def require_org_permission_query(perm: str):
    def _dep(access: OrgAccess = Depends(get_org_access_query)) -> OrgAccess:
        if not access.has(perm):
            raise ApiError(status.HTTP_403_FORBIDDEN, "forbidden",
                           "Your role does not permit this action.")
        return access
    return _dep


@dataclass
class GameAccess:
    game: Game
    access: OrgAccess

    @property
    def org(self) -> Organization:
        return self.access.org


def get_game_access(
    game_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GameAccess:
    """Resolve a game and verify the caller's org owns it (else 404)."""
    game = db.get(Game, game_id)
    if game is None or game.status == "deleted":
        raise not_found("Game")
    access = _org_access_for(db, user, game.organization_id)
    return GameAccess(game=game, access=access)


def require_game_permission(perm: str):
    def _dep(game_access: GameAccess = Depends(get_game_access)) -> GameAccess:
        if not game_access.access.has(perm):
            raise ApiError(status.HTTP_403_FORBIDDEN, "forbidden",
                           "Your role does not permit this action.")
        return game_access
    return _dep


# ---------------------------------------------------------------------------
# Game client (Unity SDK) authentication
# ---------------------------------------------------------------------------

@dataclass
class GameAuthContext:
    session: GameSession
    player: GamePlayer
    game: Game
    org_id: int
    ip: str
    db: Session


def get_game_auth_context(
    request: Request,
    db: Session = Depends(get_db),
) -> GameAuthContext:
    try:
        claims = security.decode_token(_bearer_token(request), security.AUD_GAME)
    except security.TokenError as exc:
        code = exc.args[0] if exc.args else "invalid_token"
        raise ApiError(status.HTTP_401_UNAUTHORIZED, code,
                       "Authentication failed.") from exc
    session = db.get(GameSession, int(claims.get("sid", 0)))
    if session is None:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "session_invalid",
                       "Session no longer exists.")
    if session.status == "revoked":
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "session_revoked",
                       "Session was revoked.")
    if session.status == "disconnected":
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "session_disconnected",
                       "Session was disconnected by the security engine.")
    if session.expires_at <= utcnow():
        session.status = "expired"
        db.commit()
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "session_expired",
                       "Session expired.")
    game = db.get(Game, session.game_id)
    player = db.get(GamePlayer, session.player_id)
    if game is None or player is None or game.status != "active":
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "session_invalid",
                       "Session no longer valid.")
    # Signed claims must match the stored session (token/session binding).
    if claims.get("pid") != player.id or claims.get("gid") != game.id:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "session_invalid",
                       "Session does not match token.")
    if session.needs_reauth:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "reauth_required",
                       "Reauthentication required by the security engine.")
    return GameAuthContext(session=session, player=player, game=game,
                           org_id=game.organization_id, ip=client_ip(request),
                           db=db)


# ---------------------------------------------------------------------------
# Game server (customer's dedicated server) authentication
# ---------------------------------------------------------------------------

@dataclass
class ServerKeyContext:
    api_key: GameApiKey
    game: Game
    org_id: int


def get_server_api_key(
    request: Request,
    db: Session = Depends(get_db),
) -> ServerKeyContext:
    full_key = request.headers.get("x-xspi-server-key", "")
    if not full_key.startswith("xgk_") or "." not in full_key:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "unauthorized",
                       "Missing or malformed server API key.")
    key_id = full_key.split(".", 1)[0][len("xgk_"):]
    api_key = db.execute(
        select(GameApiKey).where(GameApiKey.key_id == key_id)
    ).scalar_one_or_none()
    if api_key is None or api_key.revoked_at is not None:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "unauthorized",
                       "Invalid server API key.")
    if security.sha256_hex(full_key) != api_key.secret_hash:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "unauthorized",
                       "Invalid server API key.")
    game = db.get(Game, api_key.game_id)
    if game is None or game.status != "active":
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "unauthorized",
                       "Game is not active.")
    api_key.last_used_at = utcnow()
    db.commit()
    return ServerKeyContext(api_key=api_key, game=game,
                            org_id=game.organization_id)


# ---------------------------------------------------------------------------
# Platform owner administration
# ---------------------------------------------------------------------------

@dataclass
class PlatformAdminContext:
    admin: PlatformAdmin
    role: str

    def has(self, perm: str) -> bool:
        return perm in PLATFORM_ROLE_PERMISSIONS.get(self.role, set())


def get_platform_admin(
    request: Request,
    db: Session = Depends(get_db),
) -> PlatformAdminContext:
    try:
        claims = security.decode_token(_bearer_token(request), security.AUD_PLATFORM)
    except security.TokenError as exc:
        code = exc.args[0] if exc.args else "invalid_token"
        raise ApiError(status.HTTP_401_UNAUTHORIZED, code,
                       "Authentication failed.") from exc
    admin = db.get(PlatformAdmin, int(claims.get("sub", 0)))
    if admin is None or not admin.is_active:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "unauthorized",
                       "Administrator account is not active.")
    return PlatformAdminContext(admin=admin, role=admin.role)


def require_platform_permission(perm: str):
    def _dep(ctx: PlatformAdminContext = Depends(get_platform_admin)) -> PlatformAdminContext:
        if not ctx.has(perm):
            raise ApiError(status.HTTP_403_FORBIDDEN, "forbidden",
                           "Your platform role does not permit this action.")
        return ctx
    return _dep


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def get_active_ban(db: Session, game_id: int, player_id: int) -> Optional[Ban]:
    """Return the currently-effective ban for a player in a game, if any."""
    now = utcnow()
    ban = db.execute(
        select(Ban).where(
            Ban.game_id == game_id,
            Ban.player_id == player_id,
            Ban.active.is_(True),
        ).order_by(Ban.id.desc())
    ).scalars().first()
    if ban is None:
        return None
    if ban.ban_type == "temporary" and ban.expires_at is not None and ban.expires_at <= now:
        # Lazily expire; no background worker needed on PythonAnywhere free.
        ban.active = False
        db.commit()
        return None
    return ban
