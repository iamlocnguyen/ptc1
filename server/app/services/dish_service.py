from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import select, distinct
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
    def _sync_dish_ingredients(db: Session, dish: Dish, ingredient_names: Optional[List[str]]) -> None:
        """Đồng bộ danh sách nguyên liệu của món ăn vào bảng ingredients và dish_ingredients."""
        from server.app.models.ingredient import Ingredient, DishIngredient

        if ingredient_names is None:
            return

        cleaned_names = []
        seen = set()
        for raw in ingredient_names:
            name = " ".join(raw.split()) if isinstance(raw, str) else ""
            if name and name.lower() not in seen:
                seen.add(name.lower())
                cleaned_names.append(name)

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

        # 3. Tạo các liên kết mới
        for ing in ingredient_objs:
            link = DishIngredient(dish_id=dish.id, ingredient_id=ing.id)
            db.add(link)

        # 4. Giữ đồng bộ mảng text dish.ingredients
        dish.ingredients = [ing.name for ing in ingredient_objs]

        # 5. Tự động suy luận allergens cho món ăn từ allergen_group của các nguyên liệu
        auto_allergens = set(dish.allergens or [])
        for ing in ingredient_objs:
            if ing.allergen_group and ing.allergen_group.strip():
                auto_allergens.add(ing.allergen_group.strip())
        dish.allergens = sorted(list(auto_allergens))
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

        category_str = data.category.strip() if data.category else None
        if data.category_id is not None:
            category = db.get(Category, data.category_id)
            if not category:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Không tìm thấy danh mục món ăn với ID {data.category_id}.",
                )
            if not category_str:
                category_str = category.name

        cleaned_ingredients = [i.strip() for i in data.ingredients if i.strip()] if data.ingredients else []
        cleaned_tags = [t.strip() for t in data.tags if t.strip()] if data.tags else []
        cleaned_dietary = [d.strip() for d in data.dietary_tags if d.strip()] if data.dietary_tags else []
        cleaned_meal_types = [m.strip() for m in data.meal_types if m.strip()] if data.meal_types else ["all_day"]
        cleaned_allergens = [a.strip() for a in data.allergens if a.strip()] if data.allergens else []

        dish = Dish(
            restaurant_id=restaurant_id,
            category_id=data.category_id,
            category=category_str,
            spicy_level=data.spicy_level,
            tags=cleaned_tags,
            dietary_tags=cleaned_dietary,
            meal_types=cleaned_meal_types,
            allergens=cleaned_allergens,
            ingredients=cleaned_ingredients,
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
        DishService._sync_dish_ingredients(db, dish, cleaned_ingredients)
        db.commit()
        db.refresh(dish)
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

        stmt = (
            select(Dish)
            .options(joinedload(Dish.parent_category), selectinload(Dish.ingredient_items))
            .where(Dish.restaurant_id == restaurant_id)
        )
        if available_only:
            stmt = stmt.where(Dish.is_available.is_(True))
        if best_seller_only is not None:
            stmt = stmt.where(Dish.best_seller.is_(best_seller_only))
        if category_id is not None:
            stmt = stmt.where(Dish.category_id == category_id)
        if category:
            stmt = stmt.where(Dish.category == category.strip())
        if spicy_level is not None:
            stmt = stmt.where(Dish.spicy_level == spicy_level)
        if dietary_tag:
            stmt = stmt.where(Dish.dietary_tags.contains([dietary_tag.strip()]))
        if meal_type:
            stmt = stmt.where(Dish.meal_types.contains([meal_type.strip()]))
        if allergen:
            # Loại trừ món có chứa dị ứng này
            stmt = stmt.where(~Dish.allergens.contains([allergen.strip()]))
        if ingredient:
            from server.app.models.ingredient import DishIngredient, Ingredient
            stmt = (
                stmt.join(DishIngredient, Dish.id == DishIngredient.dish_id)
                .join(Ingredient, DishIngredient.ingredient_id == Ingredient.id)
                .where(func.lower(Ingredient.name) == ingredient.strip().lower())
            )

        stmt = stmt.order_by(
            Dish.best_seller.desc(),
            Dish.category.asc().nulls_last(),
            Dish.id.asc(),
        ).offset(skip).limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_dish_by_id(db: Session, dish_id: int) -> Dish:
        """Lấy chi tiết một món ăn theo ID."""
        stmt = (
            select(Dish)
            .options(joinedload(Dish.parent_category), selectinload(Dish.ingredient_items))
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
                if "category" not in update_data or not update_data["category"]:
                    dish.category = cat.name
                dish.category_id = cat_id
            else:
                dish.category_id = None
                if "category" not in update_data or not update_data["category"]:
                    dish.category = None

        if "meal_types" in update_data:
            val = update_data["meal_types"]
            if val is not None:
                cleaned = [m.strip() for m in val if m.strip()]
                dish.meal_types = cleaned if cleaned else ["all_day"]
            else:
                dish.meal_types = ["all_day"]

        if "ingredients" in update_data:
            DishService._sync_dish_ingredients(db, dish, update_data["ingredients"])

        if "tags" in update_data and update_data["tags"] is None:
            update_data["tags"] = []

        for key, value in update_data.items():
            if key in ["category_id", "meal_types", "ingredients"]:
                continue
            if isinstance(value, str):
                value = value.strip()
            setattr(dish, key, value)

        db.commit()
        db.refresh(dish)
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
            select(distinct(Dish.category))
            .where(Dish.restaurant_id == restaurant_id, Dish.category.is_not(None))
            .order_by(Dish.category.asc())
        )
        return [c for c in db.scalars(stmt).all() if c]

    @staticmethod
    def get_all_available_tags(db: Session) -> dict:
        """Lấy danh sách các thẻ đặc tính (tags), bao gồm:
        - context_tags: các tag chuẩn từ ma trận luật context_rules (ưu tiên cho gợi ý CARS)
        - custom_tags: các tag khác đã được dùng trên các món ăn hiện có
        - all_tags: tập hợp kết hợp đầy đủ
        """
        from server.app.models.context_rule import ContextRule

        # 1. Lấy context_tags từ bảng context_rules
        rules = db.execute(select(ContextRule).where(ContextRule.is_active == True)).scalars().all()
        context_tag_set = set()
        for r in rules:
            if r.suggested_tags:
                for t in r.suggested_tags:
                    t_clean = t.strip()
                    if t_clean:
                        context_tag_set.add(t_clean)

        # 2. Lấy existing_tags từ bảng dishes
        try:
            existing_tags_raw = db.execute(
                text("SELECT DISTINCT unnest(tags) FROM dishes WHERE tags IS NOT NULL")
            ).scalars().all()
        except Exception:
            existing_tags_raw = []

        all_dish_tags = set(t.strip() for t in existing_tags_raw if t and t.strip())
        custom_tag_set = all_dish_tags - context_tag_set

        return {
            "context_tags": sorted(list(context_tag_set)),
            "custom_tags": sorted(list(custom_tag_set)),
            "all_tags": sorted(list(context_tag_set | all_dish_tags)),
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
