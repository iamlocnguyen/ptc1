"""Service for `user_category_preferences` interest scoring (Table 3.49 & Section 3.5.7)."""
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.app.cores.recommendation_config import (
    CATEGORY_SCORE_DEFAULT,
    CATEGORY_SCORE_MAX,
    CATEGORY_SCORE_MIN,
    CATEGORY_SCORE_SURVEY_FAV_DELTA,
)
from server.app.dtos.user_category_preference import UserCategoryPreferenceUpsert
from server.app.models.category import Category
from server.app.models.user import User
from server.app.models.user_category_preference import UserCategoryPreference
from server.app.repositories.category_repository import CategoryRepository
from server.app.repositories.user_category_preference_repository import UserCategoryPreferenceRepository
from server.app.repositories.user_repository import UserRepository


def _clamp(val: int) -> int:
    return max(CATEGORY_SCORE_MIN, min(CATEGORY_SCORE_MAX, int(val)))


class UserCategoryPreferenceService:
    """Manages `user_category_preferences` scores (0..100, default 50) per Section 3.5.7."""

    @staticmethod
    def _ensure_user_exists(db: Session, user_id: int) -> User:
        user = UserRepository(db).find_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        return user

    @staticmethod
    def _ensure_category_exists(db: Session, category_id: int) -> Category:
        category = CategoryRepository(db).find_by_id(category_id)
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
        """Adjust a user's interest score for a category by `delta`, clamped to 0..100."""
        repo = UserCategoryPreferenceRepository(db)
        now = datetime.now(timezone.utc)
        pref = repo.find_by_user_and_category(user_id, category_id)
        if pref is None:
            pref = UserCategoryPreference(
                user_id=user_id,
                category_id=category_id,
                score=_clamp(CATEGORY_SCORE_DEFAULT + delta),
                is_favourite=False,
                created_at=now,
                updated_at=now,
            )
            repo.add(pref)
        else:
            pref.score = _clamp(int(pref.score) + delta)
            pref.updated_at = now
        if commit:
            repo.commit()
            repo.refresh(pref)
        return pref

    @staticmethod
    def list_preferences(
        db: Session,
        user_id: int,
        is_favourite: Optional[bool] = None,
    ) -> List[UserCategoryPreference]:
        """Return category preferences for `user_id`, optionally filtered by `is_favourite`."""
        UserCategoryPreferenceService._ensure_user_exists(db, user_id)
        return UserCategoryPreferenceRepository(db).list_by_user(user_id, is_favourite=is_favourite)

    @staticmethod
    def upsert_preference(
        db: Session,
        user_id: int,
        data: UserCategoryPreferenceUpsert,
    ) -> UserCategoryPreference:
        """Create or update a user's favourite category flag and apply ±30 score adjustment."""
        UserCategoryPreferenceService._ensure_user_exists(db, user_id)
        UserCategoryPreferenceService._ensure_category_exists(db, data.category_id)
        repo = UserCategoryPreferenceRepository(db)
        now = datetime.now(timezone.utc)
        want_fav = bool(data.is_favourite)
        existing = repo.find_by_user_and_category(user_id, data.category_id)
        if existing:
            if want_fav and not existing.is_favourite:
                existing.is_favourite = True
                existing.score = _clamp(int(existing.score) + CATEGORY_SCORE_SURVEY_FAV_DELTA)
            elif not want_fav and existing.is_favourite:
                existing.is_favourite = False
                existing.score = _clamp(int(existing.score) - CATEGORY_SCORE_SURVEY_FAV_DELTA)
            existing.updated_at = now
            repo.commit()
            repo.refresh(existing)
            return existing

        pref = UserCategoryPreference(
            user_id=user_id,
            category_id=data.category_id,
            score=_clamp(CATEGORY_SCORE_DEFAULT + (CATEGORY_SCORE_SURVEY_FAV_DELTA if want_fav else 0)),
            is_favourite=want_fav,
            created_at=now,
            updated_at=now,
        )
        return repo.save(pref, commit=True)

    @staticmethod
    def increment_score(
        db: Session,
        user_id: int,
        category_id: int,
        delta: int = 1,
    ) -> UserCategoryPreference:
        """Increment category interest score (1..10) clamped to 0..100."""
        if delta <= 0 or delta > 10:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Giá trị delta phải nằm trong khoảng 1..10.",
            )
        UserCategoryPreferenceService._ensure_user_exists(db, user_id)
        UserCategoryPreferenceService._ensure_category_exists(db, category_id)
        return UserCategoryPreferenceService.adjust_category_score(
            db, user_id, category_id, delta=delta, commit=True
        )

    @staticmethod
    def delete_preference(db: Session, user_id: int, preference_id: int) -> None:
        """Delete a user's category preference row by ID."""
        UserCategoryPreferenceService._ensure_user_exists(db, user_id)
        repo = UserCategoryPreferenceRepository(db)
        pref = repo.find_by_id(preference_id)
        if not pref or int(pref.user_id) != user_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy bản ghi sở thích danh mục ID {preference_id}.",
            )
        repo.delete(pref)
        repo.commit()
