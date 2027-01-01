"""Restaurant review creation, visible rating aggregation, and admin moderation service."""
from datetime import datetime, timezone
from typing import Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.app.dtos.review import AdminReviewItem, ReviewCreate, ReviewResponse
from server.app.models.review import Review
from server.app.repositories.restaurant_repository import RestaurantRepository
from server.app.repositories.review_repository import ReviewRepository
from server.app.repositories.user_repository import UserRepository


class ReviewService:
    """Manages user restaurant reviews (1..5 stars) with VISIBLE/HIDDEN moderation."""

    @staticmethod
    def _to_response(review: Review) -> ReviewResponse:
        user_name = "Thực khách"
        if review.user:
            if review.user.full_name and review.user.full_name.strip():
                user_name = review.user.full_name.strip()
            elif review.user.email:
                user_name = review.user.email.split("@")[0]
        return ReviewResponse(
            id=int(review.id or 0),
            user_id=int(review.user_id),
            user_name=user_name,
            restaurant_id=int(review.restaurant_id),
            rating=int(review.rating),
            comment=review.comment,
            created_at=review.created_at,
            updated_at=review.updated_at,
        )

    @staticmethod
    def compute_visible_rating(db: Session, restaurant_id: int) -> Tuple[Optional[float], int]:
        """Compute average rating and count across VISIBLE reviews only (HIDDEN excluded per Table 3.50)."""
        return ReviewRepository(db).compute_visible_rating(restaurant_id)

    @staticmethod
    def list_restaurant_reviews(
        db: Session, restaurant_id: int, skip: int = 0, limit: int = 20
    ) -> dict:
        """Return VISIBLE reviews and visible average rating for a restaurant."""
        restaurant = RestaurantRepository(db).find_by_id(restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )
        review_repo = ReviewRepository(db)
        avg_rating, visible_count = review_repo.compute_visible_rating(restaurant_id)
        display_rating = avg_rating if avg_rating is not None else (
            float(restaurant.admin_rating) if restaurant.admin_rating is not None else None
        )
        rows = review_repo.list_visible_by_restaurant(restaurant_id, skip=skip, limit=limit)
        return {
            "restaurant_id": restaurant_id,
            "average_rating": display_rating,
            "reviews_count": visible_count,
            "user_reviews_count": visible_count,
            "reviews": [ReviewService._to_response(r) for r in rows],
        }

    @staticmethod
    def upsert_review(
        db: Session, restaurant_id: int, data: ReviewCreate
    ) -> Tuple[ReviewResponse, Optional[float], int]:
        """Create or update the user's single review for a restaurant."""
        user = UserRepository(db).find_by_id(data.user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {data.user_id}.",
            )
        if not RestaurantRepository(db).find_by_id(restaurant_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )
        review_repo = ReviewRepository(db)
        existing = review_repo.find_by_restaurant_and_user(restaurant_id, data.user_id)
        now = datetime.now(timezone.utc)
        if existing:
            existing.rating = data.rating
            existing.comment = data.comment
            existing.updated_at = now
            review = existing
        else:
            review = Review(
                user_id=data.user_id,
                restaurant_id=restaurant_id,
                rating=data.rating,
                comment=data.comment,
                status="VISIBLE",
                created_at=now,
                updated_at=now,
            )
            review_repo.add(review)
        review_repo.commit()
        review_repo.refresh(review)
        review.user = user
        avg_rating, visible_count = review_repo.compute_visible_rating(restaurant_id)
        return ReviewService._to_response(review), avg_rating, visible_count

    @staticmethod
    def moderate_review(db: Session, review_id: int, new_status: str) -> Tuple[Review, Optional[float], int]:
        """Hide or restore a review (`VISIBLE` or `HIDDEN`) as Admin (FR-A08)."""
        normalized = str(new_status).strip().upper()
        if normalized not in ("VISIBLE", "HIDDEN"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Trạng thái đánh giá chỉ chấp nhận VISIBLE hoặc HIDDEN.",
            )
        review_repo = ReviewRepository(db)
        review = review_repo.find_by_id(review_id)
        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy đánh giá với ID {review_id}.",
            )
        review.status = normalized
        review.updated_at = datetime.now(timezone.utc)
        review_repo.commit()
        review_repo.refresh(review)
        avg_rating, visible_count = review_repo.compute_visible_rating(int(review.restaurant_id))
        return review, avg_rating, visible_count

    @staticmethod
    def delete_user_review(
        db: Session, restaurant_id: int, user_id: int
    ) -> Tuple[Optional[float], int]:
        """Delete a user's own review at a restaurant."""
        if not RestaurantRepository(db).find_by_id(restaurant_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )
        review_repo = ReviewRepository(db)
        existing = review_repo.find_by_restaurant_and_user(restaurant_id, user_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy đánh giá của bạn tại quán ăn này.",
            )
        review_repo.delete(existing)
        review_repo.commit()
        return review_repo.compute_visible_rating(restaurant_id)

    @staticmethod
    def admin_delete_review(db: Session, review_id: int) -> Tuple[int, Optional[float], int]:
        """Delete a review as Admin."""
        review_repo = ReviewRepository(db)
        review = review_repo.find_by_id(review_id)
        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy đánh giá với ID {review_id}.",
            )
        restaurant_id = int(review.restaurant_id)
        review_repo.delete(review)
        review_repo.commit()
        avg_rating, visible_count = review_repo.compute_visible_rating(restaurant_id)
        return restaurant_id, avg_rating, visible_count

    @staticmethod
    def list_all_reviews_for_admin(
        db: Session,
        skip: int = 0,
        limit: int = 50,
        search: Optional[str] = None,
        rating: Optional[int] = None,
        review_status: Optional[str] = None,
    ) -> dict:
        """List all reviews (both VISIBLE and HIDDEN) for Web Admin moderation."""
        total, rows = ReviewRepository(db).list_for_admin(
            skip=skip,
            limit=limit,
            search=search,
            rating=rating,
            review_status=review_status,
        )
        items = [
            AdminReviewItem(
                **ReviewService._to_response(r).model_dump(),
                restaurant_name=r.restaurant.name if r.restaurant else "",
                user_email=r.user.email if r.user else None,
            )
            for r in rows
        ]
        return {"total": total, "reviews": items}
