"""Restaurant inaccuracy report submission and admin moderation service."""
from datetime import datetime, timezone
import logging
from typing import Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import delete, desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from server.app.models.restaurant import Restaurant
from server.app.models.restaurant_report import RestaurantReport
from server.app.models.user import User
from server.app.schemas.restaurant import (
    RestaurantReportAdminListResponse,
    RestaurantReportCreate,
    RestaurantReportGroupResponse,
    RestaurantReportItemResponse,
)
from server.app.typedefs.admin import (
    ReportHistoryDeleteResultDict,
    ReportResolveResultDict,
    ReportSubmitResultDict,
)

logger = logging.getLogger(__name__)

VALID_REPORT_TYPES = ("CLOSED", "WRONG_INFO", "FOOD_SAFETY", "OTHER")
_REPORT_TYPE_ALIAS = {
    "closed": "CLOSED",
    "wrong_info": "WRONG_INFO",
    "wrong_price": "WRONG_INFO",
    "wrong_hours": "WRONG_INFO",
    "food_safety": "FOOD_SAFETY",
    "other": "OTHER",
}
CLOSURE_REPORT_HIGHLIGHT_THRESHOLD = 10


class RestaurantReportService:
    """Manages user-submitted restaurant reports with single-pending-per-type deduplication."""

    @staticmethod
    def submit_report(
        db: Session,
        restaurant_id: int,
        payload: RestaurantReportCreate,
        user_id: Optional[int] = None,
        client_ip: Optional[str] = None,
    ) -> ReportSubmitResultDict:
        """Submit a report for a restaurant; enforces 1 PENDING report per (user, restaurant, report_type)."""
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Vui lòng đăng nhập để gửi báo cáo thông tin quán ăn.",
            )
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy quán ăn được chỉ định.",
            )

        raw_type = (payload.report_type or "CLOSED").strip().lower()
        normalized_type = _REPORT_TYPE_ALIAS.get(raw_type)
        if normalized_type not in VALID_REPORT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Loại báo cáo không hợp lệ. Chỉ chấp nhận: {', '.join(VALID_REPORT_TYPES)}.",
            )

        existing = db.scalar(
            select(RestaurantReport.id).where(
                RestaurantReport.user_id == user_id,
                RestaurantReport.restaurant_id == restaurant_id,
                RestaurantReport.report_type == normalized_type,
                RestaurantReport.status == "PENDING",
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bạn đã có một báo cáo cùng loại đang chờ xử lý cho quán này.",
            )

        new_report = RestaurantReport(
            restaurant_id=restaurant_id,
            user_id=user_id,
            report_type=normalized_type,
            note=payload.note,
            status="PENDING",
            created_at=datetime.now(timezone.utc),
        )
        db.add(new_report)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bạn đã có một báo cáo cùng loại đang chờ xử lý cho quán này.",
            ) from exc

        pending_count = int(
            db.scalar(
                select(func.count(RestaurantReport.id)).where(
                    RestaurantReport.restaurant_id == restaurant_id,
                    RestaurantReport.status == "PENDING",
                )
            )
            or 1
        )
        is_highlighted = pending_count >= CLOSURE_REPORT_HIGHLIGHT_THRESHOLD

        return {
            "success": True,
            "message": "Báo cáo của bạn đã được ghi nhận để kiểm duyệt.",
            "restaurant_id": restaurant_id,
            "report_type": normalized_type,
            "pending_reports_count": pending_count,
            "is_highlighted": is_highlighted,
        }

    @staticmethod
    def get_reports_for_admin(
        db: Session,
        status_filter: Optional[str] = "PENDING",
        highlighted_only: bool = False,
        skip: int = 0,
        limit: int = 50,
    ) -> RestaurantReportAdminListResponse:
        """List grouped restaurant reports for Web Admin moderation."""
        stmt = select(RestaurantReport).order_by(desc(RestaurantReport.created_at))
        if status_filter:
            sf = status_filter.strip().upper()
            if sf in ("HISTORY",):
                stmt = stmt.where(RestaurantReport.status.in_(["RESOLVED", "REJECTED"]))
            elif sf == "APPROVED":
                stmt = stmt.where(RestaurantReport.status == "RESOLVED")
            else:
                stmt = stmt.where(RestaurantReport.status == sf)

        all_reports = list(db.scalars(stmt).all())
        by_rest: Dict[int, List[RestaurantReport]] = {}
        for rp in all_reports:
            by_rest.setdefault(int(rp.restaurant_id), []).append(rp)

        groups: List[RestaurantReportGroupResponse] = []
        for rid, rep_list in by_rest.items():
            rest = db.get(Restaurant, rid)
            if not rest:
                continue
            pending_cnt = sum(1 for x in rep_list if x.status == "PENDING")
            is_hl = pending_cnt >= CLOSURE_REPORT_HIGHLIGHT_THRESHOLD
            if highlighted_only and not is_hl:
                continue
            rep_items: List[RestaurantReportItemResponse] = []
            for rp in rep_list[:50]:
                u_email = None
                u_name = "Người dùng đã xóa"
                if rp.user_id is not None:
                    u = db.get(User, rp.user_id)
                    if u:
                        u_email = u.email
                        u_name = u.full_name or u.email
                rep_items.append(
                    RestaurantReportItemResponse(
                        id=int(rp.id or 0),
                        restaurant_id=int(rp.restaurant_id),
                        user_id=rp.user_id,
                        user_name=u_name,
                        user_email=u_email,
                        report_type=rp.report_type,
                        note=rp.note,
                        status=rp.status,
                        created_at=rp.created_at,
                        client_ip=None,
                    )
                )
            groups.append(
                RestaurantReportGroupResponse(
                    restaurant_id=int(rest.id or rid),
                    restaurant_name=rest.name,
                    restaurant_address=rest.address,
                    is_active=rest.is_active,
                    pending_reports_count=pending_cnt if status_filter == "PENDING" else len(rep_items),
                    is_highlighted=is_hl,
                    latest_report_at=rep_list[0].created_at,
                    reports=rep_items,
                )
            )

        groups.sort(key=lambda g: (-int(g.is_highlighted), -g.pending_reports_count, -g.restaurant_id))
        paged_groups = groups[skip : skip + limit]
        total_pending = int(
            db.scalar(select(func.count(RestaurantReport.id)).where(RestaurantReport.status == "PENDING")) or 0
        )
        total_flagged = sum(1 for g in groups if g.is_highlighted)
        return RestaurantReportAdminListResponse(
            total_reports=total_pending,
            total_flagged_restaurants=total_flagged,
            restaurants=paged_groups,
        )

    @staticmethod
    def resolve_reports(
        db: Session,
        restaurant_id: int,
        action: str,
        admin_id: Optional[int] = None,
    ) -> ReportResolveResultDict:
        """Update pending reports for a restaurant (APPROVE/RESOLVE_KEEP/PROCESSING/REJECT)."""
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")

        action_upper = action.upper().strip()
        if action_upper not in ("APPROVE", "RESOLVE_KEEP", "RESOLVED", "PROCESSING", "REJECT", "REJECTED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Thao tác không hợp lệ.",
            )

        now = datetime.now(timezone.utc)
        pending_reports = list(
            db.scalars(
                select(RestaurantReport).where(
                    RestaurantReport.restaurant_id == restaurant_id,
                    RestaurantReport.status.in_(["PENDING", "PROCESSING"]),
                )
            ).all()
        )

        if action_upper == "APPROVE":
            restaurant.is_active = False
            restaurant.updated_at = now
            target_status = "RESOLVED"
            msg = f"Đã xác nhận báo cáo và tạm ẩn quán '{restaurant.name}'."
        elif action_upper in ("RESOLVE_KEEP", "RESOLVED"):
            target_status = "RESOLVED"
            msg = f"Đã đánh dấu xử lý xong báo cáo của quán '{restaurant.name}'."
        elif action_upper == "PROCESSING":
            target_status = "PROCESSING"
            msg = f"Đã chuyển báo cáo của quán '{restaurant.name}' sang trạng thái đang xử lý."
        else:
            target_status = "REJECTED"
            msg = f"Đã từ chối báo cáo của quán '{restaurant.name}'."

        for rp in pending_reports:
            rp.status = target_status
            rp.resolved_by = admin_id
            if target_status in ("RESOLVED", "REJECTED"):
                rp.resolved_at = now

        db.commit()
        return {
            "success": True,
            "message": msg,
            "restaurant_id": restaurant_id,
            "resolved_count": len(pending_reports),
            "is_active": restaurant.is_active,
        }

    @staticmethod
    def delete_report_history(
        db: Session,
        restaurant_id: Optional[int] = None,
    ) -> ReportHistoryDeleteResultDict:
        """Delete processed reports (`status != 'PENDING'`)."""
        stmt = delete(RestaurantReport).where(RestaurantReport.status != "PENDING")
        if restaurant_id is not None:
            stmt = stmt.where(RestaurantReport.restaurant_id == restaurant_id)
        res = db.execute(stmt)
        deleted_count = int(res.rowcount or 0)
        db.commit()
        return {
            "success": True,
            "message": f"Đã xóa {deleted_count} bản ghi lịch sử báo cáo.",
            "deleted_count": deleted_count,
            "restaurant_id": restaurant_id,
        }
