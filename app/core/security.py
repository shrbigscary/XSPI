"""Cryptographic primitives.

- Passwords: Argon2id with per-hash random salt (argon2-cffi PasswordHasher).
- API credentials: 256-bit urlsafe secrets; stored as SHA-256 digests.
- JWTs: HS256, signed server-side only. Private signing material never
  leaves the backend — clients only ever hold short-lived tokens.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

from app.core.config import settings
from app.core.errors import AuthenticationError

# --- Password hashing (Argon2id) ------------------------------------------

_password_hasher = PasswordHasher(
    time_cost=settings.argon2_time_cost,
    memory_cost=settings.argon2_memory_cost,
    parallelism=settings.argon2_parallelism,
)


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


# --- Secure random & digests ------------------------------------------------


def generate_secret(prefix: str = "", nbytes: int = 32) -> str:
    """Cryptographically secure random urlsafe token, optionally prefixed."""
    token = secrets.token_urlsafe(nbytes)
    return f"{prefix}{token}" if prefix else token


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


# --- JWT ---------------------------------------------------------------------

TOKEN_AUD_DEVELOPER = "xspi.dashboard"
TOKEN_AUD_GAME = "xspi.game"
TOKEN_AUD_ADMIN = "xspi.platform"
TOKEN_AUD_PHOTON = "xspi.photon"


def _encode(payload: Dict[str, Any]) -> str:
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_jwt(
    *,
    subject: str,
    audience: str,
    lifetime_seconds: int,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> tuple[str, datetime]:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=lifetime_seconds)
    payload: Dict[str, Any] = {
        "iss": settings.jwt_issuer,
        "sub": subject,
        "aud": audience,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    if extra_claims:
        payload.update(extra_claims)
    return _encode(payload), expires_at


def decode_jwt(token: str, *, audience: str) -> Dict[str, Any]:
    """Verify signature, expiry, issuer and audience. Raises on any mismatch."""
    try:
        return jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            audience=audience,
            issuer=settings.jwt_issuer,
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Token expired.", code="TOKEN_EXPIRED") from exc
    except jwt.InvalidAudienceError as exc:
        raise AuthenticationError("Invalid token audience.", code="TOKEN_INVALID") from exc
    except jwt.InvalidIssuerError as exc:
        raise AuthenticationError("Invalid token issuer.", code="TOKEN_INVALID") from exc
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Invalid token.", code="TOKEN_INVALID") from exc


# --- Photon credential (short-lived, HMAC-signed, webhook-verifiable) --------
# Photon's custom authentication webhook forwards client-supplied parameters
# to our endpoint; the credential proves session authenticity without any
# shared secret living on the client.


def create_photon_credential(
    *, game_id: str, player_id: str, session_id: str
) -> tuple[str, datetime]:
    """Short-lived signed credential for Photon custom auth.

    Format: base64url(json_payload).hex(hmac_sha256(payload))
    The Unity SDK passes it as an auth parameter; Photon relays it to
    /integrations/photon/validate where the signature is verified.
    """
    import base64
    import json as _json

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=settings.photon_credential_seconds)
    payload = {
        "gid": game_id,
        "pid": player_id,
        "sid": session_id,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    # DB layer stores naive-UTC; return the same for consistency.
    expires_at = expires_at.replace(tzinfo=None)
    body = base64.urlsafe_b64encode(_json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    sig = hmac.new(settings.jwt_secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}", expires_at


def verify_photon_credential(credential: str) -> Optional[Dict[str, Any]]:
    """Return claims if the credential signature and expiry are valid, else None."""
    import base64
    import json as _json

    if not credential or credential.count(".") != 1:
        return None
    body, sig = credential.split(".", 1)
    expected = hmac.new(settings.jwt_secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        padded = body + "=" * (-len(body) % 4)
        claims = _json.loads(base64.urlsafe_b64decode(padded.encode()))
    except Exception:
        return None
    if int(claims.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
        return None
    return claims
