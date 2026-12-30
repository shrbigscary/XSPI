"""Licensing: plans, features, subscriptions, licenses and usage records."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, utcnow


class Plan(TimestampMixin, UUIDMixin, Base):
    """A subscription plan, editable by the platform owner at runtime."""

    __tablename__ = "plans"

    code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    price_monthly_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_games: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_team_members: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_api_requests_per_month: Mapped[int] = mapped_column(Integer, default=10000, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    features: Mapped[List["LicenseFeature"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )
    subscriptions: Mapped[List["Subscription"]] = relationship(back_populates="plan")


class LicenseFeature(UUIDMixin, Base):
    """Per-plan feature entitlements (on/off, optional numeric limit)."""

    __tablename__ = "license_features"
    __table_args__ = (UniqueConstraint("plan_id", "feature_key", name="uq_plan_feature"),)

    plan_id: Mapped[str] = mapped_column(
        ForeignKey("plans.id", ondelete="CASCADE"), index=True, nullable=False
    )
    feature_key: Mapped[str] = mapped_column(String(60), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    limit_value: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    plan: Mapped[Plan] = relationship(back_populates="features")


class Subscription(TimestampMixin, UUIDMixin, Base):
    """An organization's subscription. Status is only ever set server-side;
    client-supplied subscription claims are never trusted."""

    __tablename__ = "subscriptions"

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    plan_id: Mapped[str] = mapped_column(ForeignKey("plans.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    current_period_start: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    current_period_end: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    grace_period_end: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    organization = relationship("Organization", backref="subscription", uselist=False)
    plan: Mapped[Plan] = relationship(back_populates="subscriptions")


class License(TimestampMixin, UUIDMixin, Base):
    """Enterprise/offline license keys. Key shown once, stored hashed."""

    __tablename__ = "licenses"

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    key_prefix: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    seats: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    valid_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    issued_by_admin_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class UsageRecord(TimestampMixin, UUIDMixin, Base):
    """Monthly usage counters per organization (e.g. api_requests)."""

    __tablename__ = "usage_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "period_start", "metric", name="uq_usage_metric"),
    )

    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    period_start: Mapped[datetime] = mapped_column(DateTime, nullable=False)  # month start, UTC
    metric: Mapped[str] = mapped_column(String(40), nullable=False)
    value: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    limit_at_period: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
