"""ORM model for `ingredients` (Table 3.30)."""
from datetime import datetime, timezone
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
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
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.dish import Dish
    from server.app.models.dish_ingredient import DishIngredient
    from server.app.models.ingredient_allergen import IngredientAllergen
    from server.app.models.ingredient_group import IngredientGroup
    from server.app.models.ingredient_season import IngredientSeason


class Ingredient(Base, table=True):
    """Master catalog of main and secondary ingredients."""

    __tablename__ = "ingredients"
    __table_args__ = (
        Index("ix_ingredients_group_id", "group_id"),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    group_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("ingredient_groups.id", ondelete="SET NULL"), nullable=True),
    )
    name: str = Field(
        sa_column=Column(String(100), nullable=False, unique=True),
    )
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    is_active: bool = Field(
        default=True,
        sa_column=Column(Boolean, nullable=False, default=True, server_default=text("true")),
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

    group: Optional["IngredientGroup"] = Relationship(back_populates="ingredients")
    dish_ingredients: List["DishIngredient"] = Relationship(
        back_populates="ingredient",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    dishes: List["Dish"] = Relationship(
        sa_relationship_kwargs={"secondary": "dish_ingredients", "viewonly": True},
    )
    season_links: List["IngredientSeason"] = Relationship(
        back_populates="ingredient",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    allergen_links: List["IngredientAllergen"] = Relationship(
        back_populates="ingredient",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )

    @property
    def weather_season_id(self) -> Optional[int]:
        """Backward-compatible single season ID derived from ingredient_seasons."""
        if self.season_links:
            return int(self.season_links[0].season_id)
        return None

    @property
    def allergen_group(self) -> Optional[str]:
        """Backward-compatible primary allergen name derived from ingredient_allergens."""
        for link in (self.allergen_links or []):
            if link.allergen is not None:
                return link.allergen.name
        return None
