"""Master ingredient catalog service using `IngredientRepository`."""
from typing import List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.app.dtos.ingredient import (
    IngredientCreate,
    IngredientListResponse,
    IngredientResponse,
    IngredientUpdate,
)
from server.app.models.ingredient import Ingredient
from server.app.repositories.ingredient_repository import IngredientRepository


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
        _ = canonical_only
        return IngredientRepository(db).list_allergen_names()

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
        """List master ingredients matching optional search, group, allergen, and status filters."""
        repo = IngredientRepository(db)
        total, items = repo.list_filtered(
            skip=skip,
            limit=limit,
            search=search,
            group_id=group_id,
            allergen_group=allergen_group,
            is_active_only=is_active_only,
        )
        ing_ids = [int(i.id) for i in items if i.id is not None]
        counts = repo.get_dish_counts(ing_ids)
        return IngredientListResponse(
            total=total,
            items=[IngredientService._to_response(i, counts.get(int(i.id or 0), 0)) for i in items],
        )

    @staticmethod
    def get_ingredient_by_id(db: Session, ingredient_id: int) -> IngredientResponse:
        """Return one ingredient with its linked group, season, allergen, and dish count."""
        repo = IngredientRepository(db)
        ing = repo.find_with_relations(ingredient_id)
        if not ing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nguyên liệu.")
        return IngredientService._to_response(ing, repo.count_dishes(ingredient_id))

    @staticmethod
    def _sync_allergen(repo: IngredientRepository, ingredient_id: int, allergen_group: Optional[str]) -> None:
        allergen_id: Optional[int] = None
        if allergen_group and allergen_group.strip():
            al = repo.find_allergen_by_name_or_code(allergen_group)
            if al and al.id is not None:
                allergen_id = int(al.id)
        repo.replace_allergen(ingredient_id, allergen_id)

    @staticmethod
    def create_ingredient(db: Session, data: IngredientCreate) -> IngredientResponse:
        """Create a new ingredient and sync its season/allergen links."""
        repo = IngredientRepository(db)
        clean_name = " ".join(data.name.split())
        if repo.find_by_name_ci(clean_name):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Nguyên liệu '{clean_name}' đã tồn tại.")
        if data.group_id is not None and not repo.group_exists(data.group_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhóm nguyên liệu.")

        ing = Ingredient(
            name=clean_name,
            description=data.description.strip() if data.description else None,
            group_id=data.group_id,
            is_active=data.is_active,
        )
        repo.add(ing)
        repo.flush()
        repo.replace_season(int(ing.id), data.weather_season_id)
        IngredientService._sync_allergen(repo, int(ing.id), data.allergen_group)
        repo.commit()
        return IngredientService.get_ingredient_by_id(db, int(ing.id))

    @staticmethod
    def update_ingredient(db: Session, ingredient_id: int, data: IngredientUpdate) -> IngredientResponse:
        """Update an ingredient and optionally replace its season/allergen links."""
        repo = IngredientRepository(db)
        ing = repo.find_by_id(ingredient_id)
        if not ing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nguyên liệu.")

        if data.name is not None:
            clean_name = " ".join(data.name.split())
            if repo.find_by_name_ci(clean_name, exclude_id=ingredient_id):
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Nguyên liệu '{clean_name}' đã tồn tại.")
            ing.name = clean_name
        if "description" in data.model_fields_set:
            ing.description = data.description.strip() if data.description else None
        if "group_id" in data.model_fields_set:
            if data.group_id is not None and not repo.group_exists(data.group_id):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nhóm nguyên liệu.")
            ing.group_id = data.group_id
        if "is_active" in data.model_fields_set and data.is_active is not None:
            ing.is_active = data.is_active
        if "weather_season_id" in data.model_fields_set:
            repo.replace_season(ingredient_id, data.weather_season_id)
        if "allergen_group" in data.model_fields_set:
            IngredientService._sync_allergen(repo, ingredient_id, data.allergen_group)

        repo.commit()
        return IngredientService.get_ingredient_by_id(db, ingredient_id)

    @staticmethod
    def delete_ingredient(db: Session, ingredient_id: int) -> Tuple[bool, str]:
        """Soft-deactivate ingredients referenced by dishes; hard-delete unreferenced ones."""
        repo = IngredientRepository(db)
        ing = repo.find_by_id(ingredient_id)
        if not ing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy nguyên liệu.")
        ref_count = repo.count_dishes(ingredient_id)
        if ref_count > 0:
            ing.is_active = False
            repo.commit()
            return True, f"Đã tạm ẩn nguyên liệu '{ing.name}' vì đang được dùng bởi {ref_count} món ăn."
        repo.delete(ing)
        repo.commit()
        return True, f"Đã xóa nguyên liệu '{ing.name}'."
