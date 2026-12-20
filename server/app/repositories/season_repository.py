"""Repository thao tác dữ liệu bảng `seasons` qua SQLAlchemy Session."""

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.app.models.season import Season


class SeasonRepository:
    """Lớp truy xuất cơ sở dữ liệu cho thực thể `Season` (tương đương `@Repository` trong Spring).

    Args:
        db: Phiên làm việc SQLAlchemy được inject cho mỗi request hoặc tác vụ.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def find_by_id(self, season_id: int) -> Optional[Season]:
        """Tìm một mùa theo khóa chính `id`.

        Args:
            season_id: Mã định danh mùa cần tra cứu.

        Returns:
            Thực thể `Season` nếu tồn tại, ngược lại trả `None`.
        """
        return self.db.get(Season, season_id)

    def find_all(self, active_only: bool = True) -> List[Season]:
        """Lấy danh sách mùa sắp xếp theo `sort_order`, sau đó `id`.

        Args:
            active_only: Nếu `True`, chỉ trả các mùa đang kích hoạt (`is_active=True`).

        Returns:
            Danh sách thực thể `Season`.
        """
        stmt = select(Season).order_by(Season.sort_order, Season.id)
        if active_only:
            stmt = stmt.where(Season.is_active.is_(True))
        return list(self.db.scalars(stmt).all())

    def add(self, season: Season) -> Season:
        """Đưa bản ghi `Season` mới vào session hiện tại (chưa commit)."""
        self.db.add(season)
        return season

    def commit(self) -> None:
        """Ghi nhận toàn bộ thay đổi đang chờ trong session xuống cơ sở dữ liệu."""
        self.db.commit()
