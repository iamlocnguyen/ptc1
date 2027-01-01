"""ORM model for user favourite restaurants (`favourite_restaurants`)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, func
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.restaurant import Restaurant
    from server.app.models.user import User


class FavouriteRestaurant(Base, table=True):
    """Many-to-many table storing restaurants saved as favourites by a user (composite PK)."""

    __tablename__ = "favourite_restaurants"

    user_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    )
    restaurant_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("restaurants.id", ondelete="CASCADE"), primary_key=True),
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
