"""Restaurant inaccuracy report submission and admin moderation service."""
from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from server.app.dtos.restaurant import (
    RestaurantReportAdminListResponse,
    RestaurantReportCreate,
    RestaurantReportGroupResponse,
    RestaurantReportItemResponse,
)
from server.app.models.restaurant_report import RestaurantReport
from server.app.repositories.restaurant_report_repository import RestaurantReportRepository
from server.app.repositories.restaurant_repository import RestaurantRepository
from server.app.repositories.user_repository import UserRepository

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
    ) -> Dict[str, Any]:
        """Submit a report for a restaurant; enforces 1 PENDING report per (user, restaurant, report_type)."""
        _ = client_ip
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Vui lòng đăng nhập để gửi báo cáo thông tin quán ăn.",
            )
        if not RestaurantRepository(db).find_by_id(restaurant_id):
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

        repo = RestaurantReportRepository(db)
        if repo.has_pending_report(user_id, restaurant_id, normalized_type):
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
        repo.add(new_report)
        try:
            repo.commit()
        except IntegrityError as exc:
            repo.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bạn đã có một báo cáo cùng loại đang chờ xử lý cho quán này.",
            ) from exc

        pending_count = repo.count_pending_for_restaurant(restaurant_id) or 1
        return {
            "success": True,
            "message": "Báo cáo của bạn đã được ghi nhận để kiểm duyệt.",
            "restaurant_id": restaurant_id,
            "report_type": normalized_type,
            "pending_reports_count": pending_count,
            "is_highlighted": pending_count >= CLOSURE_REPORT_HIGHLIGHT_THRESHOLD,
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
        repo = RestaurantReportRepository(db)
        rest_repo = RestaurantRepository(db)
        user_repo = UserRepository(db)

        all_reports = repo.list_by_status_filter(status_filter)
        by_rest: Dict[int, List[RestaurantReport]] = {}
        for rp in all_reports:
            by_rest.setdefault(int(rp.restaurant_id), []).append(rp)

        groups: List[RestaurantReportGroupResponse] = []
        for rid, rep_list in by_rest.items():
            rest = rest_repo.find_by_id(rid)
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
                    u = user_repo.find_by_id(rp.user_id)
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
        total_pending, _ = repo.get_admin_stats()
        return RestaurantReportAdminListResponse(
            total_reports=total_pending,
            total_flagged_restaurants=sum(1 for g in groups if g.is_highlighted),
            restaurants=groups[skip : skip + limit],
        )

    @staticmethod
    def resolve_reports(
        db: Session,
        restaurant_id: int,
        action: str,
        admin_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Update pending reports for a restaurant (APPROVE/RESOLVE_KEEP/PROCESSING/REJECT)."""
        restaurant = RestaurantRepository(db).find_by_id(restaurant_id)
        if not restaurant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")

        action_upper = action.upper().strip()
        if action_upper not in ("APPROVE", "RESOLVE_KEEP", "RESOLVED", "PROCESSING", "REJECT", "REJECTED"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Thao tác không hợp lệ.")

        now = datetime.now(timezone.utc)
        repo = RestaurantReportRepository(db)
        pending_reports = repo.list_open_for_restaurant(restaurant_id)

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

        repo.commit()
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
    ) -> Dict[str, Any]:
        """Delete processed reports (`status != 'PENDING'`)."""
        deleted_count = RestaurantReportRepository(db).delete_processed_history(restaurant_id)
        return {
            "success": True,
            "message": f"Đã xóa {deleted_count} bản ghi lịch sử báo cáo.",
            "deleted_count": deleted_count,
            "restaurant_id": restaurant_id,
        }
