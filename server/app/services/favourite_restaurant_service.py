from typing import List, Tuple
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload

from server.app.models.favourite_restaurant import FavouriteRestaurant
from server.app.models.restaurant import Restaurant
from server.app.models.user import User


class FavouriteRestaurantService:
    @staticmethod
    def _ensure_user(db: Session, user_id: int) -> User:
        user = db.get(User, user_id)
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
        FavouriteRestaurantService._ensure_user(db, user_id)
        stmt = (
            select(FavouriteRestaurant)
            .options(joinedload(FavouriteRestaurant.restaurant))
            .where(FavouriteRestaurant.user_id == user_id)
            .order_by(FavouriteRestaurant.created_at.desc(), FavouriteRestaurant.id.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(db.scalars(stmt).unique().all())

    @staticmethod
    def add_favourite_restaurant(
        db: Session, user_id: int, restaurant_id: int
    ) -> FavouriteRestaurant:
        """Thêm quán ăn vào danh sách yêu thích (idempotent)."""
        FavouriteRestaurantService._ensure_user(db, user_id)
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        stmt = (
            pg_insert(FavouriteRestaurant)
            .values(user_id=user_id, restaurant_id=restaurant_id)
            .on_conflict_do_nothing(constraint="uq_user_favourite_restaurant")
        )
        db.execute(stmt)
        db.commit()

        fav = db.scalar(
            select(FavouriteRestaurant)
            .options(joinedload(FavouriteRestaurant.restaurant))
            .where(
                FavouriteRestaurant.user_id == user_id,
                FavouriteRestaurant.restaurant_id == restaurant_id,
            )
        )
        return fav

    @staticmethod
    def remove_favourite_restaurant(
        db: Session, user_id: int, restaurant_id: int
    ) -> dict:
        """Gỡ quán ăn khỏi danh sách yêu thích (idempotent)."""
        FavouriteRestaurantService._ensure_user(db, user_id)
        fav = db.scalar(
            select(FavouriteRestaurant).where(
                FavouriteRestaurant.user_id == user_id,
                FavouriteRestaurant.restaurant_id == restaurant_id,
            )
        )
        if fav:
            db.delete(fav)
            db.commit()
        return {"message": "Đã gỡ quán ăn khỏi danh sách yêu thích."}

    @staticmethod
    def sync_favourite_restaurants(
        db: Session, user_id: int, restaurant_ids: List[int]
    ) -> Tuple[List[FavouriteRestaurant], List[int]]:
        """Hợp nhất (union) danh sách restaurant_id từ local lên server một cách idempotent."""
        FavouriteRestaurantService._ensure_user(db, user_id)
        unique_ids = list(dict.fromkeys(rid for rid in restaurant_ids if isinstance(rid, int) and rid > 0))
        skipped_ids: List[int] = []

        if unique_ids:
            existing_rids = set(
                db.scalars(select(Restaurant.id).where(Restaurant.id.in_(unique_ids))).all()
            )
            valid_ids = [rid for rid in unique_ids if rid in existing_rids]
            skipped_ids = [rid for rid in unique_ids if rid not in existing_rids]

            if valid_ids:
                values = [{"user_id": user_id, "restaurant_id": rid} for rid in valid_ids]
                stmt = (
                    pg_insert(FavouriteRestaurant)
                    .values(values)
                    .on_conflict_do_nothing(constraint="uq_user_favourite_restaurant")
                )
                db.execute(stmt)
                db.commit()

        favourites = FavouriteRestaurantService.get_user_favourite_restaurants(
            db=db, user_id=user_id, skip=0, limit=500
        )
        return favourites, skipped_ids
