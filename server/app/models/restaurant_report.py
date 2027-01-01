"""ORM model for restaurant inaccuracy reports (`restaurant_reports`)."""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlmodel import Field

from server.app.dbs.base import Base


class RestaurantReport(Base, table=True):
    """User-submitted report for closed restaurants, wrong info, or food safety issues."""

    __tablename__ = "restaurant_reports"
    __table_args__ = (
        CheckConstraint(
            "report_type IN ('CLOSED', 'WRONG_INFO', 'FOOD_SAFETY', 'OTHER')",
            name="ck_restaurant_reports_type",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'RESOLVED', 'REJECTED')",
            name="ck_restaurant_reports_status",
        ),
        Index("ix_restaurant_reports_status_created", "status", "created_at"),
        Index(
            "uq_restaurant_reports_pending_user",
            "user_id",
            "restaurant_id",
            "report_type",
            unique=True,
            postgresql_where=text("status = 'PENDING' AND user_id IS NOT NULL"),
        ),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    restaurant_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
    )
    user_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    report_type: str = Field(
        default="CLOSED",
        sa_column=Column(String(50), nullable=False, default="CLOSED", server_default=text("'CLOSED'")),
    )
    note: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    status: str = Field(
        default="PENDING",
        sa_column=Column(String(20), nullable=False, default="PENDING", server_default=text("'PENDING'")),
    )
    resolved_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    resolved_by: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("admins.id", ondelete="SET NULL"), nullable=True),
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )
