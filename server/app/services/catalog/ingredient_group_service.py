"""Service managing master ingredient groups (`ingredient_groups`)."""
from typing import List

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.app.dtos.ingredient_group import (
    IngredientGroupCreate,
    IngredientGroupResponse,
    IngredientGroupUpdate,
)
from server.app.models.ingredient_group import IngredientGroup
from server.app.repositories.ingredient_group_repository import IngredientGroupRepository


class IngredientGroupService:
    """CRUD service for ingredient groups with safe/forced deletion."""

    @staticmethod
    def get_groups(db: Session, is_active_only: bool = False) -> List[IngredientGroupResponse]:
        """List ingredient groups with member counts."""
        rows = IngredientGroupRepository(db).list_with_counts(is_active_only=is_active_only)
        return [
            IngredientGroupResponse(
                id=grp.id,
                name=grp.name,
                description=grp.description,
                display_order=grp.display_order,
                is_active=grp.is_active,
                created_at=grp.created_at,
                ingredient_count=ing_count,
            )
            for grp, ing_count in rows
        ]

    @staticmethod
    def get_group_by_id(db: Session, group_id: int) -> IngredientGroupResponse:
        """Return one ingredient group with its member count."""
        repo = IngredientGroupRepository(db)
        grp = repo.find_by_id(group_id)
        if not grp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy nhóm nguyên liệu có ID {group_id}",
            )
        return IngredientGroupResponse(
            id=grp.id,
            name=grp.name,
            description=grp.description,
            display_order=grp.display_order,
            is_active=grp.is_active,
            created_at=grp.created_at,
            ingredient_count=repo.count_ingredients(group_id),
        )

    @staticmethod
    def create_group(db: Session, data: IngredientGroupCreate) -> IngredientGroupResponse:
        """Create a new ingredient group, rejecting duplicate names."""
        repo = IngredientGroupRepository(db)
        clean_name = data.name.strip()
        if repo.find_by_name_ci(clean_name):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Nhóm nguyên liệu '{clean_name}' đã tồn tại trong hệ thống.",
            )
        grp = repo.save(
            IngredientGroup(
                name=clean_name,
                description=data.description.strip() if data.description else None,
                display_order=data.display_order,
                is_active=data.is_active,
            ),
            commit=True,
        )
        return IngredientGroupResponse(
            id=grp.id,
            name=grp.name,
            description=grp.description,
            display_order=grp.display_order,
            is_active=grp.is_active,
            created_at=grp.created_at,
            ingredient_count=0,
        )

    @staticmethod
    def update_group(
        db: Session, group_id: int, data: IngredientGroupUpdate
    ) -> IngredientGroupResponse:
        """Update an existing ingredient group."""
        repo = IngredientGroupRepository(db)
        grp = repo.find_by_id(group_id)
        if not grp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy nhóm nguyên liệu có ID {group_id}",
            )
        new_name = data.name.strip() if data.name is not None else None
        if new_name and new_name.lower() != grp.name.lower():
            if repo.find_by_name_ci(new_name, exclude_id=group_id):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Nhóm nguyên liệu '{new_name}' đã tồn tại.",
                )
            grp.name = new_name
        if "description" in data.model_fields_set:
            grp.description = (
                data.description.strip()
                if (data.description and data.description.strip())
                else None
            )
        if data.display_order is not None:
            grp.display_order = data.display_order
        if data.is_active is not None:
            grp.is_active = data.is_active
        repo.save(grp, commit=True)
        return IngredientGroupResponse(
            id=grp.id,
            name=grp.name,
            description=grp.description,
            display_order=grp.display_order,
            is_active=grp.is_active,
            created_at=grp.created_at,
            ingredient_count=repo.count_ingredients(group_id),
        )

    @staticmethod
    def delete_group(db: Session, group_id: int, force: bool = False) -> None:
        """Delete an ingredient group; blocks if members exist unless `force=True`."""
        repo = IngredientGroupRepository(db)
        grp = repo.find_by_id(group_id)
        if not grp:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy nhóm nguyên liệu có ID {group_id}",
            )
        ing_count = repo.count_ingredients(group_id)
        if ing_count > 0 and not force:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Không thể xóa nhóm '{grp.name}' vì đang có {ing_count} nguyên liệu thuộc nhóm này. Hãy chuyển các nguyên liệu sang nhóm khác hoặc chọn xóa bắt buộc.",
            )
        if ing_count > 0 and force:
            repo.detach_ingredients(group_id)
        repo.delete(grp)
        repo.commit()
