from typing import Optional
from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from server.app.core.auth import (
    AuthPrincipal,
    ensure_owner_or_admin,
    require_admin,
    require_authenticated,
)
from server.app.db.session import get_db
from server.app.schemas.review import (
    AdminReviewsResponse,
    RestaurantReviewsResponse,
    ReviewCreate,
    ReviewMutationResponse,
)
from server.app.services.restaurant.review_service import ReviewService

router = APIRouter()


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/restaurants/1/reviews?skip=0&limit=20
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - restaurant_id: 1 (int >= 1, bắt buộc)
# Đầu vào (Query Params):
#   - skip         : 0 (int >= 0, mặc định: 0)
#   - limit        : 20 (int 1..100, mặc định: 20)
# Status Code gợi ý:
#   - 200 OK                   : Lấy danh sách đánh giá cộng đồng thành công
#   - 404 Not Found            : Quán ăn không tồn tại
#   - 422 Unprocessable Content: restaurant_id sai định dạng
@router.get(
    "/restaurants/{restaurant_id}/reviews",
    response_model=RestaurantReviewsResponse,
)
def get_restaurant_reviews(
    restaurant_id: int = Path(..., ge=1),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return ReviewService.list_restaurant_reviews(
        db=db, restaurant_id=restaurant_id, skip=skip, limit=limit
    )


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/restaurants/1/reviews
# Headers:
#   Content-Type: application/json
# Đầu vào (Path Param):
#   - restaurant_id: 1 (int >= 1, bắt buộc)
# Đầu vào (Body raw JSON):
# {
#   "user_id": 1,                      // int >= 1 (bắt buộc)
#   "rating": 5,                       // int 1-5 (bắt buộc - số sao đánh giá)
#   "comment": "Đồ ăn rất ngon và sạch sẽ, phục vụ nhanh!" // string tối đa 1000 ký tự (tuỳ chọn)
# }
# Status Code gợi ý:
#   - 201 Created              : Gửi hoặc cập nhật đánh giá thành công
#   - 400 Bad Request          : Người dùng không tồn tại
#   - 404 Not Found            : Quán ăn không tồn tại
#   - 422 Unprocessable Content: rating ngoài khoảng 1-5 hoặc thiếu user_id
@router.post(
    "/restaurants/{restaurant_id}/reviews",
    response_model=ReviewMutationResponse,
    status_code=status.HTTP_201_CREATED,
)
def upsert_restaurant_review(
    data: ReviewCreate,
    restaurant_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
):
    ensure_owner_or_admin(principal, data.user_id)
    review_resp, avg_rating, count = ReviewService.upsert_review(
        db=db, restaurant_id=restaurant_id, data=data
    )
    return ReviewMutationResponse(
        review=review_resp,
        restaurant_id=restaurant_id,
        average_rating=avg_rating,
        reviews_count=count,
        message="Đã lưu đánh giá của bạn thành công.",
    )


# [POSTMAN GUIDE]
# DELETE http://localhost:8001/api/v1/restaurants/1/reviews/user/1
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - restaurant_id: 1 (int >= 1, bắt buộc)
#   - user_id      : 1 (int >= 1, bắt buộc)
# Status Code gợi ý:
#   - 200 OK                   : Xoá đánh giá thành công
#   - 404 Not Found            : Không tìm thấy đánh giá của user tại quán này
#   - 422 Unprocessable Content: ID không hợp lệ
@router.delete(
    "/restaurants/{restaurant_id}/reviews/user/{user_id}",
    response_model=ReviewMutationResponse,
)
def delete_user_restaurant_review(
    restaurant_id: int = Path(..., ge=1),
    user_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
):
    ensure_owner_or_admin(principal, user_id)
    avg_rating, count = ReviewService.delete_user_review(
        db=db, restaurant_id=restaurant_id, user_id=user_id
    )
    return ReviewMutationResponse(
        review=None,
        restaurant_id=restaurant_id,
        average_rating=avg_rating,
        reviews_count=count,
        message="Đã xóa đánh giá thành công.",
    )


@router.get(
    "/admin/reviews",
    response_model=AdminReviewsResponse,
)
def admin_list_reviews(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    search: Optional[str] = Query(default=None),
    rating: Optional[int] = Query(default=None, ge=1, le=5),
    review_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
) -> AdminReviewsResponse:
    result = ReviewService.list_all_reviews_for_admin(
        db=db, skip=skip, limit=limit, search=search, rating=rating, review_status=review_status
    )
    return AdminReviewsResponse(**result)


@router.patch(
    "/admin/reviews/{review_id}/status",
    status_code=status.HTTP_200_OK,
)
def admin_moderate_review_status(
    review_id: int = Path(..., ge=1),
    new_status: str = Query(..., description="VISIBLE hoặc HIDDEN"),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
):
    """Hide or restore a review (`VISIBLE` / `HIDDEN`) as Admin (FR-A08)."""
    review, avg_rating, count = ReviewService.moderate_review(
        db=db, review_id=review_id, new_status=new_status
    )
    return {
        "id": review.id,
        "restaurant_id": review.restaurant_id,
        "status": review.status,
        "average_rating": avg_rating,
        "reviews_count": count,
        "message": f"Đã cập nhật trạng thái đánh giá thành {review.status}.",
    }


# [POSTMAN GUIDE]
# DELETE http://localhost:8001/api/v1/admin/reviews/1
# Headers:
#   Authorization: Bearer <admin_token> (tuỳ chọn theo cấu hình bảo mật)
# Đầu vào (Path Param):
#   - review_id: 1 (int >= 1, bắt buộc)
# Status Code gợi ý:
#   - 200 OK                   : Admin xoá đánh giá vi phạm thành công
#   - 404 Not Found            : Không tìm thấy đánh giá với ID này
#   - 422 Unprocessable Content: review_id sai định dạng
@router.delete(
    "/admin/reviews/{review_id}",
    response_model=ReviewMutationResponse,
)
def admin_delete_review(
    review_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
):
    restaurant_id, avg_rating, count = ReviewService.admin_delete_review(
        db=db, review_id=review_id
    )
    return ReviewMutationResponse(
        review=None,
        restaurant_id=restaurant_id,
        average_rating=avg_rating,
        reviews_count=count,
        message="Đã xóa đánh giá bởi quản trị viên.",
    )
