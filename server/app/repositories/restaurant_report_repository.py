"""Repository for `restaurant_reports` submission, stats, and admin moderation."""
from typing import List, Optional, Tuple

from sqlalchemy import delete, desc, func, select
from sqlalchemy.orm import Session

from server.app.models.restaurant_report import RestaurantReport
from server.app.repositories.base_repository import BaseRepository


class RestaurantReportRepository(BaseRepository[RestaurantReport]):
    """Data-access layer for `restaurant_reports`."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, RestaurantReport)

    def has_pending_report(self, user_id: int, restaurant_id: int, report_type: str) -> bool:
        """Return `True` if a PENDING report already exists for `(user_id, restaurant_id, report_type)`."""
        existing = self.db.scalar(
            select(RestaurantReport.id).where(
                RestaurantReport.user_id == user_id,
                RestaurantReport.restaurant_id == restaurant_id,
                RestaurantReport.report_type == report_type,
                RestaurantReport.status == "PENDING",
            )
        )
        return existing is not None

    def count_pending_for_restaurant(self, restaurant_id: int) -> int:
        """Count PENDING reports for a specific restaurant."""
        return int(
            self.db.scalar(
                select(func.count(RestaurantReport.id)).where(
                    RestaurantReport.restaurant_id == restaurant_id,
                    RestaurantReport.status == "PENDING",
                )
            )
            or 0
        )

    def get_admin_stats(self) -> Tuple[int, int]:
        """Return `(pending_reports_count, flagged_closed_restaurants_count)`."""
        pending_count = int(
            self.db.scalar(select(func.count(RestaurantReport.id)).where(RestaurantReport.status == "PENDING")) or 0
        )
        flagged = int(
            self.db.scalar(
                select(func.count(func.distinct(RestaurantReport.restaurant_id))).where(
                    RestaurantReport.status == "PENDING",
                    RestaurantReport.report_type == "CLOSED",
                )
            )
            or 0
        )
        return pending_count, flagged

    def list_by_status_filter(self, status_filter: Optional[str]) -> List[RestaurantReport]:
        """List reports ordered newest-first matching an optional admin status filter."""
        stmt = select(RestaurantReport).order_by(desc(RestaurantReport.created_at))
        if status_filter:
            sf = status_filter.strip().upper()
            if sf == "HISTORY":
                stmt = stmt.where(RestaurantReport.status.in_(["RESOLVED", "REJECTED"]))
            elif sf == "APPROVED":
                stmt = stmt.where(RestaurantReport.status == "RESOLVED")
            else:
                stmt = stmt.where(RestaurantReport.status == sf)
        return list(self.db.scalars(stmt).all())

    def list_open_for_restaurant(self, restaurant_id: int) -> List[RestaurantReport]:
        """Return PENDING or PROCESSING reports for `restaurant_id`."""
        return list(
            self.db.scalars(
                select(RestaurantReport).where(
                    RestaurantReport.restaurant_id == restaurant_id,
                    RestaurantReport.status.in_(["PENDING", "PROCESSING"]),
                )
            ).all()
        )

    def delete_processed_history(self, restaurant_id: Optional[int] = None) -> int:
        """Delete non-PENDING reports (optionally scoped to one restaurant) and commit."""
        stmt = delete(RestaurantReport).where(RestaurantReport.status != "PENDING")
        if restaurant_id is not None:
            stmt = stmt.where(RestaurantReport.restaurant_id == restaurant_id)
        res = self.db.execute(stmt)
        deleted_count = int(res.rowcount or 0)
        self.db.commit()
        return deleted_count
