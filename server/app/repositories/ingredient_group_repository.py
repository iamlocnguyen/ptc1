"""Repository for `ingredient_groups` and grouped ingredient counts."""
from typing import Any, List, Optional, Tuple

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from server.app.models.ingredient import Ingredient
from server.app.models.ingredient_group import IngredientGroup
from server.app.repositories.base_repository import BaseRepository


class IngredientGroupRepository(BaseRepository[IngredientGroup]):
    """Data-access layer for master `ingredient_groups`."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, IngredientGroup)

    def find_by_name_ci(
        self,
        name: str,
        *,
        exclude_id: Optional[int] = None,
    ) -> Optional[IngredientGroup]:
        """Look up an ingredient group by case-insensitive exact name."""
        stmt = select(IngredientGroup).where(func.lower(IngredientGroup.name) == name.lower())
        if exclude_id is not None:
            stmt = stmt.where(IngredientGroup.id != exclude_id)
        return self.db.scalar(stmt)

    def list_with_counts(self, *, is_active_only: bool = False) -> List[Tuple[IngredientGroup, int]]:
        """Return `(IngredientGroup, ingredient_count)` pairs ordered by `display_order, name`."""
        stmt = (
            select(IngredientGroup, func.count(Ingredient.id).label("ingredient_count"))
            .outerjoin(Ingredient, Ingredient.group_id == IngredientGroup.id)
            .group_by(IngredientGroup.id)
            .order_by(IngredientGroup.display_order.asc(), IngredientGroup.name.asc())
        )
        if is_active_only:
            stmt = stmt.where(IngredientGroup.is_active == True)  # noqa: E712
        rows: List[Any] = list(self.db.execute(stmt).all())
        return [(grp, int(cnt or 0)) for grp, cnt in rows]

    def count_ingredients(self, group_id: int) -> int:
        """Count ingredients linked to `group_id`."""
        return int(
            self.db.scalar(select(func.count(Ingredient.id)).where(Ingredient.group_id == group_id)) or 0
        )

    def detach_ingredients(self, group_id: int) -> None:
        """Set `ingredients.group_id = NULL` for all members of `group_id` without committing."""
        self.db.execute(update(Ingredient).where(Ingredient.group_id == group_id).values(group_id=None))
