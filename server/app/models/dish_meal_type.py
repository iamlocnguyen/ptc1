"""ORM model for `dish_meal_types` (Table 3.26)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, func
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.dish import Dish
    from server.app.models.meal_type import MealType


class DishMealType(Base, table=True):
    """Many-to-many junction table between dishes and meal types (composite PK)."""

    __tablename__ = "dish_meal_types"

    dish_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("dishes.id", ondelete="CASCADE"), primary_key=True),
    )
    meal_type_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("meal_types.id", ondelete="CASCADE"), primary_key=True),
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

    dish: Optional["Dish"] = Relationship(back_populates="meal_type_links")
    meal_type: Optional["MealType"] = Relationship(back_populates="dish_links")
