"""Repository for `user_history` interaction logs and daily-view checks."""
from datetime import datetime
from typing import List, Optional, Tuple

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from server.app.models.user_history import UserHistory
from server.app.models.weather_label import WeatherLabel
from server.app.repositories.base_repository import BaseRepository


class UserHistoryRepository(BaseRepository[UserHistory]):
    """Data-access layer for `user_history`."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, UserHistory)

    def find_weather_label_id_by_code(self, code: str) -> Optional[int]:
        """Resolve an uppercase weather label code to its primary key ID."""
        wl = self.db.scalars(
            select(WeatherLabel).where(func.upper(WeatherLabel.code) == code.strip().upper())
        ).first()
        return int(wl.id) if wl and wl.id is not None else None

    def has_viewed_dish_since(self, user_id: int, dish_id: int, since_utc: datetime) -> bool:
        """Return `True` if a `VIEW_DISH` event already exists for the user/dish since `since_utc`."""
        existing = self.db.scalar(
            select(UserHistory.id).where(
                UserHistory.user_id == user_id,
                UserHistory.action_type == "VIEW_DISH",
                UserHistory.dish_id == dish_id,
                UserHistory.created_at >= since_utc,
            )
        )
        return existing is not None

    def purge_older_than(self, cutoff: datetime) -> int:
        """Delete history events created strictly before `cutoff` and commit."""
        res = self.db.execute(delete(UserHistory).where(UserHistory.created_at < cutoff))
        self.db.commit()
        return int(getattr(res, "rowcount", 0) or 0)

    def list_by_user(
        self,
        user_id: int,
        action_type: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[int, List[UserHistory]]:
        """Return `(total_count, page_items)` ordered newest-first with restaurant & weather joins."""
        conditions = [UserHistory.user_id == user_id]
        if action_type:
            conditions.append(UserHistory.action_type == action_type)
        total = int(self.db.scalar(select(func.count(UserHistory.id)).where(*conditions)) or 0)
        rows = list(
            self.db.scalars(
                select(UserHistory)
                .options(joinedload(UserHistory.restaurant), joinedload(UserHistory.weather_label_ref))
                .where(*conditions)
                .order_by(UserHistory.created_at.desc(), UserHistory.id.desc())
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )
        return total, rows
