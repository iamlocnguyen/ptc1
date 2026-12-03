import unicodedata
from typing import Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import select, distinct, exists
from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy import func, delete, text

from server.app.models.user import User
from server.app.models.restaurant import Restaurant
from server.app.models.category import Category
from server.app.models.dish import Dish
from server.app.models.favourite_dish import FavouriteDish
from server.app.schemas.dish import DishCreate, DishUpdate, DishResponse


class DishService:
    @staticmethod
    def _sync_dish_ingredients(
        db: Session,
        dish: Dish,
        ingredient_names: Optional[List[str]],
        main_ingredients: Optional[List[str]] = None,
    ) -> None:
        """Đồng bộ danh sách nguyên liệu của món ăn vào bảng ingredients và dish_ingredients."""
        from server.app.models.ingredient import Ingredient, DishIngredient
        from server.app.core.ingredient_season_roles import is_main_ingredient_for_dish

        if ingredient_names is None:
            return

        cleaned_names = []
        seen = set()
        for raw in ingredient_names:
            name = " ".join(raw.split()) if isinstance(raw, str) else ""
            if name and name.lower() not in seen:
                seen.add(name.lower())
                cleaned_names.append(name)

        main_set = (
            {" ".join(m.split()).lower() for m in main_ingredients if isinstance(m, str) and m.strip()}
            if main_ingredients is not None
            else None
        )

        # 1. Tìm hoặc tạo các Ingredient
        from server.app.services.ingredient_service import IngredientService
        ingredient_objs = []
        for name in cleaned_names:
            ing = db.scalar(select(Ingredient).where(func.lower(Ingredient.name) == name.lower()))
            if not ing:
                guessed_allergen = IngredientService.guess_allergen_group(name)
                ing = Ingredient(name=name, allergen_group=guessed_allergen)
                db.add(ing)
                db.flush()
            ingredient_objs.append(ing)

        # 2. Xóa các liên kết cũ của món này trong dish_ingredients
        db.execute(delete(DishIngredient).where(DishIngredient.dish_id == dish.id))

        # 3. Tạo các liên kết mới (chuẩn 3NF: chỉ lưu ở dish_ingredients)
        for ing in ingredient_objs:
            is_main = (
                ing.name.strip().lower() in main_set
                if main_set is not None
                else is_main_ingredient_for_dish(dish.name, ing.name, ing.group_id)
            )
            link = DishIngredient(dish_id=dish.id, ingredient_id=ing.id, is_main=is_main)
            db.add(link)

        # 4. Tự động suy luận allergens cho món ăn từ allergen_group của các nguyên liệu
        auto_allergens = set(dish.allergens or [])
        for ing in ingredient_objs:
            if ing.allergen_group and ing.allergen_group.strip():
                auto_allergens.add(ing.allergen_group.strip())
        dish.allergens = sorted(list(auto_allergens))
        db.flush()

    @staticmethod
    def _sync_dish_meal_types(db: Session, dish: Dish, meal_type_codes: Optional[List[str]]) -> None:
        """Đồng bộ danh sách loại bữa ăn của món ăn vào bảng trung gian dish_meal_types (chuẩn 3NF)."""
        from server.app.models.meal_type import MealType, DishMealType

        if meal_type_codes is None:
            return
        cleaned = [m.strip().lower() for m in meal_type_codes if isinstance(m, str) and m.strip()]
        if not cleaned:
            cleaned = ["all_day"]

        all_mts = {mt.code.lower(): mt for mt in db.scalars(select(MealType)).all()}
        db.execute(delete(DishMealType).where(DishMealType.dish_id == dish.id))
        seen_ids = set()
        for code in cleaned:
            mt = all_mts.get(code)
            if mt and mt.id not in seen_ids:
                db.add(DishMealType(dish_id=dish.id, meal_type_id=mt.id))
                seen_ids.add(mt.id)
        db.flush()

    @staticmethod
    def to_dish_response(dish: Dish) -> DishResponse:
        cat_name = dish.parent_category.name if dish.parent_category else dish.category
        res = DishResponse.model_validate(dish)
        res.category_name = cat_name
        if dish.ingredient_items:
            res.ingredients = [i.name for i in dish.ingredient_items]
        else:
            res.ingredients = dish.ingredients or []
        meal_types = [m for m in dish.meal_types if m] if dish.meal_types else ["all_day"]
        res.meal_types = meal_types
        label_map = {
            "breakfast": "Bữa sáng",
            "lunch": "Bữa trưa",
            "dinner": "Bữa tối",
            "snack": "Bữa xế / Ăn vặt",
            "all_day": "Cả ngày",
        }
        res.meal_type_name = ", ".join(label_map.get(m, m) for m in meal_types)
        return res

    @staticmethod
    def create_dish(
        db: Session,
        restaurant_id: int,
        data: DishCreate,
    ) -> Dish:
        """Tạo món ăn mới thuộc quán, liên kết danh mục toàn cục nếu có."""
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        category_id = data.category_id
        if category_id is not None:
            category = db.get(Category, category_id)
            if not category:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Không tìm thấy danh mục món ăn với ID {category_id}.",
                )
        elif data.category and data.category.strip():
            cat_name = data.category.strip()
            cat_by_name = db.scalar(
                select(Category).where(func.lower(Category.name) == cat_name.lower())
            )
            if not cat_by_name:
                cat_by_name = Category(name=cat_name, display_order=99, is_active=True)
                db.add(cat_by_name)
                db.flush()
            category_id = cat_by_name.id

        cleaned_ingredients = [i.strip() for i in data.ingredients if i.strip()] if data.ingredients else []
        cleaned_tags = [t.strip() for t in data.tags if t.strip()] if data.tags else []
        cleaned_dietary = [d.strip() for d in data.dietary_tags if d.strip()] if data.dietary_tags else []
        cleaned_meal_types = [m.strip() for m in data.meal_types if m.strip()] if data.meal_types else ["all_day"]
        cleaned_allergens = [a.strip() for a in data.allergens if a.strip()] if data.allergens else []

        dish = Dish(
            restaurant_id=restaurant_id,
            category_id=category_id,
            spicy_level=data.spicy_level,
            tags=cleaned_tags,
            dietary_tags=cleaned_dietary,
            allergens=cleaned_allergens,
            name=data.name.strip(),
            price=data.price,
            calories=data.calories,
            description=data.description.strip() if data.description else None,
            image_url=data.image_url.strip() if data.image_url else None,
            is_available=data.is_available,
            best_seller=data.best_seller,
        )
        db.add(dish)
        db.flush()
        DishService._sync_dish_meal_types(db, dish, cleaned_meal_types)
        DishService._sync_dish_ingredients(
            db,
            dish,
            cleaned_ingredients,
            main_ingredients=data.main_ingredients or None,
        )
        db.commit()
        db.expire(dish)
        return DishService.get_dish_by_id(db, dish.id)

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
        """Lấy danh sách các món ăn của một quán theo bộ lọc."""
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        from server.app.models.ingredient import DishIngredient
        from server.app.models.meal_type import DishMealType, MealType

        stmt = (
            select(Dish)
            .options(
                joinedload(Dish.parent_category),
                selectinload(Dish.dish_ingredients).joinedload(DishIngredient.ingredient),
                selectinload(Dish.ingredient_items),
                selectinload(Dish.meal_type_items),
            )
            .where(Dish.restaurant_id == restaurant_id)
        )
        if available_only:
            stmt = stmt.where(Dish.is_available.is_(True))
        if best_seller_only is not None:
            stmt = stmt.where(Dish.best_seller.is_(best_seller_only))
        if category_id is not None:
            stmt = stmt.where(Dish.category_id == category_id)
        if category:
            stmt = stmt.join(Category, Dish.category_id == Category.id).where(
                func.lower(Category.name) == category.strip().lower()
            )
        if spicy_level is not None:
            stmt = stmt.where(Dish.spicy_level == spicy_level)
        if dietary_tag:
            stmt = stmt.where(Dish.dietary_tags.contains([dietary_tag.strip()]))
        if meal_type:
            mt_code = meal_type.strip().lower()
            stmt = stmt.where(
                exists(
                    select(DishMealType.id)
                    .join(MealType, DishMealType.meal_type_id == MealType.id)
                    .where(DishMealType.dish_id == Dish.id, func.lower(MealType.code) == mt_code)
                )
            )
        if allergen:
            stmt = stmt.where(~Dish.allergens.contains([allergen.strip()]))
        if ingredient:
            from server.app.models.ingredient import Ingredient
            stmt = (
                stmt.join(DishIngredient, Dish.id == DishIngredient.dish_id)
                .join(Ingredient, DishIngredient.ingredient_id == Ingredient.id)
                .where(func.lower(Ingredient.name) == ingredient.strip().lower())
            )

        stmt = stmt.order_by(
            Dish.best_seller.desc(),
            Dish.category_id.asc().nulls_last(),
            Dish.id.asc(),
        ).offset(skip).limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_dish_by_id(db: Session, dish_id: int) -> Dish:
        """Lấy chi tiết một món ăn theo ID."""
        from server.app.models.ingredient import DishIngredient

        stmt = (
            select(Dish)
            .options(
                joinedload(Dish.parent_category),
                selectinload(Dish.dish_ingredients).joinedload(DishIngredient.ingredient),
                selectinload(Dish.ingredient_items),
                selectinload(Dish.meal_type_items),
            )
            .where(Dish.id == dish_id)
        )
        dish = db.scalar(stmt)
        if not dish:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy món ăn với ID {dish_id}.",
            )
        return dish

    @staticmethod
    def update_dish(
        db: Session,
        dish_id: int,
        data: DishUpdate,
    ) -> Dish:
        """Cập nhật món ăn."""
        dish = db.get(Dish, dish_id)
        if not dish:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy món ăn với ID {dish_id}.",
            )

        update_data = data.model_dump(exclude_unset=True)
        if "category_id" in update_data:
            cat_id = update_data["category_id"]
            if cat_id is not None:
                cat = db.get(Category, cat_id)
                if not cat:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Không tìm thấy danh mục món ăn với ID {cat_id}.",
                    )
                dish.category_id = cat_id
            else:
                dish.category_id = None
        elif "category" in update_data and update_data["category"]:
            cat_name = update_data["category"].strip()
            cat_by_name = db.scalar(
                select(Category).where(func.lower(Category.name) == cat_name.lower())
            )
            if not cat_by_name:
                cat_by_name = Category(name=cat_name, display_order=99, is_active=True)
                db.add(cat_by_name)
                db.flush()
            dish.category_id = cat_by_name.id

        if "meal_types" in update_data:
            DishService._sync_dish_meal_types(db, dish, update_data["meal_types"])

        if "ingredients" in update_data:
            DishService._sync_dish_ingredients(
                db,
                dish,
                update_data["ingredients"],
                main_ingredients=update_data.get("main_ingredients"),
            )
        elif "main_ingredients" in update_data:
            from server.app.models.ingredient import DishIngredient
            main_set = {
                " ".join(m.split()).lower()
                for m in (update_data["main_ingredients"] or [])
                if isinstance(m, str) and m.strip()
            }
            existing_links = db.scalars(
                select(DishIngredient).where(DishIngredient.dish_id == dish.id)
            ).all()
            for link in existing_links:
                ing_name = link.ingredient.name.strip().lower() if link.ingredient else ""
                link.is_main = ing_name in main_set

        if "tags" in update_data and update_data["tags"] is None:
            update_data["tags"] = []

        for key, value in update_data.items():
            if key in ["category_id", "category", "meal_types", "ingredients", "main_ingredients", "sub_ingredients"]:
                continue
            if isinstance(value, str):
                value = value.strip()
            setattr(dish, key, value)

        db.commit()
        db.expire(dish)
        return DishService.get_dish_by_id(db, dish.id)

    @staticmethod
    def delete_dish(
        db: Session,
        dish_id: int,
    ) -> bool:
        """Xoá một món ăn."""
        dish = db.get(Dish, dish_id)
        if not dish:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy món ăn với ID {dish_id}.",
            )

        db.delete(dish)
        db.commit()
        return True

    @staticmethod
    def get_distinct_categories_by_restaurant(
        db: Session,
        restaurant_id: int,
    ) -> List[str]:
        """Lấy danh sách các nhóm món (category) duy nhất của một quán ăn."""
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )
        stmt = (
            select(distinct(Category.name))
            .join(Dish, Dish.category_id == Category.id)
            .where(Dish.restaurant_id == restaurant_id)
            .order_by(Category.name.asc())
        )
        return [c for c in db.scalars(stmt).all() if c]

    @staticmethod
    def get_all_available_tags(db: Session) -> dict:
        """Lấy danh sách các thẻ đặc tính (tags) động từ `context_rules`, `algorithm_configs` và `dishes`."""
        from server.app.models.context_rule import ContextRule
        from server.app.services.algorithm_config_service import AlgorithmConfigService

        # 1. Lấy context_tags từ bảng context_rules và từ điển tag động trong algorithm_configs
        rules = db.execute(select(ContextRule).where(ContextRule.is_active == True)).scalars().all()
        context_tag_map: Dict[str, str] = {}
        for r in rules:
            for t in (r.suggested_tags or []):
                t_clean = " ".join(unicodedata.normalize("NFC", str(t or "")).split())
                if t_clean and t_clean.casefold() not in context_tag_map:
                    context_tag_map[t_clean.casefold()] = t_clean

        algo_cfg = AlgorithmConfigService.get_active_config(db)
        for cfg_tag in (algo_cfg.tag_keyword_rules or {}).keys():
            t_clean = " ".join(unicodedata.normalize("NFC", str(cfg_tag or "")).split())
            if t_clean and t_clean.casefold() not in context_tag_map:
                context_tag_map[t_clean.casefold()] = t_clean

        # 2. Lấy existing_tags từ bảng dishes
        try:
            existing_tags_raw = db.execute(
                text("SELECT DISTINCT unnest(tags) FROM dishes WHERE tags IS NOT NULL")
            ).scalars().all()
        except Exception:
            existing_tags_raw = []

        all_dish_tags = {
            " ".join(unicodedata.normalize("NFC", str(t)).split())
            for t in existing_tags_raw
            if t and str(t).strip()
        }

        try:
            dietary_tags_raw = db.execute(
                text("SELECT DISTINCT unnest(dietary_tags) FROM dishes WHERE dietary_tags IS NOT NULL")
            ).scalars().all()
        except Exception:
            dietary_tags_raw = []
        all_dietary_tags = {
            " ".join(unicodedata.normalize("NFC", str(t)).split())
            for t in dietary_tags_raw
            if t and str(t).strip()
        }

        context_tag_set = set(context_tag_map.values())
        custom_tag_set = {
            t for t in all_dish_tags if t.casefold() not in context_tag_map
        }

        return {
            "context_tags": sorted(context_tag_set),
            "custom_tags": sorted(custom_tag_set),
            "all_tags": sorted(context_tag_set | custom_tag_set),
            "dietary_tags": sorted(all_dietary_tags),
        }

    # --- FAVOURITE DISHES (Dành cho User) ---
    @staticmethod
    def add_to_favourites(
        db: Session,
        user_id: int,
        dish_id: int,
    ) -> FavouriteDish:
        user = db.get(User, user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        dish = db.get(Dish, dish_id)
        if not dish:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy món ăn với ID {dish_id}.",
            )

        stmt = select(FavouriteDish).where(
            FavouriteDish.user_id == user_id,
            FavouriteDish.dish_id == dish_id,
        )
        existing = db.scalar(stmt)
        if existing:
            return existing

        fav = FavouriteDish(
            user_id=user_id,
            dish_id=dish_id,
        )
        db.add(fav)
        db.commit()
        db.refresh(fav)
        return fav

    @staticmethod
    def remove_from_favourites(
        db: Session,
        user_id: int,
        dish_id: int,
    ) -> bool:
        stmt = select(FavouriteDish).where(
            FavouriteDish.user_id == user_id,
            FavouriteDish.dish_id == dish_id,
        )
        fav = db.scalar(stmt)
        if not fav:
            return True
        db.delete(fav)
        db.commit()
        return True

    @staticmethod
    def get_user_favourites(
        db: Session,
        user_id: int,
        skip: int = 0,
        limit: int = 50,
    ) -> List[FavouriteDish]:
        user = db.get(User, user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        stmt = (
            select(FavouriteDish)
            .options(
                joinedload(FavouriteDish.dish).joinedload(Dish.parent_category),
                joinedload(FavouriteDish.dish).joinedload(Dish.restaurant),
            )
            .where(FavouriteDish.user_id == user_id)
            .order_by(FavouriteDish.id.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(db.scalars(stmt).all())
