"""Repository for `categories` and dish counts per category."""
from typing import Any, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.app.models.category import Category
from server.app.models.dish import Dish
from server.app.repositories.base_repository import BaseRepository


class CategoryRepository(BaseRepository[Category]):
    """Data-access layer for master food `categories`."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Category)

    def find_by_name_ci(
        self,
        name: str,
        *,
        exclude_id: Optional[int] = None,
    ) -> Optional[Category]:
        """Look up a category by case-insensitive exact name, optionally excluding one ID."""
        stmt = select(Category).where(func.lower(Category.name) == name.lower())
        if exclude_id is not None:
            stmt = stmt.where(Category.id != exclude_id)
        return self.db.execute(stmt).scalar_one_or_none()

    def list_with_dish_counts(
        self,
        *,
        restaurant_id: Optional[int] = None,
        is_active_only: bool = False,
    ) -> List[Tuple[Category, int]]:
        """Return `(Category, dish_count)` tuples ordered by `display_order, id`."""
        if restaurant_id is not None:
            stmt = select(Category, func.count(Dish.id).label("dish_count")).join(
                Dish, (Dish.category_id == Category.id) & (Dish.restaurant_id == restaurant_id)
            )
        else:
            stmt = select(Category, func.count(Dish.id).label("dish_count")).outerjoin(
                Dish, Dish.category_id == Category.id
            )
        if is_active_only:
            stmt = stmt.where(Category.is_active == True)  # noqa: E712
        stmt = stmt.group_by(Category.id).order_by(Category.display_order.asc(), Category.id.asc())
        rows: List[Any] = list(self.db.execute(stmt).all())
        return [(cat, int(cnt or 0)) for cat, cnt in rows]

    def count_dishes(self, category_id: int) -> int:
        """Count dishes referencing `category_id`."""
        return int(
            self.db.execute(select(func.count(Dish.id)).where(Dish.category_id == category_id)).scalar() or 0
        )
