"""Repository for `dishes`, normalized dish junction tables, and `favourite_dishes`."""
from typing import Dict, List, Optional, Sequence, Set, Tuple

from sqlalchemy import delete, distinct, exists, func, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from server.app.models.allergen import Allergen
from server.app.models.category import Category
from server.app.models.dietary_type import DietaryType
from server.app.models.dish import Dish
from server.app.models.dish_dietary_type import DishDietaryType
from server.app.models.dish_ingredient import DishIngredient
from server.app.models.dish_meal_type import DishMealType
from server.app.models.dish_tag import DishTag
from server.app.models.favourite_dish import FavouriteDish
from server.app.models.ingredient import Ingredient
from server.app.models.ingredient_allergen import IngredientAllergen
from server.app.models.meal_type import MealType
from server.app.models.restaurant import Restaurant
from server.app.models.tag import Tag
from server.app.repositories.base_repository import BaseRepository


class DishRepository(BaseRepository[Dish]):
    """Data-access layer for menu dishes, dish junctions, and user favourite dishes."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Dish)

    def _with_full_relations(self, stmt):
        return stmt.options(
            joinedload(Dish.parent_category),
            selectinload(Dish.dish_ingredients)
            .joinedload(DishIngredient.ingredient)
            .selectinload(Ingredient.allergen_links)
            .joinedload(IngredientAllergen.allergen),
            selectinload(Dish.ingredient_items),
            selectinload(Dish.meal_type_items),
            selectinload(Dish.tag_items),
            selectinload(Dish.dietary_items),
        )

    def find_with_relations(self, dish_id: int) -> Optional[Dish]:
        """Load one dish with eager-loaded category, ingredients, allergens, meal types, tags, and dietary."""
        return self.db.scalar(self._with_full_relations(select(Dish)).where(Dish.id == dish_id))

    def list_by_restaurant_simple(self, restaurant_id: int) -> List[Dish]:
        """Return dishes for a restaurant ordered by `id ASC` without extra joins."""
        return list(
            self.db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)).all()
        )

    def list_by_restaurant_filtered(
        self,
        restaurant_id: int,
        *,
        category_id: Optional[int] = None,
        category: Optional[str] = None,
        dietary_type: Optional[str] = None,
        meal_type: Optional[str] = None,
        allergen: Optional[str] = None,
        ingredient: Optional[str] = None,
        active_only: bool = True,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Dish]:
        """Return filtered menu dishes with full relations for a restaurant."""
        stmt = self._with_full_relations(select(Dish)).where(Dish.restaurant_id == restaurant_id)
        if active_only:
            stmt = stmt.where(Dish.is_active.is_(True))
        if category_id is not None:
            stmt = stmt.where(Dish.category_id == category_id)
        if category:
            stmt = stmt.join(Category, Dish.category_id == Category.id).where(
                func.lower(Category.name) == category.strip().lower()
            )
        if dietary_type:
            dt_clean = dietary_type.strip().upper()
            stmt = stmt.where(
                exists(
                    select(DishDietaryType.dish_id)
                    .join(DietaryType, DishDietaryType.dietary_type_id == DietaryType.id)
                    .where(DishDietaryType.dish_id == Dish.id, func.upper(DietaryType.code) == dt_clean)
                )
            )
        if meal_type:
            mt_code = meal_type.strip().upper()
            stmt = stmt.where(
                exists(
                    select(DishMealType.dish_id)
                    .join(MealType, DishMealType.meal_type_id == MealType.id)
                    .where(DishMealType.dish_id == Dish.id, func.upper(MealType.code) == mt_code)
                )
            )
        if allergen:
            al_clean = allergen.strip().lower()
            stmt = stmt.where(
                ~exists(
                    select(DishIngredient.dish_id)
                    .join(IngredientAllergen, DishIngredient.ingredient_id == IngredientAllergen.ingredient_id)
                    .join(Allergen, IngredientAllergen.allergen_id == Allergen.id)
                    .where(
                        DishIngredient.dish_id == Dish.id,
                        (func.lower(Allergen.name) == al_clean) | (func.lower(Allergen.code) == al_clean),
                    )
                )
            )
        if ingredient:
            stmt = stmt.where(
                exists(
                    select(DishIngredient.dish_id)
                    .join(Ingredient, DishIngredient.ingredient_id == Ingredient.id)
                    .where(DishIngredient.dish_id == Dish.id, func.lower(Ingredient.name) == ingredient.strip().lower())
                )
            )
        stmt = stmt.order_by(Dish.category_id.asc().nulls_last(), Dish.id.asc()).offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())

    def get_distinct_category_names(self, restaurant_id: int) -> List[str]:
        """Return distinct category names used by dishes in a restaurant."""
        stmt = (
            select(distinct(Category.name))
            .join(Dish, Dish.category_id == Category.id)
            .where(Dish.restaurant_id == restaurant_id)
            .order_by(Category.name.asc())
        )
        return [c for c in self.db.scalars(stmt).all() if c]

    def list_active_tag_names(self) -> List[str]:
        """Return sorted names of active tags."""
        return sorted(t.name for t in self.db.scalars(select(Tag).where(Tag.is_active.is_(True))).all())

    def list_active_dietary_codes(self) -> List[str]:
        """Return sorted codes of active dietary types."""
        return sorted(
            d.code for d in self.db.scalars(select(DietaryType).where(DietaryType.is_active.is_(True))).all()
        )

    def find_or_create_category(self, name: str) -> Category:
        """Find a category by case-insensitive name, or insert an active one and flush."""
        cat = self.db.scalar(select(Category).where(func.lower(Category.name) == name.lower()))
        if not cat:
            cat = Category(name=name, display_order=99, is_active=True)
            self.db.add(cat)
            self.db.flush()
        return cat

    def list_active_meal_types(self) -> List[MealType]:
        """Return all active meal types."""
        return list(self.db.scalars(select(MealType).where(MealType.is_active.is_(True))).all())

    def list_all_dietary_types(self) -> List[DietaryType]:
        """Return all dietary types."""
        return list(self.db.scalars(select(DietaryType)).all())

    def find_or_create_tag(self, name: str, code: str) -> Tag:
        """Look up a tag by name or code, inserting and flushing if absent."""
        tag = self.db.scalars(
            select(Tag).where((func.lower(Tag.name) == name.lower()) | (func.upper(Tag.code) == name.upper()))
        ).first()
        if tag is None:
            tag = self.db.scalars(select(Tag).where(Tag.code == code)).first()
            if tag is None:
                tag = Tag(code=code, name=name, is_active=True)
                self.db.add(tag)
                self.db.flush()
        return tag

    def find_or_create_ingredient(self, name: str) -> Ingredient:
        """Look up an ingredient by case-insensitive name, inserting and flushing if absent."""
        ing = self.db.scalars(select(Ingredient).where(func.lower(Ingredient.name) == name.lower())).first()
        if ing is None:
            ing = Ingredient(name=name, is_active=True)
            self.db.add(ing)
            self.db.flush()
        return ing

    def replace_meal_types(self, dish_id: int, meal_type_ids: Set[int]) -> None:
        """Replace `dish_meal_types` rows for `dish_id` without committing."""
        self.db.execute(delete(DishMealType).where(DishMealType.dish_id == dish_id))
        for mt_id in sorted(meal_type_ids):
            self.db.add(DishMealType(dish_id=dish_id, meal_type_id=mt_id))

    def replace_tags(self, dish_id: int, tag_ids: Sequence[int]) -> None:
        """Replace `dish_tags` rows for `dish_id` without committing."""
        self.db.execute(delete(DishTag).where(DishTag.dish_id == dish_id))
        for tid in tag_ids:
            self.db.add(DishTag(dish_id=dish_id, tag_id=tid))

    def replace_dietary_types(self, dish_id: int, dietary_type_ids: Sequence[int]) -> None:
        """Replace `dish_dietary_types` rows for `dish_id` without committing."""
        self.db.execute(delete(DishDietaryType).where(DishDietaryType.dish_id == dish_id))
        for dtid in dietary_type_ids:
            self.db.add(DishDietaryType(dish_id=dish_id, dietary_type_id=dtid))

    def replace_ingredients(self, dish_id: int, links: Sequence[Tuple[int, bool]]) -> None:
        """Replace `dish_ingredients` rows `(ingredient_id, is_main)` without committing."""
        self.db.execute(delete(DishIngredient).where(DishIngredient.dish_id == dish_id))
        for ing_id, is_main in links:
            self.db.add(DishIngredient(dish_id=dish_id, ingredient_id=ing_id, is_main=is_main))

    def delete_ingredients_for_dish(self, dish_id: int) -> None:
        """Delete all `dish_ingredients` links for `dish_id` without committing."""
        self.db.execute(delete(DishIngredient).where(DishIngredient.dish_id == dish_id))

    def add_dish_ingredient_link(self, dish_id: int, ingredient_id: int, is_main: bool = False) -> None:
        """Stage a single `DishIngredient` link without committing."""
        self.db.add(DishIngredient(dish_id=dish_id, ingredient_id=ingredient_id, is_main=is_main))

    def update_main_ingredients(self, dish_id: int, main_names_lower: Set[str]) -> None:
        """Update `is_main` flags across a dish's existing `dish_ingredients` links."""
        for link in self.db.scalars(select(DishIngredient).where(DishIngredient.dish_id == dish_id)).all():
            ing = self.db.get(Ingredient, link.ingredient_id)
            link.is_main = (ing.name.strip().lower() in main_names_lower) if ing else False

    def find_favourite(self, user_id: int, dish_id: int) -> Optional[FavouriteDish]:
        """Find a `favourite_dishes` row for `(user_id, dish_id)`."""
        return self.db.scalar(
            select(FavouriteDish).where(FavouriteDish.user_id == user_id, FavouriteDish.dish_id == dish_id)
        )

    def add_favourite(self, fav: FavouriteDish) -> FavouriteDish:
        """Stage a `FavouriteDish` row without committing."""
        self.db.add(fav)
        return fav

    def delete_favourite(self, fav: FavouriteDish) -> None:
        """Mark a `FavouriteDish` row for deletion without committing."""
        self.db.delete(fav)

    def list_user_favourites(self, user_id: int, skip: int = 0, limit: int = 50) -> List[FavouriteDish]:
        """List a user's favourite dishes with eager-loaded dish, category, and restaurant."""
        stmt = (
            select(FavouriteDish)
            .options(
                joinedload(FavouriteDish.dish).joinedload(Dish.parent_category),
                joinedload(FavouriteDish.dish).joinedload(Dish.restaurant),
            )
            .where(FavouriteDish.user_id == user_id)
            .order_by(FavouriteDish.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def list_all_categories(self) -> List[Category]:
        """Return all categories (used by menu alignment)."""
        return list(self.db.scalars(select(Category)).all())

    def list_all_ingredients(self) -> List[Ingredient]:
        """Return all ingredients (used by menu alignment)."""
        return list(self.db.scalars(select(Ingredient)).all())

    def list_dishes_with_restaurant_names(self) -> List[Tuple[int, str, Optional[str], str]]:
        """Return `(dish_id, dish_name, dish_description, restaurant_name)` ordered by `dish.id`."""
        rows = self.db.execute(
            select(Dish.id, Dish.name, Dish.description, Restaurant.name.label("rest_name"))
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .order_by(Dish.id.asc())
        ).all()
        return [(int(r[0]), str(r[1] or ""), r[2], str(r[3] or "")) for r in rows]

    def list_ingredient_names_by_dish(self) -> Dict[int, List[str]]:
        """Return `{dish_id: [ingredient_name, ...]}` ordered by `is_main DESC, ingredient_id ASC`."""
        rows = self.db.execute(
            select(DishIngredient.dish_id, Ingredient.name)
            .join(Ingredient, DishIngredient.ingredient_id == Ingredient.id)
            .order_by(DishIngredient.is_main.desc(), DishIngredient.ingredient_id.asc())
        ).all()
        result: Dict[int, List[str]] = {}
        for d_id, ing_name in rows:
            if d_id is not None and ing_name:
                result.setdefault(int(d_id), []).append(str(ing_name))
        return result

    def cas_update_description(self, dish_id: int, expected_old: Optional[str], new_desc: str) -> bool:
        """Compare-and-swap update `dishes.description` returning `True` if exactly 1 row updated."""
        res = self.db.execute(
            update(Dish)
            .where(Dish.id == dish_id, Dish.description == expected_old)
            .values(description=new_desc)
        )
        return res.rowcount == 1
