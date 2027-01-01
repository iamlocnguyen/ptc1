"""Repository for `dietary_types` catalog rows."""
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.app.models.dietary_type import DietaryType
from server.app.repositories.base_repository import BaseRepository


class DietaryTypeRepository(BaseRepository[DietaryType]):
    """Data-access layer for master `dietary_types`."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, DietaryType)

    def find_all(self, *, active_only: bool = True) -> List[DietaryType]:
        """Return dietary types ordered by `id`, optionally filtering to active rows."""
        stmt = select(DietaryType).order_by(DietaryType.id)
        if active_only:
            stmt = stmt.where(DietaryType.is_active.is_(True))
        return list(self.db.scalars(stmt).all())
