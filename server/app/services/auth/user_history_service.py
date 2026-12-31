"""User interaction history service (`user_history`) with daily dish-view interest scoring."""
from datetime import datetime, timedelta, timezone
import logging
import os
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from server.app.core.recommendation_config import CATEGORY_SCORE_VIEW_DISH_DELTA
from server.app.core.url_validation import public_restaurant_image
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.models.user import User
from server.app.models.user_history import UserHistory
from server.app.models.weather_label import WeatherLabel
from server.app.schemas.user_history import UserHistoryCreate, UserHistoryItem
from server.app.services.system.opinion_service import OpinionService

logger = logging.getLogger(__name__)

VN_TZ = timezone(timedelta(hours=7))

_ACTION_ALIAS = {
    "view": "VIEW_RESTAURANT",
    "view_restaurant": "VIEW_RESTAURANT",
    "view_dish": "VIEW_DISH",
    "click_route": "CLICK",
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
        user = db.get(User, data.user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {data.user_id}.",
            )

        action_type = _normalize_action(data.action_type)
        restaurant = db.get(Restaurant, data.restaurant_id) if data.restaurant_id else None
        if data.restaurant_id and not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {data.restaurant_id}.",
            )

        dish_id = getattr(data, "dish_id", None)
        dish = db.get(Dish, dish_id) if dish_id else None
        if dish_id and not dish:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy món ăn với ID {dish_id}.",
            )
        if dish and restaurant is None:
            restaurant = db.get(Restaurant, dish.restaurant_id)

        weather_label_id: Optional[int] = None
        if data.weather_label:
            wl = db.scalars(
                select(WeatherLabel).where(func.upper(WeatherLabel.code) == data.weather_label.strip().upper())
            ).first()
            if wl and wl.id is not None:
                weather_label_id = int(wl.id)

        now = _current_utc_datetime()

        # Section 3.5.7: Viewing a dish adds +1 to its category score at most once per dish per VN day
        if action_type == "VIEW_DISH" and dish is not None and dish.category_id is not None:
            vn_now = now.astimezone(VN_TZ)
            day_start_utc = vn_now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
            already_viewed_today = db.scalar(
                select(UserHistory.id).where(
                    UserHistory.user_id == data.user_id,
                    UserHistory.action_type == "VIEW_DISH",
                    UserHistory.dish_id == dish.id,
                    UserHistory.created_at >= day_start_utc,
                )
            )
            if already_viewed_today is None:
                OpinionService.adjust_category_score(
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
        db.add(record)
        db.commit()
        db.refresh(record)
        record.restaurant = restaurant
        return UserHistoryService._to_item(record)

    @staticmethod
    def purge_expired_history(db: Session, retention_days: int = 30) -> int:
        cutoff = _current_utc_datetime() - timedelta(days=retention_days)
        res = db.execute(delete(UserHistory).where(UserHistory.created_at < cutoff))
        db.commit()
        return int(getattr(res, "rowcount", 0) or 0)

    @staticmethod
    def list_user_history(
        db: Session,
        user_id: int,
        action_type: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> dict:
        user = db.get(User, user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        conditions = [UserHistory.user_id == user_id]
        if action_type:
            conditions.append(UserHistory.action_type == _normalize_action(action_type))

        total = int(db.scalar(select(func.count(UserHistory.id)).where(*conditions)) or 0)
        rows = list(
            db.scalars(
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
        return {"total": total, "items": [UserHistoryService._to_item(r) for r in rows]}
