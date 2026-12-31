"""Restaurant review creation, visible rating aggregation, and admin moderation service."""
from datetime import datetime, timezone
from typing import Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from server.app.models.restaurant import Restaurant
from server.app.models.review import Review
from server.app.models.user import User
from server.app.schemas.review import AdminReviewItem, ReviewCreate, ReviewResponse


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
        row = db.execute(
            select(func.count(Review.id), func.avg(Review.rating)).where(
                Review.restaurant_id == restaurant_id,
                Review.status == "VISIBLE",
            )
        ).one()
        cnt = int(row[0] or 0)
        avg = round(float(row[1]), 2) if row[1] is not None and cnt > 0 else None
        return avg, cnt

    @staticmethod
    def list_restaurant_reviews(
        db: Session, restaurant_id: int, skip: int = 0, limit: int = 20
    ) -> dict:
        """Return VISIBLE reviews and visible average rating for a restaurant."""
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        avg_rating, visible_count = ReviewService.compute_visible_rating(db, restaurant_id)
        display_rating = avg_rating if avg_rating is not None else (
            float(restaurant.admin_rating) if restaurant.admin_rating is not None else None
        )
        rows = list(
            db.scalars(
                select(Review)
                .options(joinedload(Review.user))
                .where(Review.restaurant_id == restaurant_id, Review.status == "VISIBLE")
                .order_by(Review.updated_at.desc(), Review.id.desc())
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )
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
        user = db.get(User, data.user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {data.user_id}.",
            )
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        existing = db.scalar(
            select(Review).where(
                Review.restaurant_id == restaurant_id,
                Review.user_id == data.user_id,
            )
        )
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
            db.add(review)

        db.commit()
        db.refresh(review)
        review.user = user
        avg_rating, visible_count = ReviewService.compute_visible_rating(db, restaurant_id)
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
        review = db.get(Review, review_id)
        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy đánh giá với ID {review_id}.",
            )
        review.status = normalized
        review.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(review)
        avg_rating, visible_count = ReviewService.compute_visible_rating(db, int(review.restaurant_id))
        return review, avg_rating, visible_count

    @staticmethod
    def delete_user_review(
        db: Session, restaurant_id: int, user_id: int
    ) -> Tuple[Optional[float], int]:
        """Delete a user's own review at a restaurant."""
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )
        existing = db.scalar(
            select(Review).where(
                Review.restaurant_id == restaurant_id,
                Review.user_id == user_id,
            )
        )
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy đánh giá của bạn tại quán ăn này.",
            )
        db.delete(existing)
        db.commit()
        return ReviewService.compute_visible_rating(db, restaurant_id)

    @staticmethod
    def admin_delete_review(db: Session, review_id: int) -> Tuple[int, Optional[float], int]:
        """Delete a review as Admin."""
        review = db.get(Review, review_id)
        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy đánh giá với ID {review_id}.",
            )
        restaurant_id = int(review.restaurant_id)
        db.delete(review)
        db.commit()
        avg_rating, visible_count = ReviewService.compute_visible_rating(db, restaurant_id)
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
        stmt = (
            select(Review)
            .join(Review.restaurant)
            .join(Review.user)
            .options(joinedload(Review.user), joinedload(Review.restaurant))
        )
        count_stmt = select(func.count(Review.id)).join(Review.restaurant).join(Review.user)

        if rating is not None:
            stmt = stmt.where(Review.rating == rating)
            count_stmt = count_stmt.where(Review.rating == rating)
        if review_status:
            st_up = review_status.strip().upper()
            stmt = stmt.where(Review.status == st_up)
            count_stmt = count_stmt.where(Review.status == st_up)
        if search and search.strip():
            kw = f"%{search.strip()}%"
            cond = or_(
                Review.comment.ilike(kw),
                Restaurant.name.ilike(kw),
                User.full_name.ilike(kw),
                User.email.ilike(kw),
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)

        total = int(db.scalar(count_stmt) or 0)
        rows = list(
            db.scalars(
                stmt.order_by(Review.created_at.desc(), Review.id.desc())
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )
        items = []
        for r in rows:
            base = ReviewService._to_response(r)
            item_dict = base.model_dump()
            item_dict["status"] = r.status
            items.append(
                AdminReviewItem(
                    **base.model_dump(),
                    restaurant_name=r.restaurant.name if r.restaurant else "",
                    user_email=r.user.email if r.user else None,
                )
            )
        return {"total": total, "reviews": items}
