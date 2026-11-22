from typing import List
from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from server.app.db.session import get_db
from server.app.schemas.favourite_restaurant import (
    FavouriteRestaurantResponse,
    FavouriteRestaurantSyncRequest,
    FavouriteRestaurantSyncResponse,
)
from server.app.services.favourite_restaurant_service import FavouriteRestaurantService

router = APIRouter()


@router.get(
    "/users/{user_id}/favourite-restaurants",
    response_model=List[FavouriteRestaurantResponse],
    summary="Lấy danh sách quán ăn yêu thích của người dùng",
)
def get_user_favourite_restaurants(
    user_id: int = Path(..., ge=1),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return FavouriteRestaurantService.get_user_favourite_restaurants(
        db=db, user_id=user_id, skip=skip, limit=limit
    )


@router.post(
    "/users/{user_id}/favourite-restaurants/sync",
    response_model=FavouriteRestaurantSyncResponse,
    summary="Đồng bộ hợp nhất (union) danh sách quán yêu thích từ thiết bị lên server",
)
def sync_favourite_restaurants(
    data: FavouriteRestaurantSyncRequest,
    user_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
):
    favourites, skipped_ids = FavouriteRestaurantService.sync_favourite_restaurants(
        db=db, user_id=user_id, restaurant_ids=data.restaurant_ids
    )
    return FavouriteRestaurantSyncResponse(
        favourites=favourites, skipped_ids=skipped_ids
    )


@router.post(
    "/users/{user_id}/favourite-restaurants/{restaurant_id}",
    response_model=FavouriteRestaurantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Lưu quán ăn vào danh sách yêu thích (idempotent)",
)
def add_favourite_restaurant(
    user_id: int = Path(..., ge=1),
    restaurant_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
):
    return FavouriteRestaurantService.add_favourite_restaurant(
        db=db, user_id=user_id, restaurant_id=restaurant_id
    )


@router.delete(
    "/users/{user_id}/favourite-restaurants/{restaurant_id}",
    summary="Xóa quán ăn khỏi danh sách yêu thích (idempotent)",
)
def remove_favourite_restaurant(
    user_id: int = Path(..., ge=1),
    restaurant_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
):
    return FavouriteRestaurantService.remove_favourite_restaurant(
        db=db, user_id=user_id, restaurant_id=restaurant_id
    )
