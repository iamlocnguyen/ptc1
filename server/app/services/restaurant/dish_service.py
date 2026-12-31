"""Dish CRUD, normalized tag/dietary/meal-type/ingredient syncing, allergen verification reset, and favourites."""
from datetime import datetime, timezone
from decimal import Decimal
import re
import unicodedata
from typing import Dict, List, Optional, Sequence

from fastapi import HTTPException, status
from sqlalchemy import delete, distinct, exists, func, select, text
from sqlalchemy.orm import Session, joinedload, selectinload

from server.app.core.recommendation_config import CATEGORY_SCORE_FAV_DISH_DELTA
from server.app.models.allergen import Allergen, IngredientAllergen
from server.app.models.category import Category
from server.app.models.dietary_type import DietaryType, DishDietaryType
from server.app.models.dish import Dish
from server.app.models.favourite_dish import FavouriteDish
from server.app.models.ingredient import DishIngredient, Ingredient
from server.app.models.meal_type import DishMealType, MealType
from server.app.models.restaurant import Restaurant
from server.app.models.tag import DishTag, Tag
from server.app.models.user import User
from server.app.schemas.dish import DishCreate, DishUpdate
from server.app.services.system.opinion_service import OpinionService


def _slugify(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", name.strip())
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return (re.sub(r"[^A-Za-z0-9]+", "_", ascii_str).strip("_").upper() or "TAG")[:50]


class DishService:
    """Manages menu dishes, normalized junction tables, and dish favourites."""

    @staticmethod
    def _sync_dish_meal_types(db: Session, dish: Dish, raw_codes: Sequence[str]) -> None:
        db.execute(delete(DishMealType).where(DishMealType.dish_id == dish.id))
        all_mts = list(db.scalars(select(MealType).where(MealType.is_active.is_(True))).all())
        mt_by_code = {mt.code.upper(): int(mt.id) for mt in all_mts if mt.id is not None}

        cleaned = [str(c).strip().upper() for c in (raw_codes or []) if str(c).strip()]
        target_ids = set()
        if "ALL_DAY" in cleaned:
            target_ids.update(mt_by_code.values())
        else:
            alias = {"SNACK": "AFTERNOON", "LATE_DINNER": "LATE_EVENING", "LATE_NIGHT": "NIGHT"}
            for c in cleaned:
                mapped = alias.get(c, c)
                if mapped in mt_by_code:
                    target_ids.add(mt_by_code[mapped])

        for mt_id in sorted(target_ids):
            db.add(DishMealType(dish_id=int(dish.id), meal_type_id=mt_id))

    @staticmethod
    def _sync_dish_tags(db: Session, dish: Dish, raw_tags: Sequence[str]) -> None:
        db.execute(delete(DishTag).where(DishTag.dish_id == dish.id))
        seen_ids = set()
        for raw in (raw_tags or []):
            clean = " ".join(unicodedata.normalize("NFC", str(raw or "")).split())
            if not clean:
                continue
            tag = db.scalars(
                select(Tag).where((func.lower(Tag.name) == clean.lower()) | (func.upper(Tag.code) == clean.upper()))
            ).first()
            if tag is None:
                code = _slugify(clean)
                tag = db.scalars(select(Tag).where(Tag.code == code)).first()
                if tag is None:
                    tag = Tag(code=code, name=clean, is_active=True)
                    db.add(tag)
                    db.flush()
            if tag.id is not None and int(tag.id) not in seen_ids:
                seen_ids.add(int(tag.id))
                db.add(DishTag(dish_id=int(dish.id), tag_id=int(tag.id)))

    @staticmethod
    def _sync_dish_dietary_types(db: Session, dish: Dish, raw_dietary: Sequence[str]) -> None:
        db.execute(delete(DishDietaryType).where(DishDietaryType.dish_id == dish.id))
        alias = {
            "vegan": "VEGAN",
            "thuần chay": "VEGAN",
            "vegetarian": "VEGETARIAN",
            "ăn chay": "VEGETARIAN",
            "chay": "VEGETARIAN",
            "gluten_free": "GLUTEN_FREE",
            "keto": "KETO",
            "low_carb": "LOW_CARB",
            "high_protein": "HIGH_PROTEIN",
            "healthy": "HEALTHY",
        }
        all_dt = list(db.scalars(select(DietaryType)).all())
        dt_by_code = {dt.code.upper(): int(dt.id) for dt in all_dt if dt.id is not None}
        seen = set()
        for raw in (raw_dietary or []):
            key = str(raw or "").strip().lower()
            code = alias.get(key, key.upper())
            dtid = dt_by_code.get(code)
            if dtid is not None and dtid not in seen:
                seen.add(dtid)
                db.add(DishDietaryType(dish_id=int(dish.id), dietary_type_id=dtid))

    @staticmethod
    def _sync_dish_ingredients(
        db: Session,
        dish: Dish,
        ingredient_names: Sequence[str],
        main_ingredients: Optional[Sequence[str]] = None,
    ) -> None:
        """Replace `dish_ingredients` for `dish` and automatically reset `allergen_verified = False` (Table 3.24)."""
        db.execute(delete(DishIngredient).where(DishIngredient.dish_id == dish.id))
        main_set = {
            " ".join(m.split()).lower()
            for m in (main_ingredients or [])
            if isinstance(m, str) and m.strip()
        }
        seen_ing_ids = set()
        for raw in (ingredient_names or []):
            clean = " ".join(str(raw or "").split())
            if not clean:
                continue
            ing = db.scalars(select(Ingredient).where(func.lower(Ingredient.name) == clean.lower())).first()
            if ing is None:
                ing = Ingredient(name=clean, is_active=True)
                db.add(ing)
                db.flush()
            if ing.id is not None and int(ing.id) not in seen_ing_ids:
                seen_ing_ids.add(int(ing.id))
                db.add(
                    DishIngredient(
                        dish_id=int(dish.id),
                        ingredient_id=int(ing.id),
                        is_main=clean.lower() in main_set,
                    )
                )
        # Per Table 3.24: whenever ingredients change, reset allergen_verified to FALSE
        dish.allergen_verified = False

    @staticmethod
    def create_dish(db: Session, restaurant_id: int, data: DishCreate) -> Dish:
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        category_id = data.category_id
        if category_id is not None:
            if not db.get(Category, category_id):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy danh mục.")
        elif data.category and data.category.strip():
            cat_name = data.category.strip()
            cat = db.scalar(select(Category).where(func.lower(Category.name) == cat_name.lower()))
            if not cat:
                cat = Category(name=cat_name, display_order=99, is_active=True)
                db.add(cat)
                db.flush()
            category_id = int(cat.id)

        now = datetime.now(timezone.utc)
        dish = Dish(
            restaurant_id=restaurant_id,
            category_id=category_id,
            name=data.name.strip(),
            price=Decimal(str(max(0, int(round(float(data.price)))))),
            calories=data.calories,
            description=data.description.strip() if data.description else None,
            image_url=data.image_url.strip() if data.image_url else None,
            allergen_verified=False,
            is_active=bool(data.is_available),
            created_at=now,
            updated_at=now,
        )
        db.add(dish)
        db.flush()

        if data.meal_types:
            DishService._sync_dish_meal_types(db, dish, data.meal_types)
        if data.tags:
            DishService._sync_dish_tags(db, dish, data.tags)
        if data.dietary_tags:
            DishService._sync_dish_dietary_types(db, dish, data.dietary_tags)
        if data.ingredients:
            DishService._sync_dish_ingredients(db, dish, data.ingredients, main_ingredients=data.main_ingredients)

        db.commit()
        db.expire(dish)
        return DishService.get_dish_by_id(db, int(dish.id))

    @staticmethod
    def get_dishes_by_restaurant(
        db: Session,
        restaurant_id: int,
        category_id: Optional[int] = None,
        category: Optional[str] = None,
        spicy_level: Optional[int] = None,
        dietary_tag: Optional[str] = None,
        meal_type: Optional[str] = None,
        allergen: Optional[str] = None,
        ingredient: Optional[str] = None,
        best_seller_only: Optional[bool] = None,
        available_only: bool = True,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Dish]:
        if not db.get(Restaurant, restaurant_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")

        stmt = (
            select(Dish)
            .options(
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
            .where(Dish.restaurant_id == restaurant_id)
        )
        if available_only:
            stmt = stmt.where(Dish.is_active.is_(True))
        if category_id is not None:
            stmt = stmt.where(Dish.category_id == category_id)
        if category:
            stmt = stmt.join(Category, Dish.category_id == Category.id).where(
                func.lower(Category.name) == category.strip().lower()
            )
        if dietary_tag:
            dt_clean = dietary_tag.strip().upper()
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
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_dish_by_id(db: Session, dish_id: int) -> Dish:
        stmt = (
            select(Dish)
            .options(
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
            .where(Dish.id == dish_id)
        )
        dish = db.scalar(stmt)
        if not dish:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy món ăn với ID {dish_id}.")
        return dish

    @staticmethod
    def update_dish(db: Session, dish_id: int, data: DishUpdate) -> Dish:
        dish = db.get(Dish, dish_id)
        if not dish:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy món ăn với ID {dish_id}.")

        update_data = data.model_dump(exclude_unset=True)
        if "category_id" in update_data:
            cat_id = update_data["category_id"]
            if cat_id is not None and not db.get(Category, cat_id):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy danh mục.")
            dish.category_id = cat_id
        elif "category" in update_data and update_data["category"]:
            cat_name = update_data["category"].strip()
            cat = db.scalar(select(Category).where(func.lower(Category.name) == cat_name.lower()))
            if not cat:
                cat = Category(name=cat_name, display_order=99, is_active=True)
                db.add(cat)
                db.flush()
            dish.category_id = int(cat.id)

        if "meal_types" in update_data and update_data["meal_types"] is not None:
            DishService._sync_dish_meal_types(db, dish, update_data["meal_types"])
        if "tags" in update_data and update_data["tags"] is not None:
            DishService._sync_dish_tags(db, dish, update_data["tags"])
        if "dietary_tags" in update_data and update_data["dietary_tags"] is not None:
            DishService._sync_dish_dietary_types(db, dish, update_data["dietary_tags"])

        ingredients_changed = False
        if "ingredients" in update_data and update_data["ingredients"] is not None:
            DishService._sync_dish_ingredients(
                db, dish, update_data["ingredients"], main_ingredients=update_data.get("main_ingredients")
            )
            ingredients_changed = True
        elif "main_ingredients" in update_data and update_data["main_ingredients"] is not None:
            main_set = {m.strip().lower() for m in update_data["main_ingredients"] if isinstance(m, str) and m.strip()}
            for link in db.scalars(select(DishIngredient).where(DishIngredient.dish_id == dish.id)).all():
                ing = db.get(Ingredient, link.ingredient_id)
                link.is_main = (ing.name.strip().lower() in main_set) if ing else False

        skip_keys = {
            "category_id", "category", "meal_types", "tags", "dietary_tags",
            "allergens", "ingredients", "main_ingredients", "sub_ingredients",
            "spicy_level", "best_seller",
        }
        for key, value in update_data.items():
            if key in skip_keys:
                continue
            if key == "is_available":
                dish.is_active = bool(value)
                continue
            if key == "price" and value is not None:
                dish.price = Decimal(str(max(0, int(round(float(value))))))
                continue
            if key == "allergen_verified" and ingredients_changed:
                # Per Table 3.24: changing ingredients forces allergen_verified = FALSE
                continue
            if hasattr(dish, key):
                setattr(dish, key, value.strip() if isinstance(value, str) else value)

        dish.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.expire(dish)
        return DishService.get_dish_by_id(db, int(dish.id))

    @staticmethod
    def delete_dish(db: Session, dish_id: int) -> bool:
        dish = db.get(Dish, dish_id)
        if not dish:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy món ăn với ID {dish_id}.")
        db.delete(dish)
        db.commit()
        return True

    @staticmethod
    def get_distinct_categories_by_restaurant(db: Session, restaurant_id: int) -> List[str]:
        if not db.get(Restaurant, restaurant_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")
        stmt = (
            select(distinct(Category.name))
            .join(Dish, Dish.category_id == Category.id)
            .where(Dish.restaurant_id == restaurant_id)
            .order_by(Category.name.asc())
        )
        return [c for c in db.scalars(stmt).all() if c]

    @staticmethod
    def get_all_available_tags(db: Session) -> dict:
        tags = sorted(t.name for t in db.scalars(select(Tag).where(Tag.is_active.is_(True))).all())
        dietary = sorted(d.code for d in db.scalars(select(DietaryType).where(DietaryType.is_active.is_(True))).all())
        return {
            "context_tags": tags,
            "custom_tags": [],
            "all_tags": tags,
            "dietary_tags": dietary,
        }

    @staticmethod
    def add_to_favourites(db: Session, user_id: int, dish_id: int) -> FavouriteDish:
        """Save dish as favourite and add +10 to user's category interest score (Section 3.5.7)."""
        if not db.get(User, user_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy người dùng.")
        dish = db.get(Dish, dish_id)
        if not dish:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy món ăn.")

        existing = db.scalar(
            select(FavouriteDish).where(FavouriteDish.user_id == user_id, FavouriteDish.dish_id == dish_id)
        )
        if existing:
            return existing

        fav = FavouriteDish(user_id=user_id, dish_id=dish_id)
        db.add(fav)
        if dish.category_id is not None:
            OpinionService.adjust_category_score(
                db=db,
                user_id=user_id,
                category_id=int(dish.category_id),
                delta=CATEGORY_SCORE_FAV_DISH_DELTA,
                commit=False,
            )
        db.commit()
        db.refresh(fav)
        return fav

    @staticmethod
    def remove_from_favourites(db: Session, user_id: int, dish_id: int) -> bool:
        """Remove favourite dish and subtract -10 from user's category interest score (Section 3.5.7)."""
        fav = db.scalar(
            select(FavouriteDish).where(FavouriteDish.user_id == user_id, FavouriteDish.dish_id == dish_id)
        )
        if not fav:
            return True
        dish = db.get(Dish, dish_id)
        db.delete(fav)
        if dish is not None and dish.category_id is not None:
            OpinionService.adjust_category_score(
                db=db,
                user_id=user_id,
                category_id=int(dish.category_id),
                delta=-CATEGORY_SCORE_FAV_DISH_DELTA,
                commit=False,
            )
        db.commit()
        return True

    @staticmethod
    def get_user_favourites(db: Session, user_id: int, skip: int = 0, limit: int = 50) -> List[FavouriteDish]:
        if not db.get(User, user_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy người dùng.")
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
        return list(db.scalars(stmt).all())
