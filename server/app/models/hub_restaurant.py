"""ORM model for `hub_restaurants` (Table 3.54)."""
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    func,
    text,
)
from sqlmodel import Field

from server.app.dbs.base import Base


class HubRestaurant(Base, table=True):
    """Precomputed walking distances from a landmark hub to nearby restaurants."""

    __tablename__ = "hub_restaurants"
    __table_args__ = (
        CheckConstraint("walking_distance_m >= 0", name="ck_hub_restaurants_walking_dist"),
        CheckConstraint("walking_duration_s >= 0", name="ck_hub_restaurants_walking_dur"),
        CheckConstraint("straight_distance_m >= 0", name="ck_hub_restaurants_straight_dist"),
        Index("ix_hub_restaurants_restaurant_id", "restaurant_id"),
    )

    hub_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("hubs.id", ondelete="CASCADE"), primary_key=True),
    )
    restaurant_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("restaurants.id", ondelete="CASCADE"), primary_key=True),
    )
    walking_distance_m: Decimal = Field(
        sa_column=Column(Numeric(10, 2), nullable=False),
    )
    walking_duration_s: int = Field(
        sa_column=Column(Integer, nullable=False),
    )
    straight_distance_m: Decimal = Field(
        sa_column=Column(Numeric(10, 2), nullable=False),
    )
    is_fallback: bool = Field(
        default=False,
        sa_column=Column(Boolean, nullable=False, default=False, server_default=text("false")),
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
