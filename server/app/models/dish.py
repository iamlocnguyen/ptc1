from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Float, Boolean, DateTime, ForeignKey, Index, CheckConstraint, Text, text, SmallInteger, Integer, Column
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import Field, Relationship
from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.restaurant import Restaurant
    from server.app.models.favourite_dish import FavouriteDish
    from server.app.models.category import Category
    from server.app.models.ingredient import DishIngredient, Ingredient
    from server.app.models.meal_type import DishMealType, MealType


# Model món ăn thuộc quán ăn
class Dish(Base, table=True):
    """Bảng món ăn (Dish) thuộc sở hữu của Quán ăn (Restaurant)."""
    __tablename__ = "dishes"
    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_dish_price"),
        CheckConstraint("spicy_level >= 0 AND spicy_level <= 3", name="ck_dishes_spicy_level"),
        CheckConstraint("calories IS NULL OR calories >= 0", name="ck_dishes_calories_non_negative"),
        Index("ix_dishes_restaurant_category_id", "restaurant_id", "category_id"),
        Index(
            "ix_dishes_restaurant_best_seller",
            "restaurant_id",
            postgresql_where=text("best_seller = true"),
        ),
        Index("ix_dishes_dietary_tags_gin", "dietary_tags", postgresql_using="gin"),
        Index("ix_dishes_allergens_gin", "allergens", postgresql_using="gin"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    restaurant_id: int = Field(sa_column=Column(ForeignKey("restaurants.id", ondelete="CASCADE"), index=True, nullable=False))
    name: str = Field(sa_type=String(255), nullable=False)
    price: float = Field(sa_type=Float, nullable=False)
    calories: Optional[int] = Field(default=None, sa_type=Integer, nullable=True)
    description: Optional[str] = Field(default=None, sa_type=String(1000), nullable=True)
    image_url: Optional[str] = Field(default=None, sa_type=String(1000), nullable=True)

    # Khóa ngoại trỏ sang ID danh mục trong bảng categories (NULL nếu món chưa phân danh mục)
    category_id: Optional[int] = Field(
        default=None,
        sa_column=Column(ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True),
    )

    spicy_level: int = Field(
        default=0,
        sa_column=Column(SmallInteger, nullable=False, default=0, server_default="0"),
    )
    tags: List[str] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")),
    )
    dietary_tags: List[str] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")),
    )
    allergens: List[str] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")),
    )
    is_available: bool = Field(default=True, sa_column=Column(Boolean, default=True, nullable=False))
    best_seller: bool = Field(
        default=False,
        sa_column=Column(Boolean, default=False, server_default=text("false"), nullable=False),
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False),
    )

    # --- CÁC QUAN HỆ ORM (RELATIONSHIPS) ---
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

    @property
    def category(self) -> Optional[str]:
        return self.parent_category.name if self.parent_category else None

    @property
    def meal_types(self) -> List[str]:
        codes = [mt.code for mt in (self.meal_type_items or []) if mt.code]
        return codes if codes else ["all_day"]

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
        """Ước tính thành phần đa lượng (Protein/Carbs/Fat) dựa trên nhóm nguyên liệu thật của món."""
        from sqlalchemy import inspect as sa_inspect
        from server.app.services.macro_service import estimate_dish_macros

        group_ids = []
        state = sa_inspect(self)
        if "ingredient_items" not in state.unloaded:
            group_ids = [item.group_id for item in (self.ingredient_items or []) if item.group_id is not None]
        return estimate_dish_macros(
            calories=self.calories,
            ingredient_group_ids=group_ids,
            category_id=self.category_id,
        )
