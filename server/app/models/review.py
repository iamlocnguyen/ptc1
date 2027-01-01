"""ORM model for restaurant reviews (`reviews`) with moderation status."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.restaurant import Restaurant
    from server.app.models.user import User


class Review(Base, table=True):
    """User rating (1..5) and comment per restaurant with VISIBLE/HIDDEN moderation."""

    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("user_id", "restaurant_id", name="uq_review_user_restaurant"),
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_reviews_rating_range"),
        CheckConstraint("status IN ('VISIBLE', 'HIDDEN')", name="ck_reviews_status"),
        Index("ix_reviews_restaurant_id", "restaurant_id"),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    user_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    )
    restaurant_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
    )
    rating: int = Field(
        sa_column=Column(SmallInteger, nullable=False),
    )
    comment: Optional[str] = Field(
        default=None,
        sa_column=Column(String(1000), nullable=True),
    )
    status: str = Field(
        default="VISIBLE",
        sa_column=Column(String(20), nullable=False, default="VISIBLE", server_default=text("'VISIBLE'")),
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
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            onupdate=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )

    user: Optional["User"] = Relationship()
    restaurant: Optional["Restaurant"] = Relationship()
