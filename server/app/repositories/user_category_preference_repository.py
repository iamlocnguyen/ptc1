"""Repository for `user_category_preferences` interest scoring rows."""
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.app.models.user_category_preference import UserCategoryPreference
from server.app.repositories.base_repository import BaseRepository


class UserCategoryPreferenceRepository(BaseRepository[UserCategoryPreference]):
    """Data-access layer for `user_category_preferences`."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, UserCategoryPreference)

    def find_by_user_and_category(
        self,
        user_id: int,
        category_id: int,
    ) -> Optional[UserCategoryPreference]:
        """Return the preference row for `(user_id, category_id)` if present."""
        return self.db.scalars(
            select(UserCategoryPreference).where(
                UserCategoryPreference.user_id == user_id,
                UserCategoryPreference.category_id == category_id,
            )
        ).first()

    def list_by_user(
        self,
        user_id: int,
        is_favourite: Optional[bool] = None,
    ) -> List[UserCategoryPreference]:
        """Return category preferences for a user, optionally filtered by `is_favourite`."""
        stmt = select(UserCategoryPreference).where(UserCategoryPreference.user_id == user_id)
        if is_favourite is not None:
            stmt = stmt.where(UserCategoryPreference.is_favourite.is_(is_favourite))
        return list(self.db.scalars(stmt).all())
