"""Game players, sessions, devices, auth challenges and refresh tokens."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, utcnow
from app.models.enums import (
    ChallengeStatus,
    IntegrationProvider,
    PlayerStatus,
    RefreshOwnerType,
    SessionState,
)

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.game import Game


class GamePlayer(TimestampMixin, UUIDMixin, Base):
    """A player identity inside one game. Tenant-scoped via game -> organization."""

    __tablename__ = "game_players"
    __table_args__ = (
        UniqueConstraint("game_id", "provider", "provider_player_id", name="uq_game_player"),
    )

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    provider_player_id: Mapped[str] = mapped_column(String(190), nullable=False)
    display_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=PlayerStatus.ACTIVE.value, nullable=False)
    risk_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    sessions: Mapped[List["GameSession"]] = relationship(
        back_populates="player", cascade="all, delete-orphan"
    )
    devices: Mapped[List["PlayerDevice"]] = relationship(
        back_populates="player", cascade="all, delete-orphan"
    )


class PlayerDevice(TimestampMixin, UUIDMixin, Base):
    """Devices (fingerprints) a player has been seen on."""

    __tablename__ = "player_devices"
    __table_args__ = (
        UniqueConstraint("game_id", "player_id", "fingerprint", name="uq_player_device"),
    )

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    player_id: Mapped[str] = mapped_column(
        ForeignKey("game_players.id", ondelete="CASCADE"), index=True, nullable=False
    )
    fingerprint: Mapped[str] = mapped_column(String(190), nullable=False)
    platform: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    player: Mapped[GamePlayer] = relationship(back_populates="devices")


class GameSession(TimestampMixin, UUIDMixin, Base):
    """A live player session in a game client."""

    __tablename__ = "game_sessions"

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    player_id: Mapped[str] = mapped_column(
        ForeignKey("game_players.id", ondelete="CASCADE"), index=True, nullable=False
    )
    state: Mapped[str] = mapped_column(String(30), default=SessionState.ACTIVE.value, nullable=False)
    game_version: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    device_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("player_devices.id", ondelete="SET NULL"), nullable=True
    )
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_heartbeat_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    revoked_reason: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)

    player: Mapped[GamePlayer] = relationship(back_populates="sessions")
    game: Mapped["Game"] = relationship("Game", lazy="joined", innerjoin=True, viewonly=True)
    rpc_events_window: Mapped[List["RpcEvent"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )

    @property
    def is_live(self) -> bool:
        return self.state == SessionState.ACTIVE.value and self.revoked_at is None

    @property
    def is_expired(self) -> bool:
        return self.expires_at is not None and self.expires_at < utcnow()


class RpcEvent(UUIDMixin, Base):
    """Aggregated heartbeat sample used for RPC rate monitoring.

    One row per heartbeat: how many RPCs the client observed during the
    sample window. The backend never sees raw realtime traffic.
    """

    __tablename__ = "rpc_events"

    session_id: Mapped[str] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rpc_count: Mapped[int] = mapped_column(Integer, nullable=False)
    window_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True, nullable=False)

    session: Mapped[GameSession] = relationship(back_populates="rpc_events_window")


class AuthChallenge(TimestampMixin, UUIDMixin, Base):
    """Single-use authentication nonce (stored SHA-256 hashed)."""

    __tablename__ = "auth_challenges"

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    player_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("game_players.id", ondelete="SET NULL"), nullable=True
    )
    nonce_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=ChallengeStatus.PENDING.value, nullable=False)
    verify_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    consumed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    @property
    def is_expired(self) -> bool:
        return self.expires_at < utcnow()


class RefreshToken(UUIDMixin, Base):
    """Opaque refresh token (stored hashed) with rotation-family reuse detection.

    Used both for dashboard users (owner_type=user) and in-game sessions
    (owner_type=game_session). Every rotation records the successor token;
    presenting an already-rotated token revokes the whole family.
    """

    __tablename__ = "refresh_tokens"

    owner_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    game_session_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    family_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    generation: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    revoked_reason: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    replaced_by_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)


class ActionToken(UUIDMixin, Base):
    """Single-use out-of-band token: email verification, password reset, invites."""

    __tablename__ = "action_tokens"

    kind: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    organization_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    consumed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
