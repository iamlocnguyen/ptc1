"""ORM model for `dish_ingredients` (Table 3.31)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Index, func, text
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.dish import Dish
    from server.app.models.ingredient import Ingredient


class DishIngredient(Base, table=True):
    """Many-to-many junction table between dishes and ingredients (composite PK)."""

    __tablename__ = "dish_ingredients"
    __table_args__ = (
        Index("ix_dish_ingredients_ingredient_id", "ingredient_id"),
    )

    dish_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("dishes.id", ondelete="CASCADE"), primary_key=True),
    )
    ingredient_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True),
    )
    is_main: bool = Field(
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

    dish: Optional["Dish"] = Relationship(back_populates="dish_ingredients")
    ingredient: Optional["Ingredient"] = Relationship(back_populates="dish_ingredients")
