"""ORM model for dishes (`dishes`) with allergen verification and normalized links."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlmodel import Field, Relationship

from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.category import Category
    from server.app.models.dietary_type import DietaryType, DishDietaryType
    from server.app.models.favourite_dish import FavouriteDish
    from server.app.models.ingredient import DishIngredient, Ingredient
    from server.app.models.meal_type import DishMealType, MealType
    from server.app.models.restaurant import Restaurant
    from server.app.models.tag import DishTag, Tag


class Dish(Base, table=True):
    """Dish menu item belonging to a restaurant."""

    __tablename__ = "dishes"
    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_dish_price"),
        CheckConstraint("calories IS NULL OR calories >= 0", name="ck_dishes_calories_non_negative"),
        Index("ix_dishes_restaurant_id", "restaurant_id"),
        Index("ix_dishes_category_id", "category_id"),
        Index("ix_dishes_is_active", "is_active"),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    restaurant_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
    )
    category_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True),
    )
    name: str = Field(sa_column=Column(String(255), nullable=False))
    price: Decimal = Field(sa_column=Column(Numeric(12, 0), nullable=False))
    calories: Optional[int] = Field(default=None, sa_column=Column(Integer, nullable=True))
    description: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    image_url: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    allergen_verified: bool = Field(
        default=False,
        sa_column=Column(Boolean, nullable=False, default=False, server_default=text("false")),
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

    restaurant: Optional["Restaurant"] = Relationship(back_populates="dishes")
    parent_category: Optional["Category"] = Relationship(back_populates="dishes")
    favourite_users: List["FavouriteDish"] = Relationship(
        back_populates="dish",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    dish_ingredients: List["DishIngredient"] = Relationship(
        back_populates="dish",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    ingredient_items: List["Ingredient"] = Relationship(
        sa_relationship_kwargs={"secondary": "dish_ingredients", "viewonly": True},
    )
    meal_type_links: List["DishMealType"] = Relationship(
        back_populates="dish",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    meal_type_items: List["MealType"] = Relationship(
        sa_relationship_kwargs={"secondary": "dish_meal_types", "viewonly": True},
    )
    tag_links: List["DishTag"] = Relationship(
        back_populates="dish",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    tag_items: List["Tag"] = Relationship(
        sa_relationship_kwargs={"secondary": "dish_tags", "viewonly": True},
    )
    dietary_links: List["DishDietaryType"] = Relationship(
        back_populates="dish",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    dietary_items: List["DietaryType"] = Relationship(
        sa_relationship_kwargs={"secondary": "dish_dietary_types", "viewonly": True},
    )

    @property
    def is_available(self) -> bool:
        """Backward-compatible alias for `is_active`."""
        return self.is_active

    @is_available.setter
    def is_available(self, value: bool) -> None:
        self.is_active = bool(value)

    @property
    def spicy_level(self) -> int:
        """Backward-compatible default for legacy clients."""
        return 0

    @property
    def best_seller(self) -> bool:
        """Backward-compatible default for legacy clients."""
        return False

    @property
    def category(self) -> Optional[str]:
        return self.parent_category.name if self.parent_category else None

    @property
    def meal_types(self) -> List[str]:
        return [mt.code for mt in (self.meal_type_items or []) if mt.code]

    @property
    def tags(self) -> List[str]:
        return [t.name for t in (self.tag_items or []) if t.name]

    @property
    def dietary_tags(self) -> List[str]:
        return [dt.code for dt in (self.dietary_items or []) if dt.code]

    @property
    def allergens(self) -> List[str]:
        """Derived allergen names from linked ingredients."""
        seen = set()
        result: List[str] = []
        for di in (self.dish_ingredients or []):
            ing = di.ingredient
            if not ing:
                continue
            for ia in (ing.allergen_links or []):
                if ia.allergen and ia.allergen.name not in seen:
                    seen.add(ia.allergen.name)
                    result.append(ia.allergen.name)
        return result

    @property
    def ingredients(self) -> List[str]:
        if self.dish_ingredients:
            return [di.ingredient.name for di in self.dish_ingredients if di.ingredient]
        return [i.name for i in (self.ingredient_items or [])]

    @property
    def main_ingredients(self) -> List[str]:
        return [di.ingredient.name for di in (self.dish_ingredients or []) if di.ingredient and di.is_main]

    @property
    def sub_ingredients(self) -> List[str]:
        return [di.ingredient.name for di in (self.dish_ingredients or []) if di.ingredient and not di.is_main]

    @property
    def macro_estimate(self) -> Optional[dict]:
        """Estimate macronutrients from linked ingredient groups and calories."""
        from sqlalchemy import inspect as sa_inspect
        from server.app.services.catalog.macro_service import estimate_dish_macros

        group_ids = []
        state = sa_inspect(self)
        if "ingredient_items" not in state.unloaded:
            group_ids = [item.group_id for item in (self.ingredient_items or []) if item.group_id is not None]
        return estimate_dish_macros(
            calories=self.calories,
            ingredient_group_ids=group_ids,
            category_id=self.category_id,
        )
