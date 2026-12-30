"""Security events, sessions, integrity checks, actions and risk history."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, utcnow
from app.models.enums import (
    EvidenceSource,
    IntegrityResult,
    SecuritySeverity,
)


class SecurityEvent(UUIDMixin, Base):
    """Immutable security telemetry row. Tenant-scoped by organization_id."""

    __tablename__ = "security_events"

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    game_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=True
    )
    player_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    event_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(12), default=SecuritySeverity.INFO.value, nullable=False)
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    risk_delta: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True, nullable=False)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class SecuritySession(TimestampMixin, UUIDMixin, Base):
    """Security view of one game session: risk score, flags, restrictions."""

    __tablename__ = "security_sessions"

    game_session_id: Mapped[str] = mapped_column(
        ForeignKey("game_sessions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    player_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    risk_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    restricted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    flags: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    last_evaluated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class IntegrityCheck(UUIDMixin, Base):
    """Result of one integrity/attestation report.

    evidence_source strictly separates client claims from platform-backed
    attestation and server-verified proof. A client_reported pass is never
    treated as a clean-device guarantee.
    """

    __tablename__ = "integrity_checks"

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    player_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    platform: Mapped[str] = mapped_column(String(40), nullable=False)
    game_version: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    build_id: Mapped[Optional[str]] = mapped_column(String(190), nullable=True)
    result: Mapped[str] = mapped_column(String(20), default=IntegrityResult.UNKNOWN.value, nullable=False)
    evidence_source: Mapped[str] = mapped_column(
        String(30), default=EvidenceSource.CLIENT_REPORTED.value, nullable=False
    )
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True, nullable=False)


class SecurityAction(UUIDMixin, Base):
    """A response the risk engine (or an administrator) executed."""

    __tablename__ = "security_actions"

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    game_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    player_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    action: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    trigger_event_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    automatic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    issued_by_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    issued_by_admin_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="executed", nullable=False)
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True, nullable=False)


class RiskScoreHistory(UUIDMixin, Base):
    """Append-only risk score changes for players/sessions."""

    __tablename__ = "risk_score_history"

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.id", ondelete="CASCADE"), index=True, nullable=False
    )
    player_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    session_id: Mapped[Optional[str]] = mapped_column(String(36), index=True, nullable=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True, nullable=False)
