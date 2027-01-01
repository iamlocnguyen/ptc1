"""Service layer for normalized 5-season catalog (`seasons`, Table 3.32)."""
from typing import List, Optional

from fastapi import Depends
from sqlalchemy.orm import Session

from server.app.cores.exceptions import NotFoundError
from server.app.cores.recommendation_config import SEASON_SPECS
from server.app.dbs.session import get_db
from server.app.models.season import Season
from server.app.repositories.season_repository import SeasonRepository


class SeasonService:
    """Manages the 5 normalized seasons (SPRING, SUMMER, AUTUMN, WINTER, ALL_YEAR)."""

    def __init__(self, repo: SeasonRepository) -> None:
        self.repo = repo

    def seed_default_seasons(self) -> int:
        """Ensure all 5 standard seasons from `SEASON_SPECS` exist in `seasons`.

        Returns:
            Number of newly inserted season rows.
        """
        count = 0
        for code, name, start_month, end_month in SEASON_SPECS:
            existing = self.repo.find_by_code(code)
            if existing is None:
                self.repo.add(
                    Season(
                        code=code,
                        name=name,
                        start_month=start_month,
                        end_month=end_month,
                    )
                )
                count += 1
                continue

            existing.name = name
            existing.start_month = start_month
            existing.end_month = end_month

        self.repo.commit()
        return count

    def get_all_seasons(self, active_only: bool = True) -> List[Season]:
        """Return all seasons, ensuring default catalog rows exist."""
        self.seed_default_seasons()
        return self.repo.find_all(active_only=active_only)

    def get_by_id(self, season_id: int) -> Optional[Season]:
        """Return a season by ID or None if not found."""
        self.seed_default_seasons()
        return self.repo.find_by_id(season_id)

    def get_by_id_or_raise(self, season_id: int) -> Season:
        """Return a season by ID or raise NotFoundError."""
        season = self.get_by_id(season_id)
        if season is None:
            raise NotFoundError(f"Không tìm thấy mùa có ID: {season_id}")
        return season

    def get_season_by_date(self, month: int, day: int = 1) -> Optional[Season]:
        """Resolve the active season for a given month (1..12), supporting wrap-around winter (11..1)."""
        _ = day
        seasons = self.get_all_seasons(active_only=True)
        for season in seasons:
            if season.code == "ALL_YEAR" or season.start_month is None or season.end_month is None:
                continue
            if season.start_month <= season.end_month:
                if season.start_month <= month <= season.end_month:
                    return season
            else:
                if month >= season.start_month or month <= season.end_month:
                    return season
        return None


def get_season_service(db: Session = Depends(get_db)) -> SeasonService:
    """FastAPI dependency providing `SeasonService`."""
    return SeasonService(SeasonRepository(db))
