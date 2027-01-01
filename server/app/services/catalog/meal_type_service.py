"""Service managing the 6 standard meal types (`meal_types`, Table 3.25)."""
from typing import List

from fastapi import Depends
from sqlalchemy.orm import Session

from server.app.cores.exceptions import ConflictError, NotFoundError
from server.app.cores.recommendation_config import MEAL_TYPE_SPECS
from server.app.dbs.session import get_db
from server.app.models.meal_type import MealType
from server.app.repositories.meal_type_repository import MealTypeRepository
from server.app.dtos.meal_type import MealTypeCreate


class MealTypeService:
    """Manages the 6 normalized meal periods from `MEAL_TYPE_SPECS` (Table 3.25)."""

    def __init__(self, repo: MealTypeRepository) -> None:
        self.repo = repo

    def seed_default_meal_types(self) -> List[MealType]:
        """Ensure the 6 uppercase Word meal types exist in `meal_types`."""
        results: List[MealType] = []
        for code, name, desc, start_time, end_time, sort_order, _, _ in MEAL_TYPE_SPECS:
            existing = self.repo.find_by_code(code)
            if existing is not None:
                results.append(existing)
                continue

            meal_type = MealType(
                code=code,
                name=name,
                description=desc,
                start_time=start_time,
                end_time=end_time,
                sort_order=sort_order,
                is_active=True,
            )
            self.repo.add(meal_type)
            results.append(meal_type)

        self.repo.commit()
        return results

    def get_all_meal_types(self, active_only: bool = True) -> List[MealType]:
        """Return meal types ordered by `sort_order`."""
        return self.repo.find_all(active_only=active_only)

    def get_meal_type_by_id(self, meal_type_id: int) -> MealType:
        """Return a meal type by ID or raise NotFoundError."""
        meal_type = self.repo.find_by_id(meal_type_id)
        if meal_type is None:
            raise NotFoundError(f"Không tìm thấy loại bữa ăn với ID {meal_type_id}.")
        return meal_type

    def create_meal_type(self, data: MealTypeCreate) -> MealType:
        """Create a new meal type with uppercase code."""
        code_clean = data.code.strip().upper()
        if self.repo.find_by_code(code_clean) is not None:
            raise ConflictError(f"Mã bữa ăn '{code_clean}' đã tồn tại trong hệ thống.")

        meal_type = MealType(
            code=code_clean,
            name=data.name.strip(),
            description=data.description.strip() if data.description else None,
            start_time=data.start_time,
            end_time=data.end_time,
            sort_order=data.sort_order,
            is_active=data.is_active,
        )
        return self.repo.save(meal_type)


def get_meal_type_service(db: Session = Depends(get_db)) -> MealTypeService:
    """FastAPI dependency providing `MealTypeService`."""
    return MealTypeService(MealTypeRepository(db))
