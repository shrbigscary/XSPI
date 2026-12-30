"""Games, per-game configuration, versions, API credentials and integrations."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, utcnow
from app.models.enums import (
    ApiKeyScope,
    GameStatus,
    IntegrationKind,
    IntegrationProvider,
    VersionStatus,
)


class Game(TimestampMixin, UUIDMixin, Base):
    """A registered game inside one organization (tenant)."""

    __tablename__ = "games"
    __table_args__ = (UniqueConstraint("organization_id", "slug", name="uq_game_slug"),)

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(140), nullable=False)
    engine: Mapped[str] = mapped_column(String(60), default="unity", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Public identifier shipped inside the Unity client. It is NOT a secret.
    public_client_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=GameStatus.ACTIVE.value, nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    configuration: Mapped[Optional["GameConfiguration"]] = relationship(
        back_populates="game", uselist=False, cascade="all, delete-orphan"
    )
    versions: Mapped[List["GameVersion"]] = relationship(
        back_populates="game", cascade="all, delete-orphan"
    )
    api_keys: Mapped[List["GameApiKey"]] = relationship(
        back_populates="game", cascade="all, delete-orphan"
    )
    integrations: Mapped[List["GameIntegration"]] = relationship(
        back_populates="game", cascade="all, delete-orphan"
    )

    @property
    def is_active(self) -> bool:
        return self.status == GameStatus.ACTIVE.value


class GameConfiguration(UUIDMixin, Base):
    """Security/rate-limit/risk policy for one game. Customer-editable."""

    __tablename__ = "game_configurations"

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    # --- Challenge / nonce -------------------------------------------------
    nonce_ttl_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    # --- Sessions ------------------------------------------------------------
    heartbeat_interval_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    session_idle_timeout_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    # --- RPC monitoring --------------------------------------------------------
    rpc_calls_per_minute_limit: Mapped[int] = mapped_column(Integer, default=600, nullable=False)
    rpc_burst_limit: Mapped[int] = mapped_column(Integer, default=150, nullable=False)
    # --- Risk scoring thresholds (0-100) ----------------------------------------
    risk_threshold_flag: Mapped[int] = mapped_column(Integer, default=35, nullable=False)
    risk_threshold_reauth: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    risk_threshold_revoke: Mapped[int] = mapped_column(Integer, default=80, nullable=False)
    risk_threshold_temp_ban: Mapped[int] = mapped_column(Integer, default=95, nullable=False)
    # --- Automated responses ------------------------------------------------------
    auto_temp_ban_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auto_temp_ban_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    # Automatic PERMANENT bans are never issued from a single client-side
    # signal. Requires >= N distinct strong signals within the window.
    auto_permanent_ban_min_signals: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    auto_permanent_ban_signal_window_minutes: Mapped[int] = mapped_column(
        Integer, default=120, nullable=False
    )
    # --- Integrity -----------------------------------------------------------------
    require_supported_version: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_unverified_integrity_reports: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    extra_settings: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, onupdate=utcnow, default=utcnow)

    game: Mapped[Game] = relationship(back_populates="configuration")


class GameVersion(TimestampMixin, UUIDMixin, Base):
    """A supported client version. Unknown/blocked versions are rejected."""

    __tablename__ = "game_versions"
    __table_args__ = (UniqueConstraint("game_id", "version", name="uq_game_version"),)

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=VersionStatus.SUPPORTED.value, nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    game: Mapped[Game] = relationship(back_populates="versions")


class GameApiKey(TimestampMixin, UUIDMixin, Base):
    """Server-side credential. Secret shown ONCE at creation; stored hashed."""

    __tablename__ = "game_api_keys"

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    scope: Mapped[str] = mapped_column(String(20), default=ApiKeyScope.SERVER.value, nullable=False)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    game: Mapped[Game] = relationship(back_populates="api_keys")


class GameIntegration(TimestampMixin, UUIDMixin, Base):
    """Per-game identity/networking provider configuration.

    identity kind:  provider used to authenticate players (device, meta_quest).
    networking kind: e.g. photon — credentials Photon relays to our webhook.

    Secrets (e.g. Meta app secret) live ONLY here on the server and are
    masked in every API response.
    """

    __tablename__ = "game_integrations"
    __table_args__ = (
        UniqueConstraint("game_id", "kind", "provider", name="uq_game_integration"),
    )

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    config: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    game: Mapped[Game] = relationship(back_populates="integrations")
