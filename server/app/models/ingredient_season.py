"""ORM model for `ingredient_seasons` (Table 3.33)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, func
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.ingredient import Ingredient
    from server.app.models.season import Season


class IngredientSeason(Base, table=True):
    """Many-to-many junction table between ingredients and seasons (composite PK)."""

    __tablename__ = "ingredient_seasons"

    ingredient_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True),
    )
    season_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("seasons.id", ondelete="CASCADE"), primary_key=True),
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

    ingredient: Optional["Ingredient"] = Relationship(back_populates="season_links")
    season: Optional["Season"] = Relationship(back_populates="ingredient_links")
