"""Service for user favourite restaurants backed by `FavouriteRestaurantRepository`."""
from typing import List, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.app.models.favourite_restaurant import FavouriteRestaurant
from server.app.models.user import User
from server.app.repositories.favourite_restaurant_repository import FavouriteRestaurantRepository
from server.app.repositories.restaurant_repository import RestaurantRepository
from server.app.repositories.user_repository import UserRepository


class FavouriteRestaurantService:
    """Manages idempotent user favourite restaurant links and local-to-server sync."""

    @staticmethod
    def _ensure_user(db: Session, user_id: int) -> User:
        user = UserRepository(db).find_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        return user

    @staticmethod
    def get_user_favourite_restaurants(
        db: Session, user_id: int, skip: int = 0, limit: int = 100
    ) -> List[FavouriteRestaurant]:
        """List favourite restaurants for a user."""
        FavouriteRestaurantService._ensure_user(db, user_id)
        return FavouriteRestaurantRepository(db).list_by_user(user_id, skip=skip, limit=limit)

    @staticmethod
    def add_favourite_restaurant(
        db: Session, user_id: int, restaurant_id: int
    ) -> FavouriteRestaurant:
        """Add a restaurant to user favourites (idempotent)."""
        FavouriteRestaurantService._ensure_user(db, user_id)
        if not RestaurantRepository(db).find_by_id(restaurant_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )
        fav_repo = FavouriteRestaurantRepository(db)
        fav_repo.insert_ignore_conflict(user_id, [restaurant_id])
        return fav_repo.find_by_user_and_restaurant(user_id, restaurant_id, with_restaurant=True)  # type: ignore[return-value]

    @staticmethod
    def remove_favourite_restaurant(
        db: Session, user_id: int, restaurant_id: int
    ) -> dict:
        """Remove a restaurant from user favourites (idempotent)."""
        FavouriteRestaurantService._ensure_user(db, user_id)
        fav_repo = FavouriteRestaurantRepository(db)
        fav = fav_repo.find_by_user_and_restaurant(user_id, restaurant_id)
        if fav:
            fav_repo.delete(fav)
            fav_repo.commit()
        return {"message": "Đã gỡ quán ăn khỏi danh sách yêu thích."}

    @staticmethod
    def sync_favourite_restaurants(
        db: Session, user_id: int, restaurant_ids: List[int]
    ) -> Tuple[List[FavouriteRestaurant], List[int]]:
        """Idempotently merge local `restaurant_ids` into server favourites."""
        FavouriteRestaurantService._ensure_user(db, user_id)
        unique_ids = list(dict.fromkeys(rid for rid in restaurant_ids if isinstance(rid, int) and rid > 0))
        skipped_ids: List[int] = []

        if unique_ids:
            existing_rids = RestaurantRepository(db).find_existing_ids(unique_ids)
            valid_ids = [rid for rid in unique_ids if rid in existing_rids]
            skipped_ids = [rid for rid in unique_ids if rid not in existing_rids]
            if valid_ids:
                FavouriteRestaurantRepository(db).insert_ignore_conflict(user_id, valid_ids)

        favourites = FavouriteRestaurantService.get_user_favourite_restaurants(
            db=db, user_id=user_id, skip=0, limit=500
        )
        return favourites, skipped_ids
