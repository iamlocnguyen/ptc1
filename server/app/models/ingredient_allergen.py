"""ORM model for `ingredient_allergens` (Table 3.35)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, func
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.allergen import Allergen
    from server.app.models.ingredient import Ingredient


class IngredientAllergen(Base, table=True):
    """Many-to-many junction table mapping ingredients to allergen groups."""

    __tablename__ = "ingredient_allergens"

    ingredient_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True),
    )
    allergen_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("allergens.id", ondelete="CASCADE"), primary_key=True),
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

    ingredient: Optional["Ingredient"] = Relationship(back_populates="allergen_links")
    allergen: Optional["Allergen"] = Relationship(back_populates="ingredient_links")
