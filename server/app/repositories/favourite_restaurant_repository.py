"""Repository for `favourite_restaurants` idempotent operations."""
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload

from server.app.models.favourite_restaurant import FavouriteRestaurant
from server.app.repositories.base_repository import BaseRepository


class FavouriteRestaurantRepository(BaseRepository[FavouriteRestaurant]):
    """Data-access layer for user favourite restaurants."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, FavouriteRestaurant)

    def list_by_user(self, user_id: int, skip: int = 0, limit: int = 100) -> List[FavouriteRestaurant]:
        """List favourite restaurants for a user with eager-loaded restaurant metadata."""
        stmt = (
            select(FavouriteRestaurant)
            .options(joinedload(FavouriteRestaurant.restaurant))
            .where(FavouriteRestaurant.user_id == user_id)
            .order_by(FavouriteRestaurant.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(self.db.scalars(stmt).unique().all())

    def find_by_user_and_restaurant(
        self,
        user_id: int,
        restaurant_id: int,
        *,
        with_restaurant: bool = False,
    ) -> Optional[FavouriteRestaurant]:
        """Find a single favourite link for `(user_id, restaurant_id)`."""
        stmt = select(FavouriteRestaurant).where(
            FavouriteRestaurant.user_id == user_id,
            FavouriteRestaurant.restaurant_id == restaurant_id,
        )
        if with_restaurant:
            stmt = stmt.options(joinedload(FavouriteRestaurant.restaurant))
        return self.db.scalar(stmt)

    def insert_ignore_conflict(self, user_id: int, restaurant_ids: List[int]) -> None:
        """Idempotently bulk-insert `(user_id, restaurant_id)` rows and commit."""
        if not restaurant_ids:
            return
        values = [{"user_id": user_id, "restaurant_id": rid} for rid in restaurant_ids]
        stmt = (
            pg_insert(FavouriteRestaurant)
            .values(values)
            .on_conflict_do_nothing(index_elements=["user_id", "restaurant_id"])
        )
        self.db.execute(stmt)
        self.db.commit()
