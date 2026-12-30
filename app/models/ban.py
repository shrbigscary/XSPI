"""Bans and appeals."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin
from app.models.enums import AppealStatus, BanIssuerType, BanType


class Ban(TimestampMixin, UUIDMixin, Base):
    """A game-scoped ban. Enforced server-side at authentication,
    session validation and networking (Photon) validation."""

    __tablename__ = "bans"

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    player_id: Mapped[str] = mapped_column(
        ForeignKey("game_players.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ban_type: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    internal_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    issued_by_type: Mapped[str] = mapped_column(String(20), nullable=False)
    issued_by_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    issued_by_admin_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)  # null = permanent
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    revoked_by_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    revoked_by_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    revoke_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    appeal_status: Mapped[str] = mapped_column(
        String(20), default=AppealStatus.PENDING.value, nullable=False
    )

    appeals: Mapped[list["BanAppeal"]] = relationship(
        back_populates="ban", cascade="all, delete-orphan"
    )

    @property
    def is_active(self) -> bool:
        from app.db.base import utcnow

        if self.revoked_at is not None:
            return False
        if self.ban_type == BanType.PERMANENT.value:
            return True
        return self.expires_at is not None and self.expires_at > utcnow()


class BanAppeal(TimestampMixin, UUIDMixin, Base):
    """Player-submitted appeal; resolved by the game's organization."""

    __tablename__ = "ban_appeals"
    __table_args__ = (UniqueConstraint("ban_id", name="uq_appeal_per_ban"),)

    ban_id: Mapped[str] = mapped_column(
        ForeignKey("bans.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    contact: Mapped[Optional[str]] = mapped_column(String(190), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=AppealStatus.PENDING.value, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resolved_by_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    resolution_note: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    ban: Mapped[Ban] = relationship(back_populates="appeals")
