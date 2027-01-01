"""Dish CRUD, normalized tag/dietary/meal-type/ingredient syncing, allergen verification reset, and favourites."""
from datetime import datetime, timezone
from decimal import Decimal
import re
import unicodedata
from typing import List, Optional, Sequence, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.app.cores.recommendation_config import CATEGORY_SCORE_FAV_DISH_DELTA
from server.app.dtos.dish import DishCreate, DishResponse, DishUpdate
from server.app.models.dish import Dish
from server.app.models.favourite_dish import FavouriteDish
from server.app.repositories.category_repository import CategoryRepository
from server.app.repositories.dish_repository import DishRepository
from server.app.repositories.restaurant_repository import RestaurantRepository
from server.app.repositories.user_repository import UserRepository
from server.app.services.auth.user_category_preference_service import UserCategoryPreferenceService


def _slugify(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", name.strip())
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return (re.sub(r"[^A-Za-z0-9]+", "_", ascii_str).strip("_").upper() or "TAG")[:50]


class DishService:
    """Manages menu dishes, normalized junction tables, and dish favourites."""

    @staticmethod
    def _sync_dish_meal_types(db: Session, dish: Dish, raw_codes: Sequence[str]) -> None:
        repo = DishRepository(db)
        all_mts = repo.list_active_meal_types()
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
        repo.replace_meal_types(int(dish.id), target_ids)

    @staticmethod
    def _sync_dish_tags(db: Session, dish: Dish, raw_tags: Sequence[str]) -> None:
        repo = DishRepository(db)
        seen_ids: List[int] = []
        seen_set = set()
        for raw in (raw_tags or []):
            clean = " ".join(unicodedata.normalize("NFC", str(raw or "")).split())
            if not clean:
                continue
            tag = repo.find_or_create_tag(clean, _slugify(clean))
            if tag.id is not None and int(tag.id) not in seen_set:
                seen_set.add(int(tag.id))
                seen_ids.append(int(tag.id))
        repo.replace_tags(int(dish.id), seen_ids)

    @staticmethod
    def _sync_dish_dietary_types(db: Session, dish: Dish, raw_dietary: Sequence[str]) -> None:
        repo = DishRepository(db)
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
        dt_by_code = {dt.code.upper(): int(dt.id) for dt in repo.list_all_dietary_types() if dt.id is not None}
        ordered_ids: List[int] = []
        seen = set()
        for raw in (raw_dietary or []):
            key = str(raw or "").strip().lower()
            dtid = dt_by_code.get(alias.get(key, key.upper()))
            if dtid is not None and dtid not in seen:
                seen.add(dtid)
                ordered_ids.append(dtid)
        repo.replace_dietary_types(int(dish.id), ordered_ids)

    @staticmethod
    def _sync_dish_ingredients(
        db: Session,
        dish: Dish,
        ingredient_names: Sequence[str],
        main_ingredients: Optional[Sequence[str]] = None,
    ) -> None:
        """Replace `dish_ingredients` for `dish` and automatically reset `allergen_verified = False` (Table 3.24)."""
        repo = DishRepository(db)
        main_set = {
            " ".join(m.split()).lower()
            for m in (main_ingredients or [])
            if isinstance(m, str) and m.strip()
        }
        links: List[Tuple[int, bool]] = []
        seen_ing_ids = set()
        for raw in (ingredient_names or []):
            clean = " ".join(str(raw or "").split())
            if not clean:
                continue
            ing = repo.find_or_create_ingredient(clean)
            if ing.id is not None and int(ing.id) not in seen_ing_ids:
                seen_ing_ids.add(int(ing.id))
                links.append((int(ing.id), clean.lower() in main_set))
        repo.replace_ingredients(int(dish.id), links)
        dish.allergen_verified = False

    @staticmethod
    def create_dish(db: Session, restaurant_id: int, data: DishCreate) -> Dish:
        """Create a dish for a restaurant and sync its normalized junction tables."""
        dish_repo = DishRepository(db)
        if not RestaurantRepository(db).find_by_id(restaurant_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        category_id = data.category_id
        if category_id is not None:
            if not CategoryRepository(db).find_by_id(category_id):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy danh mục.")
        elif data.category and data.category.strip():
            cat = dish_repo.find_or_create_category(data.category.strip())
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
            allergen_verified=bool(data.allergen_verified),
            is_active=bool(data.is_active),
            created_at=now,
            updated_at=now,
        )
        dish_repo.add(dish)
        dish_repo.flush()

        if data.meal_types:
            DishService._sync_dish_meal_types(db, dish, data.meal_types)
        if data.tags:
            DishService._sync_dish_tags(db, dish, data.tags)
        if data.dietary_types:
            DishService._sync_dish_dietary_types(db, dish, data.dietary_types)
        if data.ingredients:
            DishService._sync_dish_ingredients(db, dish, data.ingredients, main_ingredients=data.main_ingredients)

        dish_repo.commit()
        dish_repo.expire(dish)
        return DishService.get_dish_by_id(db, int(dish.id))

    @staticmethod
    def get_dishes_by_restaurant(
        db: Session,
        restaurant_id: int,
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
        """List dishes for a restaurant matching optional filters."""
        if not RestaurantRepository(db).find_by_id(restaurant_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")
        return DishRepository(db).list_by_restaurant_filtered(
            restaurant_id,
            category_id=category_id,
            category=category,
            dietary_type=dietary_type,
            meal_type=meal_type,
            allergen=allergen,
            ingredient=ingredient,
            active_only=active_only,
            skip=skip,
            limit=limit,
        )

    @staticmethod
    def get_dish_by_id(db: Session, dish_id: int) -> Dish:
        """Load one dish with full eager-loaded relations."""
        dish = DishRepository(db).find_with_relations(dish_id)
        if not dish:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy món ăn với ID {dish_id}.")
        return dish

    @staticmethod
    def update_dish(db: Session, dish_id: int, data: DishUpdate) -> Dish:
        """Update dish attributes and junction tables; ingredient changes reset `allergen_verified`."""
        dish_repo = DishRepository(db)
        dish = dish_repo.find_by_id(dish_id)
        if not dish:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy món ăn với ID {dish_id}.")

        update_data = data.model_dump(exclude_unset=True)
        if "category_id" in update_data:
            cat_id = update_data["category_id"]
            if cat_id is not None and not CategoryRepository(db).find_by_id(cat_id):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy danh mục.")
            dish.category_id = cat_id
        elif "category" in update_data and update_data["category"]:
            cat = dish_repo.find_or_create_category(update_data["category"].strip())
            dish.category_id = int(cat.id)

        if "meal_types" in update_data and update_data["meal_types"] is not None:
            DishService._sync_dish_meal_types(db, dish, update_data["meal_types"])
        if "tags" in update_data and update_data["tags"] is not None:
            DishService._sync_dish_tags(db, dish, update_data["tags"])
        if "dietary_types" in update_data and update_data["dietary_types"] is not None:
            DishService._sync_dish_dietary_types(db, dish, update_data["dietary_types"])

        ingredients_changed = False
        if "ingredients" in update_data and update_data["ingredients"] is not None:
            DishService._sync_dish_ingredients(
                db, dish, update_data["ingredients"], main_ingredients=update_data.get("main_ingredients")
            )
            ingredients_changed = True
        elif "main_ingredients" in update_data and update_data["main_ingredients"] is not None:
            main_set = {m.strip().lower() for m in update_data["main_ingredients"] if isinstance(m, str) and m.strip()}
            dish_repo.update_main_ingredients(int(dish.id), main_set)

        skip_keys = {
            "category_id", "category", "meal_types", "tags", "dietary_types",
            "allergens", "ingredients", "main_ingredients", "sub_ingredients",
        }
        for key, value in update_data.items():
            if key in skip_keys:
                continue
            if key == "price" and value is not None:
                dish.price = Decimal(str(max(0, int(round(float(value))))))
                continue
            if key == "allergen_verified" and ingredients_changed:
                continue
            if hasattr(dish, key):
                setattr(dish, key, value.strip() if isinstance(value, str) else value)

        dish.updated_at = datetime.now(timezone.utc)
        dish_repo.commit()
        dish_repo.expire(dish)
        return DishService.get_dish_by_id(db, int(dish.id))

    @staticmethod
    def delete_dish(db: Session, dish_id: int) -> bool:
        """Delete a dish by ID."""
        repo = DishRepository(db)
        dish = repo.find_by_id(dish_id)
        if not dish:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy món ăn với ID {dish_id}.")
        repo.delete(dish)
        repo.commit()
        return True

    @staticmethod
    def get_distinct_categories_by_restaurant(db: Session, restaurant_id: int) -> List[str]:
        """Return distinct category names present in a restaurant's menu."""
        if not RestaurantRepository(db).find_by_id(restaurant_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")
        return DishRepository(db).get_distinct_category_names(restaurant_id)

    @staticmethod
    def get_all_available_tags(db: Session) -> dict:
        """Return active dish tags and dietary type codes."""
        repo = DishRepository(db)
        tags = repo.list_active_tag_names()
        dietary = repo.list_active_dietary_codes()
        return {
            "context_tags": tags,
            "custom_tags": [],
            "all_tags": tags,
            "dietary_types": dietary,
        }

    @staticmethod
    def add_to_favourites(db: Session, user_id: int, dish_id: int) -> FavouriteDish:
        """Save dish as favourite and add +10 to user's category interest score (Section 3.5.7)."""
        if not UserRepository(db).find_by_id(user_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy người dùng.")
        dish_repo = DishRepository(db)
        dish = dish_repo.find_by_id(dish_id)
        if not dish:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy món ăn.")

        existing = dish_repo.find_favourite(user_id, dish_id)
        if existing:
            return existing

        fav = FavouriteDish(user_id=user_id, dish_id=dish_id)
        dish_repo.add_favourite(fav)
        if dish.category_id is not None:
            UserCategoryPreferenceService.adjust_category_score(
                db=db,
                user_id=user_id,
                category_id=int(dish.category_id),
                delta=CATEGORY_SCORE_FAV_DISH_DELTA,
                commit=False,
            )
        dish_repo.commit()
        dish_repo.refresh(fav)
        return fav

    @staticmethod
    def remove_from_favourites(db: Session, user_id: int, dish_id: int) -> bool:
        """Remove favourite dish and subtract -10 from user's category interest score (Section 3.5.7)."""
        dish_repo = DishRepository(db)
        fav = dish_repo.find_favourite(user_id, dish_id)
        if not fav:
            return True
        dish = dish_repo.find_by_id(dish_id)
        dish_repo.delete_favourite(fav)
        if dish is not None and dish.category_id is not None:
            UserCategoryPreferenceService.adjust_category_score(
                db=db,
                user_id=user_id,
                category_id=int(dish.category_id),
                delta=-CATEGORY_SCORE_FAV_DISH_DELTA,
                commit=False,
            )
        dish_repo.commit()
        return True

    @staticmethod
    def get_user_favourites(db: Session, user_id: int, skip: int = 0, limit: int = 50) -> List[FavouriteDish]:
        """List a user's favourite dishes."""
        if not UserRepository(db).find_by_id(user_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy người dùng.")
        return DishRepository(db).list_user_favourites(user_id, skip=skip, limit=limit)

    @staticmethod
    def to_dish_response(dish: Dish) -> DishResponse:
        """Convert an ORM `Dish` entity into the Table 3.24 `DishResponse` DTO."""
        return DishResponse(
            id=int(dish.id or 0),
            restaurant_id=int(dish.restaurant_id),
            category_id=int(dish.category_id) if dish.category_id is not None else None,
            category=dish.category,
            category_name=dish.category,
            name=dish.name,
            price=float(dish.price),
            calories=dish.calories,
            description=dish.description,
            image_url=dish.image_url,
            tags=dish.tags,
            dietary_types=dish.dietary_types,
            meal_types=dish.meal_types,
            allergens=dish.allergens,
            ingredients=dish.ingredients,
            main_ingredients=dish.main_ingredients,
            sub_ingredients=dish.sub_ingredients,
            allergen_verified=bool(dish.allergen_verified),
            is_active=bool(dish.is_active),
            created_at=dish.created_at,
            updated_at=dish.updated_at,
        )
