from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, Index, Column, func
from sqlmodel import Field, Relationship
from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.user import User
    from server.app.models.restaurant import Restaurant


class FavouriteRestaurant(Base, table=True):
    """Bảng quán ăn yêu thích của người dùng (đồng bộ 2 chiều giữa Mobile và Backend)."""
    __tablename__ = "favourite_restaurants"
    __table_args__ = (
        UniqueConstraint("user_id", "restaurant_id", name="uq_user_favourite_restaurant"),
        Index("ix_favourite_restaurants_user_created", "user_id", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    )
    restaurant_id: int = Field(
        sa_column=Column(ForeignKey("restaurants.id", ondelete="CASCADE"), index=True, nullable=False),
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
