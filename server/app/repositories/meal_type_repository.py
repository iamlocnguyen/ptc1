"""Repository thao tác dữ liệu bảng `meal_types` qua SQLAlchemy Session."""

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.app.models.meal_type import MealType


class MealTypeRepository:
    """Lớp truy xuất cơ sở dữ liệu cho thực thể `MealType` (tương đương `@Repository` trong Spring).

    Args:
        db: Phiên làm việc SQLAlchemy được inject cho mỗi request hoặc tác vụ.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def find_by_id(self, meal_type_id: int) -> Optional[MealType]:
        """Tìm loại bữa ăn theo khóa chính `id`.

        Args:
            meal_type_id: Mã định danh loại bữa ăn.

        Returns:
            Thực thể `MealType` nếu tồn tại, ngược lại trả `None`.
        """
        return self.db.get(MealType, meal_type_id)

    def find_by_code(self, code: str) -> Optional[MealType]:
        """Tìm loại bữa ăn theo mã `code` duy nhất.

        Args:
            code: Mã bữa ăn đã chuẩn hóa (chữ thường, đã strip).

        Returns:
            Thực thể `MealType` nếu tồn tại, ngược lại trả `None`.
        """
        stmt = select(MealType).where(MealType.code == code)
        return self.db.scalar(stmt)

    def find_all(self, active_only: bool = True) -> List[MealType]:
        """Lấy danh sách loại bữa ăn sắp xếp theo `sort_order`, sau đó `id`.

        Args:
            active_only: Nếu `True`, chỉ lấy các loại bữa ăn đang hoạt động.

        Returns:
            Danh sách thực thể `MealType`.
        """
        stmt = select(MealType)
        if active_only:
            stmt = stmt.where(MealType.is_active.is_(True))
        stmt = stmt.order_by(MealType.sort_order.asc(), MealType.id.asc())
        return list(self.db.scalars(stmt).all())

    def add(self, meal_type: MealType) -> MealType:
        """Đưa bản ghi `MealType` mới vào session hiện tại (chưa commit)."""
        self.db.add(meal_type)
        return meal_type

    def save(self, meal_type: MealType) -> MealType:
        """Lưu mới một loại bữa ăn, commit và refresh để lấy đủ dữ liệu DB sinh ra.

        Args:
            meal_type: Thực thể `MealType` cần lưu.

        Returns:
            Thực thể `MealType` đã được persist và refresh.
        """
        self.db.add(meal_type)
        self.db.commit()
        self.db.refresh(meal_type)
        return meal_type

    def commit(self) -> None:
        """Ghi nhận toàn bộ thay đổi đang chờ trong session xuống cơ sở dữ liệu."""
        self.db.commit()
