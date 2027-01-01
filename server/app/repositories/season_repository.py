"""Repository thao tác dữ liệu bảng `seasons` qua SQLAlchemy Session."""

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.app.models.season import Season
from server.app.repositories.base_repository import BaseRepository


class SeasonRepository(BaseRepository[Season]):
    """Data-access repository for `seasons` (equivalent to Spring `@Repository`).

    Args:
        db: SQLAlchemy session injected per request or task.
    """

    def __init__(self, db: Session) -> None:
        super().__init__(db, Season)

    def find_by_id(self, season_id: int) -> Optional[Season]:
        """Find a season by primary key `id`."""
        return super().find_by_id(season_id)

    def find_by_code(self, code: str) -> Optional[Season]:
        """Find a season by its unique uppercase code (e.g. SPRING, ALL_YEAR)."""
        return self.db.scalars(select(Season).where(Season.code == code.upper())).first()

    def find_all(self, active_only: bool = True) -> List[Season]:
        """Return all normalized seasons ordered by `id` (Table 3.32 has no `is_active` column)."""
        _ = active_only
        stmt = select(Season).order_by(Season.id)
        return list(self.db.scalars(stmt).all())

    def add(self, season: Season) -> Season:
        """Đưa bản ghi `Season` mới vào session hiện tại (chưa commit)."""
        self.db.add(season)
        return season

    def commit(self) -> None:
        """Ghi nhận toàn bộ thay đổi đang chờ trong session xuống cơ sở dữ liệu."""
        self.db.commit()
