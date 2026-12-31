from datetime import time
from typing import List

from fastapi import Depends
from sqlalchemy.orm import Session

from server.app.core.exceptions import ConflictError, NotFoundError
from server.app.db.session import get_db
from server.app.models.meal_type import MealType
from server.app.repositories.meal_type_repository import MealTypeRepository
from server.app.schemas.meal_type import MealTypeCreate


DEFAULT_MEAL_TYPES = [
    {
        "code": "breakfast",
        "name": "Bữa sáng",
        "description": "Các món ăn nhẹ nhàng, giàu năng lượng cho buổi sáng.",
        "start_time": time(6, 0, 0),
        "end_time": time(10, 0, 0),
        "sort_order": 1,
    },
    {
        "code": "lunch",
        "name": "Bữa trưa",
        "description": "Các món cơm đĩa, phở bún đầy đủ dưỡng chất cho bữa trưa.",
        "start_time": time(11, 0, 0),
        "end_time": time(14, 0, 0),
        "sort_order": 2,
    },
    {
        "code": "dinner",
        "name": "Bữa tối",
        "description": "Các món ăn gia đình, lẩu nướng, món ấm cúng cho bữa tối.",
        "start_time": time(17, 30, 0),
        "end_time": time(21, 30, 0),
        "sort_order": 3,
    },
    {
        "code": "snack",
        "name": "Bữa xế / Ăn vặt",
        "description": "Trà sữa, bánh ngọt, đồ ăn vặt buổi chiều hoặc đêm.",
        "start_time": time(14, 30, 0),
        "end_time": time(17, 0, 0),
        "sort_order": 4,
    },
    {
        "code": "all_day",
        "name": "Cả ngày",
        "description": "Phục vụ suốt ngày, bất kỳ khung giờ nào.",
        "start_time": None,
        "end_time": None,
        "sort_order": 5,
    },
]


class MealTypeService:
    """Dịch vụ nghiệp vụ quản lý các loại bữa ăn (theo mô hình DI giống `@Service` trong Spring).

    Args:
        repo: `MealTypeRepository` chịu trách nhiệm thao tác SQLAlchemy với bảng `meal_types`.
    """

    def __init__(self, repo: MealTypeRepository) -> None:
        self.repo = repo

    def seed_default_meal_types(self) -> List[MealType]:
        """Tự động seed các loại bữa ăn cơ bản nếu chưa tồn tại.

        Returns:
            Danh sách các thực thể `MealType` mặc định (cả bản ghi cũ lẫn mới tạo).
        """
        results: List[MealType] = []
        for item in DEFAULT_MEAL_TYPES:
            existing = self.repo.find_by_code(item["code"])
            if existing is not None:
                results.append(existing)
                continue

            meal_type = MealType(
                code=item["code"],
                name=item["name"],
                description=item["description"],
                start_time=item["start_time"],
                end_time=item["end_time"],
                sort_order=item["sort_order"],
                is_active=True,
            )
            self.repo.add(meal_type)
            results.append(meal_type)

        self.repo.commit()
        return results

    def get_all_meal_types(self, active_only: bool = True) -> List[MealType]:
        """Lấy danh sách các loại bữa ăn sắp xếp theo `sort_order`.

        Args:
            active_only: Nếu `True`, chỉ lấy các loại bữa ăn đang hoạt động.

        Returns:
            Danh sách thực thể `MealType`.
        """
        return self.repo.find_all(active_only=active_only)

    def get_meal_type_by_id(self, meal_type_id: int) -> MealType:
        """Lấy chi tiết một loại bữa ăn.

        Args:
            meal_type_id: Mã định danh loại bữa ăn.

        Returns:
            Thực thể `MealType` tương ứng.

        Raises:
            NotFoundError: Khi không tồn tại loại bữa ăn có `meal_type_id`.
        """
        meal_type = self.repo.find_by_id(meal_type_id)
        if meal_type is None:
            raise NotFoundError(f"Không tìm thấy loại bữa ăn với ID {meal_type_id}.")
        return meal_type

    def create_meal_type(self, data: MealTypeCreate) -> MealType:
        """Tạo mới một loại bữa ăn.

        Args:
            data: Dữ liệu tạo loại bữa ăn đã được Pydantic validate.

        Returns:
            Thực thể `MealType` vừa được lưu vào cơ sở dữ liệu.

        Raises:
            ConflictError: Khi `code` (sau khi chuẩn hóa chữ thường) đã tồn tại.
        """
        code_clean = data.code.strip().lower()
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
    """Dependency cung cấp `MealTypeService` đã gắn `MealTypeRepository` cho FastAPI."""
    return MealTypeService(MealTypeRepository(db))
