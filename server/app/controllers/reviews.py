from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from server.app.db.session import get_db
from server.app.schemas.review import (
    RestaurantReviewsResponse,
    ReviewCreate,
    ReviewMutationResponse,
)
from server.app.services.review_service import ReviewService

router = APIRouter()


@router.get(
    "/restaurants/{restaurant_id}/reviews",
    response_model=RestaurantReviewsResponse,
    summary="Lấy danh sách đánh giá cộng đồng của một quán ăn",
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


@router.post(
    "/restaurants/{restaurant_id}/reviews",
    response_model=ReviewMutationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Gửi hoặc cập nhật đánh giá cho quán ăn",
)
def upsert_restaurant_review(
    data: ReviewCreate,
    restaurant_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
):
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


@router.delete(
    "/restaurants/{restaurant_id}/reviews/user/{user_id}",
    response_model=ReviewMutationResponse,
    summary="Xóa đánh giá của người dùng tại một quán ăn",
)
def delete_user_restaurant_review(
    restaurant_id: int = Path(..., ge=1),
    user_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
):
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


@router.delete(
    "/admin/reviews/{review_id}",
    response_model=ReviewMutationResponse,
    summary="Admin xóa một đánh giá vi phạm",
)
def admin_delete_review(
    review_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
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
