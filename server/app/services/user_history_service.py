from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from server.app.models.restaurant import Restaurant
from server.app.models.user import User
from server.app.models.user_history import UserHistory
from server.app.schemas.user_history import UserHistoryCreate, UserHistoryItem


class UserHistoryService:
    @staticmethod
    def _to_item(record: UserHistory) -> UserHistoryItem:
        rest = record.restaurant
        return UserHistoryItem(
            id=record.id,  # type: ignore[arg-type]
            user_id=record.user_id,
            restaurant_id=record.restaurant_id,
            action_type=record.action_type,
            weather_label=record.weather_label,
            created_at=record.created_at,
            restaurant_name=rest.name if rest else "Quán ăn",
            restaurant_address=rest.address if rest else "",
            restaurant_image_url=rest.image_url if rest else None,
            restaurant_rating=rest.rating if rest else None,
            restaurant_reviews_count=int(rest.reviews_count or 0) if rest else 0,
            latitude=rest.latitude if rest else None,
            longitude=rest.longitude if rest else None,
        )

    @staticmethod
    def record_history(db: Session, data: UserHistoryCreate) -> UserHistoryItem:
        """Ghi nhận sự kiện tương tác của người dùng với quán ăn (chống trùng trong 60s)."""
        user = db.get(User, data.user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {data.user_id}.",
            )
        restaurant = db.get(Restaurant, data.restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {data.restaurant_id}.",
            )

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(seconds=60)
        recent = db.scalar(
            select(UserHistory)
            .where(
                UserHistory.user_id == data.user_id,
                UserHistory.restaurant_id == data.restaurant_id,
                UserHistory.action_type == data.action_type,
                UserHistory.created_at >= cutoff,
            )
            .order_by(UserHistory.created_at.desc())
        )
        if recent:
            recent.created_at = now
            if data.weather_label:
                recent.weather_label = data.weather_label
            db.add(recent)
            db.commit()
            db.refresh(recent)
            recent.restaurant = restaurant
            return UserHistoryService._to_item(recent)

        record = UserHistory(
            user_id=data.user_id,
            restaurant_id=data.restaurant_id,
            action_type=data.action_type,
            weather_label=data.weather_label,
            created_at=now,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        record.restaurant = restaurant
        return UserHistoryService._to_item(record)

    @staticmethod
    def list_user_history(
        db: Session,
        user_id: int,
        action_type: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> dict:
        """Lấy lịch sử tương tác mới nhất của người dùng."""
        user = db.get(User, user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )

        conditions = [UserHistory.user_id == user_id]
        if action_type:
            conditions.append(UserHistory.action_type == action_type)

        total = int(
            db.scalar(select(func.count(UserHistory.id)).where(*conditions)) or 0
        )
        rows = list(
            db.scalars(
                select(UserHistory)
                .options(joinedload(UserHistory.restaurant))
                .where(*conditions)
                .order_by(UserHistory.created_at.desc(), UserHistory.id.desc())
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )
        return {
            "total": total,
            "items": [UserHistoryService._to_item(r) for r in rows],
        }
