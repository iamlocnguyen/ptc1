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
    @staticmethod
    def _to_response(review: Review) -> ReviewResponse:
        user_name = "Thực khách"
        if review.user:
            if review.user.full_name and review.user.full_name.strip():
                user_name = review.user.full_name.strip()
            elif review.user.email:
                user_name = review.user.email.split("@")[0]
        return ReviewResponse(
            id=review.id,
            user_id=review.user_id,
            user_name=user_name,
            restaurant_id=review.restaurant_id,
            rating=review.rating,
            comment=review.comment,
            created_at=review.created_at,
            updated_at=review.updated_at,
        )

    @staticmethod
    def _recompute_restaurant_rating(db: Session, restaurant: Restaurant) -> Tuple[Optional[float], int]:
        """Tái tính điểm rating và reviews_count từ seed_* và toàn bộ bảng reviews (chống lệch dữ liệu)."""
        agg = db.execute(
            select(func.count(Review.id), func.coalesce(func.sum(Review.rating), 0)).where(
                Review.restaurant_id == restaurant.id
            )
        ).one()
        user_count = int(agg[0] or 0)
        user_sum = float(agg[1] or 0)

        seed_count = int(restaurant.seed_reviews_count or 0)
        seed_rating = restaurant.seed_rating
        total_count = seed_count + user_count

        if total_count > 0:
            seed_sum = float(seed_rating or 0.0) * seed_count
            new_rating = round((seed_sum + user_sum) / total_count, 2)
        else:
            new_rating = seed_rating

        restaurant.rating = new_rating
        restaurant.reviews_count = total_count
        return new_rating, total_count

    @staticmethod
    def list_restaurant_reviews(
        db: Session, restaurant_id: int, skip: int = 0, limit: int = 20
    ) -> dict:
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        user_reviews_count = int(
            db.scalar(select(func.count(Review.id)).where(Review.restaurant_id == restaurant_id)) or 0
        )
        rows = list(
            db.scalars(
                select(Review)
                .options(joinedload(Review.user))
                .where(Review.restaurant_id == restaurant_id)
                .order_by(Review.updated_at.desc(), Review.id.desc())
                .offset(skip)
                .limit(limit)
            )
            .unique()
            .all()
        )
        return {
            "restaurant_id": restaurant_id,
            "average_rating": restaurant.rating,
            "reviews_count": restaurant.reviews_count,
            "user_reviews_count": user_reviews_count,
            "reviews": [ReviewService._to_response(r) for r in rows],
        }

    @staticmethod
    def upsert_review(
        db: Session, restaurant_id: int, data: ReviewCreate
    ) -> Tuple[ReviewResponse, Optional[float], int]:
        """Tạo hoặc cập nhật đánh giá của user cho quán ăn (khóa hàng quán để tránh race condition)."""
        user = db.get(User, data.user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {data.user_id}.",
            )

        restaurant = db.scalar(
            select(Restaurant).where(Restaurant.id == restaurant_id).with_for_update()
        )
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        # Đảm bảo seed_* đã được chốt trước khi cộng review thật đầu tiên
        if restaurant.seed_rating is None and (restaurant.rating is not None or (restaurant.reviews_count or 0) > 0):
            restaurant.seed_rating = restaurant.rating
            restaurant.seed_reviews_count = restaurant.reviews_count or 0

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
                created_at=now,
                updated_at=now,
            )
            db.add(review)

        db.flush()
        new_rating, new_count = ReviewService._recompute_restaurant_rating(db, restaurant)
        db.commit()
        db.refresh(review)
        review.user = user
        return ReviewService._to_response(review), new_rating, new_count

    @staticmethod
    def delete_user_review(
        db: Session, restaurant_id: int, user_id: int
    ) -> Tuple[Optional[float], int]:
        """Xóa đánh giá của chính user tại quán ăn và tái tính điểm quán."""
        restaurant = db.scalar(
            select(Restaurant).where(Restaurant.id == restaurant_id).with_for_update()
        )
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
        db.flush()
        new_rating, new_count = ReviewService._recompute_restaurant_rating(db, restaurant)
        db.commit()
        return new_rating, new_count

    @staticmethod
    def admin_delete_review(db: Session, review_id: int) -> Tuple[int, Optional[float], int]:
        """Admin xóa đánh giá vi phạm và tái tính điểm quán."""
        review = db.get(Review, review_id)
        if not review:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy đánh giá với ID {review_id}.",
            )

        restaurant_id = review.restaurant_id
        restaurant = db.scalar(
            select(Restaurant).where(Restaurant.id == restaurant_id).with_for_update()
        )
        db.delete(review)
        db.flush()
        new_rating, new_count = (None, 0)
        if restaurant:
            new_rating, new_count = ReviewService._recompute_restaurant_rating(db, restaurant)
        db.commit()
        return restaurant_id, new_rating, new_count

    @staticmethod
    def list_all_reviews_for_admin(
        db: Session,
        skip: int = 0,
        limit: int = 50,
        search: Optional[str] = None,
        rating: Optional[int] = None,
    ) -> dict:
        """Lấy danh sách đánh giá mới nhất toàn hệ thống cho Web Admin kiểm duyệt."""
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
            items.append(
                AdminReviewItem(
                    **base.model_dump(),
                    restaurant_name=r.restaurant.name if r.restaurant else "",
                    user_email=r.user.email if r.user else None,
                )
            )
        return {"total": total, "reviews": items}
