"""Repository for `reviews` queries, moderation, and visible rating aggregation."""
from typing import List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from server.app.models.restaurant import Restaurant
from server.app.models.review import Review
from server.app.models.user import User
from server.app.repositories.base_repository import BaseRepository


class ReviewRepository(BaseRepository[Review]):
    """Data-access layer for user restaurant reviews."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Review)

    def compute_visible_rating(self, restaurant_id: int) -> Tuple[Optional[float], int]:
        """Return `(avg_rating, visible_count)` across VISIBLE reviews only."""
        row = self.db.execute(
            select(func.count(Review.id), func.avg(Review.rating)).where(
                Review.restaurant_id == restaurant_id,
                Review.status == "VISIBLE",
            )
        ).one()
        cnt = int(row[0] or 0)
        avg = round(float(row[1]), 2) if row[1] is not None and cnt > 0 else None
        return avg, cnt

    def find_by_restaurant_and_user(self, restaurant_id: int, user_id: int) -> Optional[Review]:
        """Return the single review for `(restaurant_id, user_id)` if it exists."""
        return self.db.scalar(
            select(Review).where(Review.restaurant_id == restaurant_id, Review.user_id == user_id)
        )

    def list_visible_by_restaurant(
        self,
        restaurant_id: int,
        skip: int = 0,
        limit: int = 20,
    ) -> List[Review]:
        """List VISIBLE reviews for a restaurant ordered by latest update."""
        return list(
            self.db.scalars(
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

    def list_for_admin(
        self,
        *,
        skip: int = 0,
        limit: int = 50,
        search: Optional[str] = None,
        rating: Optional[int] = None,
        review_status: Optional[str] = None,
    ) -> Tuple[int, List[Review]]:
        """Return `(total, page_items)` across VISIBLE and HIDDEN reviews for admin moderation."""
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

        total = int(self.db.scalar(count_stmt) or 0)
        rows = list(
            self.db.scalars(
                stmt.order_by(Review.created_at.desc(), Review.id.desc()).offset(skip).limit(limit)
            )
            .unique()
            .all()
        )
        return total, rows
