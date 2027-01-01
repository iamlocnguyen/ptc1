"""ORM model for user interaction history (`user_history`)."""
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
    String,
    func,
)
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.dish import Dish
    from server.app.models.restaurant import Restaurant
    from server.app.models.user import User
    from server.app.models.weather_label import WeatherLabel


class UserHistory(Base, table=True):
    """Tracks user views, clicks, favourites, and search events with weather context."""

    __tablename__ = "user_history"
    __table_args__ = (
        CheckConstraint(
            "action_type IN ('VIEW_RESTAURANT', 'VIEW_DISH', 'CLICK', 'FAVORITE', 'SEARCH')",
            name="ck_user_history_action_type",
        ),
        Index("ix_user_history_user_created", "user_id", "created_at"),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    user_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    )
    action_type: str = Field(
        sa_column=Column(String(30), nullable=False),
    )
    restaurant_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=True),
    )
    dish_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("dishes.id", ondelete="CASCADE"), nullable=True),
    )
    search_query: Optional[str] = Field(
        default=None,
        sa_column=Column(String(255), nullable=True),
    )
    weather_label_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("weather_labels.id", ondelete="SET NULL"), nullable=True),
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

    user: Optional["User"] = Relationship()
    restaurant: Optional["Restaurant"] = Relationship()
    dish: Optional["Dish"] = Relationship()
    weather_label_ref: Optional["WeatherLabel"] = Relationship()

    @property
    def weather_label(self) -> Optional[str]:
        return self.weather_label_ref.code if self.weather_label_ref else None
