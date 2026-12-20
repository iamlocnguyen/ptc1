from typing import List, Optional

from fastapi import Depends
from sqlalchemy.orm import Session

from server.app.core.exceptions import NotFoundError
from server.app.db.session import get_db
from server.app.models.season import Season
from server.app.repositories.season_repository import SeasonRepository


class SeasonService:
    """Dịch vụ nghiệp vụ quản lý các mùa trong năm (theo mô hình DI giống `@Service` trong Spring).

    Args:
        repo: `SeasonRepository` chịu trách nhiệm thao tác SQLAlchemy với bảng `seasons`.
    """

    DEFAULT_SEASONS = [
        {
            "id": 1,
            "code": "spring",
            "name": "Xuân",
            "description": "Mùa xuân ấm áp",
            "start_date": "02-01",
            "end_date": "04-30",
            "sort_order": 1,
        },
        {
            "id": 2,
            "code": "summer",
            "name": "Hạ",
            "description": "Mùa hè nắng nóng",
            "start_date": "05-01",
            "end_date": "08-31",
            "sort_order": 2,
        },
        {
            "id": 3,
            "code": "autumn",
            "name": "Thu",
            "description": "Mùa thu mát mẻ",
            "start_date": "09-01",
            "end_date": "11-30",
            "sort_order": 3,
        },
        {
            "id": 4,
            "code": "winter",
            "name": "Đông",
            "description": "Mùa đông lạnh giá",
            "start_date": "12-01",
            "end_date": "01-31",
            "sort_order": 4,
        },
        {
            "id": 5,
            "code": "all_year",
            "name": "Quanh năm",
            "description": "Áp dụng quanh năm cho nguyên liệu phổ biến",
            "start_date": None,
            "end_date": None,
            "sort_order": 5,
        },
    ]

    def __init__(self, repo: SeasonRepository) -> None:
        self.repo = repo

    def seed_default_seasons(self) -> int:
        """Đảm bảo 5 mùa cố định (1..4 theo mùa, 5=Quanh năm) luôn hiện diện.

        Returns:
            Số lượng bản ghi mùa mới được chèn vào cơ sở dữ liệu.
        """
        count = 0
        for item in self.DEFAULT_SEASONS:
            existing = self.repo.find_by_id(item["id"])
            if existing is None:
                season = Season(
                    id=item["id"],
                    code=item["code"],
                    name=item["name"],
                    description=item["description"],
                    start_date=item["start_date"],
                    end_date=item["end_date"],
                    sort_order=item["sort_order"],
                    is_active=True,
                )
                self.repo.add(season)
                count += 1
                continue

            existing.code = item["code"]
            existing.name = item["name"]
            existing.description = item["description"]
            existing.sort_order = item["sort_order"]
            if existing.start_date is None or existing.end_date is None:
                existing.start_date = item["start_date"]
                existing.end_date = item["end_date"]

        self.repo.commit()
        return count

    def get_all_seasons(self, active_only: bool = True) -> List[Season]:
        """Lấy danh sách các mùa (tự đảm bảo dữ liệu mặc định trước khi truy vấn).

        Args:
            active_only: Nếu `True`, chỉ trả các mùa đang kích hoạt.

        Returns:
            Danh sách thực thể `Season`.
        """
        self.seed_default_seasons()
        return self.repo.find_all(active_only=active_only)

    def get_by_id(self, season_id: int) -> Optional[Season]:
        """Lấy thông tin mùa theo ID (trả `None` nếu không tìm thấy).

        Args:
            season_id: Mã định danh mùa cần tra cứu.

        Returns:
            Thực thể `Season` nếu tồn tại, ngược lại trả `None`.
        """
        self.seed_default_seasons()
        return self.repo.find_by_id(season_id)

    def get_by_id_or_raise(self, season_id: int) -> Season:
        """Lấy thông tin mùa theo ID hoặc ném `NotFoundError` nếu không tồn tại.

        Args:
            season_id: Mã định danh mùa cần tra cứu.

        Returns:
            Thực thể `Season` tương ứng.

        Raises:
            NotFoundError: Khi không có mùa nào ứng với `season_id`.
        """
        season = self.get_by_id(season_id)
        if season is None:
            raise NotFoundError(f"Không tìm thấy mùa có ID: {season_id}")
        return season

    def get_season_by_date(self, month: int, day: int) -> Optional[Season]:
        """Tra cứu mùa phù hợp theo tháng và ngày trong năm (định dạng MM-DD).

        Args:
            month: Tháng trong năm (1..12).
            day: Ngày trong tháng (1..31).

        Returns:
            Thực thể `Season` khớp khoảng ngày, hoặc `None` nếu không khớp.
        """
        target = f"{month:02d}-{day:02d}"
        seasons = self.get_all_seasons(active_only=True)
        for season in seasons:
            if season.code == "all_year" or not season.start_date or not season.end_date:
                continue

            if season.start_date <= season.end_date:
                # Mùa trong năm dương lịch (Xuân: 02-01 đến 04-30, Hạ: 05-01 đến 08-31, Thu: 09-01 đến 11-30)
                if season.start_date <= target <= season.end_date:
                    return season
            else:
                # Mùa Đông vắt qua năm mới (12-01 đến 01-31)
                if target >= season.start_date or target <= season.end_date:
                    return season
        return None


def get_season_service(db: Session = Depends(get_db)) -> SeasonService:
    """Dependency cung cấp `SeasonService` đã gắn `SeasonRepository` cho FastAPI."""
    return SeasonService(SeasonRepository(db))
