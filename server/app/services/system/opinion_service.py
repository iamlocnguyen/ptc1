"""User category preference & interest-score service backed by `user_category_preferences`."""
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.app.core.recommendation_config import (
    CATEGORY_SCORE_DEFAULT,
    CATEGORY_SCORE_MAX,
    CATEGORY_SCORE_MIN,
    CATEGORY_SCORE_SURVEY_FAV_DELTA,
)
from server.app.models.category import Category
from server.app.models.user import User
from server.app.models.user_category_preference import UserCategoryPreference
from server.app.schemas.opinion import OpinionCreate

ONBOARDING_OPINION_SCORE = CATEGORY_SCORE_DEFAULT + CATEGORY_SCORE_SURVEY_FAV_DELTA  # 80


def _clamp(val: int) -> int:
    return max(CATEGORY_SCORE_MIN, min(CATEGORY_SCORE_MAX, int(val)))


class OpinionService:
    """Manages `user_category_preferences` scores (0..100, default 50) with legacy Opinion API parity."""

    @staticmethod
    def _ensure_user_exists(db: Session, user_id: int) -> User:
        user = db.get(User, user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        return user

    @staticmethod
    def _ensure_category_exists(db: Session, category_id: int) -> Category:
        category = db.get(Category, category_id)
        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy danh mục với ID {category_id}.",
            )
        return category

    @staticmethod
    def adjust_category_score(
        db: Session,
        user_id: int,
        category_id: int,
        delta: int,
        commit: bool = True,
    ) -> UserCategoryPreference:
        """Adjust a user's interest score for a category by `delta`, clamped to 0..100 (Section 3.5.7)."""
        now = datetime.now(timezone.utc)
        pref = db.scalars(
            select(UserCategoryPreference).where(
                UserCategoryPreference.user_id == user_id,
                UserCategoryPreference.category_id == category_id,
            )
        ).first()
        if pref is None:
            pref = UserCategoryPreference(
                user_id=user_id,
                category_id=category_id,
                score=_clamp(CATEGORY_SCORE_DEFAULT + delta),
                is_favourite=False,
                created_at=now,
                updated_at=now,
            )
            db.add(pref)
        else:
            pref.score = _clamp(int(pref.score) + delta)
            pref.updated_at = now
        if commit:
            db.commit()
            db.refresh(pref)
        return pref

    @staticmethod
    def get_user_opinions(
        db: Session,
        user_id: int,
        hide: Optional[bool] = None,
    ) -> List[UserCategoryPreference]:
        """List a user's category preferences (backward-compatible `hide` filter maps to `not is_favourite`)."""
        OpinionService._ensure_user_exists(db, user_id)
        query = select(UserCategoryPreference).where(UserCategoryPreference.user_id == user_id)
        if hide is not None:
            query = query.where(UserCategoryPreference.is_favourite.is_(not hide))
        return list(db.scalars(query).all())

    @staticmethod
    def create_or_update_opinion(
        db: Session,
        user_id: int,
        data: OpinionCreate,
    ) -> UserCategoryPreference:
        """Upsert a user category preference from legacy OpinionCreate payload."""
        OpinionService._ensure_user_exists(db, user_id)
        OpinionService._ensure_category_exists(db, data.category_id)
        now = datetime.now(timezone.utc)
        want_fav = not bool(data.hide)
        existing = db.scalars(
            select(UserCategoryPreference).where(
                UserCategoryPreference.user_id == user_id,
                UserCategoryPreference.category_id == data.category_id,
            )
        ).first()
        if existing:
            if want_fav and not existing.is_favourite:
                existing.is_favourite = True
                existing.score = _clamp(int(existing.score) + CATEGORY_SCORE_SURVEY_FAV_DELTA)
            elif not want_fav and existing.is_favourite:
                existing.is_favourite = False
                existing.score = _clamp(int(existing.score) - CATEGORY_SCORE_SURVEY_FAV_DELTA)
            existing.updated_at = now
            db.commit()
            db.refresh(existing)
            return existing

        pref = UserCategoryPreference(
            user_id=user_id,
            category_id=data.category_id,
            score=_clamp(CATEGORY_SCORE_DEFAULT + (CATEGORY_SCORE_SURVEY_FAV_DELTA if want_fav else 0)),
            is_favourite=want_fav,
            created_at=now,
            updated_at=now,
        )
        db.add(pref)
        db.commit()
        db.refresh(pref)
        return pref

    @staticmethod
    def increment_score(
        db: Session,
        user_id: int,
        category_id: int,
        delta: int = 1,
        hide: bool = False,
    ) -> UserCategoryPreference:
        """Increment category interest score (1..10) clamped to 0..100."""
        if delta <= 0 or delta > 10:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Giá trị delta phải nằm trong khoảng 1..10.",
            )
        OpinionService._ensure_user_exists(db, user_id)
        OpinionService._ensure_category_exists(db, category_id)
        return OpinionService.adjust_category_score(db, user_id, category_id, delta=delta, commit=True)

    @staticmethod
    def delete_user_opinion(db: Session, user_id: int, opinion_id: int) -> None:
        OpinionService._ensure_user_exists(db, user_id)
        pref = db.get(UserCategoryPreference, opinion_id)
        if not pref or int(pref.user_id) != user_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy bản ghi sở thích ID {opinion_id}.",
            )
        db.delete(pref)
        db.commit()
