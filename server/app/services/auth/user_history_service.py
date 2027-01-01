"""User interaction history service (`user_history`) backed by `UserHistoryRepository`."""
from datetime import datetime, timedelta, timezone
import logging
import os
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.app.cores.recommendation_config import CATEGORY_SCORE_VIEW_DISH_DELTA
from server.app.cores.url_validation import public_restaurant_image
from server.app.dtos.user_history import UserHistoryCreate, UserHistoryItem
from server.app.models.user_history import UserHistory
from server.app.repositories.dish_repository import DishRepository
from server.app.repositories.restaurant_repository import RestaurantRepository
from server.app.repositories.user_history_repository import UserHistoryRepository
from server.app.repositories.user_repository import UserRepository
from server.app.services.auth.user_category_preference_service import UserCategoryPreferenceService

logger = logging.getLogger(__name__)

VN_TZ = timezone(timedelta(hours=7))

_ACTION_ALIAS = {
    "view": "VIEW_RESTAURANT",
    "view_restaurant": "VIEW_RESTAURANT",
    "view_dish": "VIEW_DISH",
    "click": "CLICK",
    "check_in": "VIEW_RESTAURANT",
    "favorite": "FAVORITE",
    "favourite": "FAVORITE",
    "search": "SEARCH",
}


def _current_utc_datetime() -> datetime:
    raw_iso = os.environ.get("PTC1_DEMO_ISO_NOW", "").strip()
    if raw_iso:
        try:
            parsed = datetime.fromisoformat(raw_iso.replace("Z", "+00:00"))
            return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
        except (ValueError, TypeError):
            pass
    return datetime.now(timezone.utc)


def _normalize_action(raw: str) -> str:
    mapped = _ACTION_ALIAS.get(str(raw or "").strip().lower())
    if not mapped:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Loại hành động không hợp lệ.",
        )
    return mapped


class UserHistoryService:
    """Records user views/clicks/favourites/searches and updates category interest scores."""

    @staticmethod
    def _to_item(record: UserHistory) -> UserHistoryItem:
        rest = record.restaurant
        return UserHistoryItem(
            id=int(record.id or 0),
            user_id=int(record.user_id),
            restaurant_id=int(record.restaurant_id or 0),
            action_type=record.action_type,
            weather_label=record.weather_label,
            created_at=record.created_at,
            restaurant_name=rest.name if rest else "Quán ăn",
            restaurant_address=rest.address if rest else "",
            restaurant_image_url=public_restaurant_image(rest.image_url) if rest else None,
            restaurant_rating=rest.rating if rest else None,
            restaurant_reviews_count=int(rest.reviews_count or 0) if rest else 0,
            latitude=rest.latitude if rest else None,
            longitude=rest.longitude if rest else None,
        )

    @staticmethod
    def record_history(db: Session, data: UserHistoryCreate) -> UserHistoryItem:
        """Record a user interaction event; applies +1 category score once per dish per day for VIEW_DISH."""
        user_repo = UserRepository(db)
        rest_repo = RestaurantRepository(db)
        dish_repo = DishRepository(db)
        hist_repo = UserHistoryRepository(db)

        if not user_repo.find_by_id(data.user_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {data.user_id}.",
            )

        action_type = _normalize_action(data.action_type)
        restaurant = rest_repo.find_by_id(data.restaurant_id) if data.restaurant_id else None
        if data.restaurant_id and not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {data.restaurant_id}.",
            )

        dish_id = getattr(data, "dish_id", None)
        dish = dish_repo.find_by_id(dish_id) if dish_id else None
        if dish_id and not dish:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy món ăn với ID {dish_id}.",
            )
        if dish and restaurant is None:
            restaurant = rest_repo.find_by_id(dish.restaurant_id)

        weather_label_id: Optional[int] = None
        if data.weather_label:
            weather_label_id = hist_repo.find_weather_label_id_by_code(data.weather_label)

        now = _current_utc_datetime()

        # Section 3.5.7: Viewing a dish adds +1 to its category score at most once per dish per VN day
        if action_type == "VIEW_DISH" and dish is not None and dish.category_id is not None:
            vn_now = now.astimezone(VN_TZ)
            day_start_utc = vn_now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
            if not hist_repo.has_viewed_dish_since(data.user_id, int(dish.id), day_start_utc):
                UserCategoryPreferenceService.adjust_category_score(
                    db=db,
                    user_id=data.user_id,
                    category_id=int(dish.category_id),
                    delta=CATEGORY_SCORE_VIEW_DISH_DELTA,
                    commit=False,
                )

        record = UserHistory(
            user_id=data.user_id,
            action_type=action_type,
            restaurant_id=int(restaurant.id) if restaurant and restaurant.id is not None else None,
            dish_id=int(dish.id) if dish and dish.id is not None else None,
            search_query=getattr(data, "search_query", None),
            weather_label_id=weather_label_id,
            created_at=now,
        )
        record = hist_repo.save(record, commit=True)
        record.restaurant = restaurant
        return UserHistoryService._to_item(record)

    @staticmethod
    def purge_expired_history(db: Session, retention_days: int = 30) -> int:
        """Delete interaction logs older than `retention_days`."""
        cutoff = _current_utc_datetime() - timedelta(days=retention_days)
        return UserHistoryRepository(db).purge_older_than(cutoff)

    @staticmethod
    def list_user_history(
        db: Session,
        user_id: int,
        action_type: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> dict:
        """List a user's interaction history with optional action filter."""
        if not UserRepository(db).find_by_id(user_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        normalized = _normalize_action(action_type) if action_type else None
        total, rows = UserHistoryRepository(db).list_by_user(
            user_id=user_id,
            action_type=normalized,
            skip=skip,
            limit=limit,
        )
        return {"total": total, "items": [UserHistoryService._to_item(r) for r in rows]}
