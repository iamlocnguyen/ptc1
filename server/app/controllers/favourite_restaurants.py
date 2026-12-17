from typing import List
from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from server.app.core.auth import (
    AuthPrincipal,
    ensure_owner_or_admin,
    require_authenticated,
)
from server.app.db.session import get_db
from server.app.schemas.favourite_restaurant import (
    FavouriteRestaurantResponse,
    FavouriteRestaurantSyncRequest,
    FavouriteRestaurantSyncResponse,
)
from server.app.services.favourite_restaurant_service import FavouriteRestaurantService

router = APIRouter()


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/users/1/favourite-restaurants?skip=0&limit=100
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - user_id: 1 (int >= 1, bắt buộc)
# Đầu vào (Query Params):
#   - skip   : 0 (int >= 0, mặc định: 0)
#   - limit  : 100 (int 1..500, mặc định: 100)
# Status Code gợi ý:
#   - 200 OK                   : Lấy danh sách quán ăn yêu thích thành công
#   - 404 Not Found            : Người dùng không tồn tại
#   - 422 Unprocessable Content: user_id sai định dạng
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
    principal: AuthPrincipal = Depends(require_authenticated),
):
    ensure_owner_or_admin(principal, user_id)
    return FavouriteRestaurantService.get_user_favourite_restaurants(
        db=db, user_id=user_id, skip=skip, limit=limit
    )


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/users/1/favourite-restaurants/sync
# Headers:
#   Content-Type: application/json
# Đầu vào (Path Param):
#   - user_id: 1 (int >= 1, bắt buộc)
# Đầu vào (Body raw JSON):
# {
#   "restaurant_ids": [1, 2, 5]        // array[int] (tối đa 500 ID quán ăn cần đồng bộ)
# }
# Status Code gợi ý:
#   - 200 OK                   : Đồng bộ hợp nhất danh sách quán yêu thích thành công
#   - 404 Not Found            : Người dùng không tồn tại
#   - 422 Unprocessable Content: Sai định dạng body hoặc user_id
@router.post(
    "/users/{user_id}/favourite-restaurants/sync",
    response_model=FavouriteRestaurantSyncResponse,
    summary="Đồng bộ hợp nhất (union) danh sách quán yêu thích từ thiết bị lên server",
)
def sync_favourite_restaurants(
    data: FavouriteRestaurantSyncRequest,
    user_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
):
    ensure_owner_or_admin(principal, user_id)
    favourites, skipped_ids = FavouriteRestaurantService.sync_favourite_restaurants(
        db=db, user_id=user_id, restaurant_ids=data.restaurant_ids
    )
    return FavouriteRestaurantSyncResponse(
        favourites=favourites, skipped_ids=skipped_ids
    )


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/users/1/favourite-restaurants/1
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - user_id      : 1 (int >= 1, bắt buộc)
#   - restaurant_id: 1 (int >= 1, bắt buộc)
# Status Code gợi ý:
#   - 201 Created              : Lưu quán ăn vào yêu thích thành công
#   - 404 Not Found            : Người dùng hoặc quán ăn không tồn tại
#   - 422 Unprocessable Content: ID không hợp lệ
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
    principal: AuthPrincipal = Depends(require_authenticated),
):
    ensure_owner_or_admin(principal, user_id)
    return FavouriteRestaurantService.add_favourite_restaurant(
        db=db, user_id=user_id, restaurant_id=restaurant_id
    )


# [POSTMAN GUIDE]
# DELETE http://localhost:8001/api/v1/users/1/favourite-restaurants/1
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - user_id      : 1 (int >= 1, bắt buộc)
#   - restaurant_id: 1 (int >= 1, bắt buộc)
# Status Code gợi ý:
#   - 200 OK                   : Xoá quán ăn khỏi danh sách yêu thích thành công
#   - 404 Not Found            : Người dùng hoặc quán không tồn tại
#   - 422 Unprocessable Content: ID không hợp lệ
@router.delete(
    "/users/{user_id}/favourite-restaurants/{restaurant_id}",
    summary="Xóa quán ăn khỏi danh sách yêu thích (idempotent)",
)
def remove_favourite_restaurant(
    user_id: int = Path(..., ge=1),
    restaurant_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
):
    ensure_owner_or_admin(principal, user_id)
    return FavouriteRestaurantService.remove_favourite_restaurant(
        db=db, user_id=user_id, restaurant_id=restaurant_id
    )
