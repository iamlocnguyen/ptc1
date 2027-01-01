"""Repository for `weather_labels` and `weather_records` cache persistence."""
from datetime import datetime
from typing import List, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from server.app.models.weather_label import WeatherLabel
from server.app.models.weather_record import WeatherRecord
from server.app.repositories.base_repository import BaseRepository


class WeatherRepository(BaseRepository[WeatherRecord]):
    """Data-access layer for weather label rules and 30-minute cached weather telemetry."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, WeatherRecord)

    def list_labels(self, *, active_only: bool = False) -> List[WeatherLabel]:
        """Return weather labels ordered by `priority DESC, id ASC`."""
        stmt = select(WeatherLabel)
        if active_only:
            stmt = stmt.where(WeatherLabel.is_active.is_(True))
        return list(self.db.scalars(stmt.order_by(WeatherLabel.priority.desc(), WeatherLabel.id.asc())).all())

    def find_label_by_id(self, label_id: int) -> Optional[WeatherLabel]:
        """Find a weather label by primary key."""
        return self.db.get(WeatherLabel, label_id)

    def find_label_by_code(self, code: str) -> Optional[WeatherLabel]:
        """Find a weather label by exact uppercase code."""
        return self.db.scalars(select(WeatherLabel).where(WeatherLabel.code == code)).first()

    def find_valid_cached_record(self, location_key: str, cutoff: datetime) -> Optional[WeatherRecord]:
        """Return the latest record for `location_key` fetched at or after `cutoff`."""
        return self.db.scalars(
            select(WeatherRecord)
            .where(WeatherRecord.location_key == location_key, WeatherRecord.fetched_at >= cutoff)
            .order_by(desc(WeatherRecord.fetched_at))
            .limit(1)
        ).first()

    def find_by_location_and_slot(
        self,
        location_key: str,
        forecast_for: datetime,
    ) -> Optional[WeatherRecord]:
        """Look up a weather cache row by `(location_key, forecast_for)` unique slot."""
        return self.db.scalars(
            select(WeatherRecord).where(
                WeatherRecord.location_key == location_key,
                WeatherRecord.forecast_for == forecast_for,
            )
        ).first()

    def list_recent_records(self, limit: int = 50) -> List[WeatherRecord]:
        """Return recent cached weather records ordered newest-first."""
        return list(
            self.db.scalars(select(WeatherRecord).order_by(desc(WeatherRecord.fetched_at)).limit(limit)).all()
        )
