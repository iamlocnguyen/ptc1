"""Master ingredient catalog service using `ingredient_seasons`, `allergens`, and `ingredient_allergens`."""
from typing import List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import delete, exists, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from server.app.models.allergen import Allergen, IngredientAllergen
from server.app.models.ingredient import DishIngredient, Ingredient, IngredientSeason
from server.app.models.ingredient_group import IngredientGroup
from server.app.models.season import Season
from server.app.schemas.ingredient import (
    IngredientCreate,
    IngredientListResponse,
    IngredientResponse,
    IngredientUpdate,
)


class IngredientService:
    """CRUD service for global ingredients, seasonal mappings, and allergen group links."""

    @staticmethod
    def _to_response(ing: Ingredient, dish_count: int = 0) -> IngredientResponse:
        return IngredientResponse(
            id=int(ing.id or 0),
            name=ing.name,
            description=ing.description,
            group_id=ing.group_id,
            group_name=ing.group.name if ing.group else None,
            allergen_group=ing.allergen_group,
            weather_season_id=ing.weather_season_id,
            is_active=ing.is_active,
            dish_count=dish_count,
            created_at=ing.created_at,
        )

    @staticmethod
    def get_allergen_options(db: Session, canonical_only: bool = False) -> List[str]:
        """Return all allergen group names from the `allergens` table."""
        return list(db.scalars(select(Allergen.name).order_by(Allergen.name.asc())).all())

    @staticmethod
    def get_ingredients(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        group_id: Optional[int] = None,
        allergen_group: Optional[str] = None,
        is_active_only: bool = False,
    ) -> IngredientListResponse:
        stmt = select(Ingredient).options(
            joinedload(Ingredient.group),
            selectinload(Ingredient.season_links),
            selectinload(Ingredient.allergen_links).joinedload(IngredientAllergen.allergen),
        )
        count_stmt = select(func.count(Ingredient.id))

        if is_active_only:
            stmt = stmt.where(Ingredient.is_active.is_(True))
            count_stmt = count_stmt.where(Ingredient.is_active.is_(True))
        if group_id is not None:
            stmt = stmt.where(Ingredient.group_id == group_id)
            count_stmt = count_stmt.where(Ingredient.group_id == group_id)
        if allergen_group and allergen_group.strip():
            ag = allergen_group.strip().lower()
            cond = exists(
                select(IngredientAllergen.ingredient_id)
                .join(Allergen, IngredientAllergen.allergen_id == Allergen.id)
                .where(
                    IngredientAllergen.ingredient_id == Ingredient.id,
                    (func.lower(Allergen.name) == ag) | (func.lower(Allergen.code) == ag),
                )
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        if search and search.strip():
            kw = f"%{search.strip()}%"
            stmt = stmt.where(Ingredient.name.ilike(kw))
            count_stmt = count_stmt.where(Ingredient.name.ilike(kw))

        total = int(db.scalar(count_stmt) or 0)
        items = list(
            db.scalars(stmt.order_by(Ingredient.name.asc()).offset(skip).limit(limit)).unique().all()
        )
        ing_ids = [int(i.id) for i in items if i.id is not None]
        counts: dict = {}
        if ing_ids:
            rows = db.execute(
                select(DishIngredient.ingredient_id, func.count(DishIngredient.dish_id))
                .where(DishIngredient.ingredient_id.in_(ing_ids))
                .group_by(DishIngredient.ingredient_id)
            ).all()
            counts = {int(iid): int(cnt) for iid, cnt in rows}

        return IngredientListResponse(
            total=total,
            items=[IngredientService._to_response(i, counts.get(int(i.id or 0), 0)) for i in items],
        )

    @staticmethod
    def get_ingredient_by_id(db: Session, ingredient_id: int) -> IngredientResponse:
        ing = db.scalar(
            select(Ingredient)
            .options(
                joinedload(Ingredient.group),
                selectinload(Ingredient.season_links),
                selectinload(Ingredient.allergen_links).joinedload(IngredientAllergen.allergen),
            )
            .where(Ingredient.id == ingredient_id)
        )
        if not ing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nguyên liệu.")
        dish_count = int(
            db.scalar(select(func.count(DishIngredient.dish_id)).where(DishIngredient.ingredient_id == ingredient_id)) or 0
        )
        return IngredientService._to_response(ing, dish_count)

    @staticmethod
    def _sync_season(db: Session, ingredient_id: int, season_id: Optional[int]) -> None:
        db.execute(delete(IngredientSeason).where(IngredientSeason.ingredient_id == ingredient_id))
        if season_id is not None and db.get(Season, season_id):
            db.add(IngredientSeason(ingredient_id=ingredient_id, season_id=season_id))

    @staticmethod
    def _sync_allergen(db: Session, ingredient_id: int, allergen_group: Optional[str]) -> None:
        db.execute(delete(IngredientAllergen).where(IngredientAllergen.ingredient_id == ingredient_id))
        if allergen_group and allergen_group.strip():
            ag = allergen_group.strip().lower()
            al = db.scalars(
                select(Allergen).where((func.lower(Allergen.name) == ag) | (func.lower(Allergen.code) == ag))
            ).first()
            if al and al.id is not None:
                db.add(IngredientAllergen(ingredient_id=ingredient_id, allergen_id=int(al.id)))

    @staticmethod
    def create_ingredient(db: Session, data: IngredientCreate) -> IngredientResponse:
        clean_name = " ".join(data.name.split())
        existing = db.scalar(select(Ingredient).where(func.lower(Ingredient.name) == clean_name.lower()))
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Nguyên liệu '{clean_name}' đã tồn tại.")
        if data.group_id is not None and not db.get(IngredientGroup, data.group_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhóm nguyên liệu.")

        ing = Ingredient(
            name=clean_name,
            description=data.description.strip() if data.description else None,
            group_id=data.group_id,
            is_active=data.is_active,
        )
        db.add(ing)
        db.flush()
        IngredientService._sync_season(db, int(ing.id), data.weather_season_id)
        IngredientService._sync_allergen(db, int(ing.id), data.allergen_group)
        db.commit()
        return IngredientService.get_ingredient_by_id(db, int(ing.id))

    @staticmethod
    def update_ingredient(db: Session, ingredient_id: int, data: IngredientUpdate) -> IngredientResponse:
        ing = db.get(Ingredient, ingredient_id)
        if not ing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nguyên liệu.")

        if data.name is not None:
            clean_name = " ".join(data.name.split())
            dup = db.scalar(
                select(Ingredient).where(func.lower(Ingredient.name) == clean_name.lower(), Ingredient.id != ingredient_id)
            )
            if dup:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Nguyên liệu '{clean_name}' đã tồn tại.")
            ing.name = clean_name
        if "description" in data.model_fields_set:
            ing.description = data.description.strip() if data.description else None
        if "group_id" in data.model_fields_set:
            if data.group_id is not None and not db.get(IngredientGroup, data.group_id):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhóm nguyên liệu.")
            ing.group_id = data.group_id
        if "is_active" in data.model_fields_set and data.is_active is not None:
            ing.is_active = data.is_active
        if "weather_season_id" in data.model_fields_set:
            IngredientService._sync_season(db, ingredient_id, data.weather_season_id)
        if "allergen_group" in data.model_fields_set:
            IngredientService._sync_allergen(db, ingredient_id, data.allergen_group)

        db.commit()
        return IngredientService.get_ingredient_by_id(db, ingredient_id)

    @staticmethod
    def delete_ingredient(db: Session, ingredient_id: int) -> Tuple[bool, str]:
        ing = db.get(Ingredient, ingredient_id)
        if not ing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nguyên liệu.")
        ref_count = int(
            db.scalar(select(func.count(DishIngredient.dish_id)).where(DishIngredient.ingredient_id == ingredient_id)) or 0
        )
        if ref_count > 0:
            # Per Section 3.4.3: soft-deactivate referenced ingredients
            ing.is_active = False
            db.commit()
            return True, f"Đã tạm ẩn nguyên liệu '{ing.name}' vì đang được dùng bởi {ref_count} món ăn."
        db.delete(ing)
        db.commit()
        return True, f"Đã xóa nguyên liệu '{ing.name}'."
