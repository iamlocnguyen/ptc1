import logging
from datetime import datetime, timezone, timedelta
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy import select, func, desc, or_, and_, delete
from sqlalchemy.orm import Session

from server.app.models.restaurant import Restaurant
from server.app.models.restaurant_report import RestaurantReport
from server.app.models.user import User
from server.app.schemas.restaurant import (
    VALID_REPORT_TYPES,
    RestaurantReportCreate,
    RestaurantReportItemResponse,
    RestaurantReportGroupResponse,
    RestaurantReportAdminListResponse,
)
from server.app.typedefs.admin import (
    ReportHistoryDeleteResultDict,
    ReportResolveResultDict,
    ReportSubmitResultDict,
)

logger = logging.getLogger(__name__)

# Ngưỡng kích hoạt cảnh báo nổi bật (Highlight) cho Admin và Mobile
CLOSURE_REPORT_HIGHLIGHT_THRESHOLD = 10


class RestaurantReportService:
    """Service xử lý toàn bộ nghiệp vụ báo cáo quán ăn đóng cửa / ngừng hoạt động."""

    @staticmethod
    def submit_report(
        db: Session,
        restaurant_id: int,
        payload: RestaurantReportCreate,
        user_id: Optional[int] = None,
        client_ip: Optional[str] = None,
    ) -> ReportSubmitResultDict:
        """Khách hàng hoặc người dùng gửi báo cáo quán đã đóng cửa."""
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy quán ăn được chỉ định.",
            )

        # 1. Chống Spam (Anti-Spam): Kiểm tra xem người dùng/thiết bị này đã báo cáo quán trong vòng 24h chưa
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=24)
        conditions = [
            RestaurantReport.restaurant_id == restaurant_id,
            RestaurantReport.status == "PENDING",
            RestaurantReport.created_at >= cutoff_time,
        ]

        identity_filters = []
        if user_id:
            identity_filters.append(RestaurantReport.user_id == user_id)
        elif payload.device_id:
            identity_filters.append(RestaurantReport.device_id == payload.device_id)
        elif client_ip and client_ip not in ("127.0.0.1", "localhost", "testclient", "::1"):
            identity_filters.append(RestaurantReport.client_ip == client_ip)

        if identity_filters:
            existing_report = db.scalar(
                select(RestaurantReport.id)
                .where(and_(*conditions, or_(*identity_filters)))
                .limit(1)
            )
            if existing_report:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Bạn đã gửi báo cáo cho quán này gần đây. Hệ thống đang tiến hành kiểm duyệt.",
                )

        normalized_type = (payload.report_type or "CLOSED").strip().upper()
        if normalized_type not in VALID_REPORT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Loại báo cáo không hợp lệ. Chỉ chấp nhận: {', '.join(VALID_REPORT_TYPES)}.",
            )

        # 2. Tạo bản ghi báo cáo mới
        resolved_name = payload.user_name
        if user_id:
            u = db.get(User, user_id)
            if u:
                resolved_name = u.full_name or u.email

        new_report = RestaurantReport(
            restaurant_id=restaurant_id,
            user_id=user_id,
            user_name=resolved_name,
            device_id=payload.device_id,
            client_ip=client_ip,
            report_type=normalized_type,
            note=payload.note,
            status="PENDING",
            created_at=datetime.now(timezone.utc),
        )
        db.add(new_report)
        db.flush()

        # 3. Tính toán tổng số lượt báo cáo chờ duyệt của quán
        pending_count = db.scalar(
            select(func.count(RestaurantReport.id)).where(
                RestaurantReport.restaurant_id == restaurant_id,
                RestaurantReport.status == "PENDING",
            )
        ) or 1

        # 4. Cập nhật trường đếm và cờ Highlight khi đạt ngưỡng >= 10 báo cáo
        is_highlighted = pending_count >= CLOSURE_REPORT_HIGHLIGHT_THRESHOLD
        restaurant.closure_reports_count = pending_count
        restaurant.is_closure_highlighted = is_highlighted
        db.commit()

        logger.info(
            f"[RestaurantReport] Quán #{restaurant_id} ({restaurant.name}) có thêm báo cáo ({normalized_type}). "
            f"Tổng pending: {pending_count}, Highlight: {is_highlighted}"
        )

        return {
            "success": True,
            "message": "Báo cáo của bạn đã được ghi nhận để kiểm duyệt. Cảm ơn sự đóng góp của bạn!",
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
        """Quản trị viên xem danh sách các quán có báo cáo đóng cửa (ưu tiên quán >= 10 báo cáo lên đầu)."""
        # 1. Truy vấn các quán ăn có ít nhất 1 báo cáo thoả mãn điều kiện
        query = select(Restaurant).distinct()
        query = query.join(RestaurantReport, Restaurant.id == RestaurantReport.restaurant_id)

        if status_filter:
            if status_filter in ("RESOLVED", "HISTORY"):
                query = query.where(RestaurantReport.status.in_(["APPROVED", "REJECTED"]))
            else:
                query = query.where(RestaurantReport.status == status_filter)

        if highlighted_only:
            query = query.where(Restaurant.is_closure_highlighted.is_(True))

        # Ưu tiên: Quán có cờ Highlight lên đầu, rồi tới số lượt báo cáo giảm dần
        query = query.order_by(
            desc(Restaurant.is_closure_highlighted),
            desc(Restaurant.closure_reports_count),
            desc(Restaurant.id),
        )

        restaurants = list(db.scalars(query.offset(skip).limit(limit)).all())

        # 2. Thu thập danh sách chi tiết báo cáo cho từng quán
        groups: List[RestaurantReportGroupResponse] = []
        for r in restaurants:
            rep_stmt = select(RestaurantReport).where(RestaurantReport.restaurant_id == r.id)
            if status_filter:
                if status_filter in ("RESOLVED", "HISTORY"):
                    rep_stmt = rep_stmt.where(RestaurantReport.status.in_(["APPROVED", "REJECTED"]))
                else:
                    rep_stmt = rep_stmt.where(RestaurantReport.status == status_filter)
            rep_stmt = rep_stmt.order_by(desc(RestaurantReport.created_at)).limit(50)

            reports = list(db.scalars(rep_stmt).all())
            latest_at = reports[0].created_at if reports else r.created_at

            rep_items = []
            for rp in reports:
                u_email = None
                u_name = rp.user_name
                if rp.user_id:
                    u = db.get(User, rp.user_id)
                    if u:
                        u_email = u.email
                        u_name = u_name or u.full_name or u.email

                rep_items.append(
                    RestaurantReportItemResponse(
                        id=rp.id,
                        restaurant_id=rp.restaurant_id,
                        user_id=rp.user_id,
                        user_name=u_name or "Khách vãng lai",
                        user_email=u_email,
                        report_type=rp.report_type,
                        note=rp.note,
                        status=rp.status,
                        created_at=rp.created_at,
                        client_ip=rp.client_ip,
                    )
                )

            display_count = (
                r.closure_reports_count
                if status_filter == "PENDING"
                else len(rep_items)
            )
            groups.append(
                RestaurantReportGroupResponse(
                    restaurant_id=r.id,
                    restaurant_name=r.name,
                    restaurant_address=r.address,
                    is_active=r.is_active,
                    pending_reports_count=display_count,
                    is_highlighted=r.is_closure_highlighted if status_filter == "PENDING" else False,
                    latest_report_at=latest_at,
                    reports=rep_items,
                )
            )

        # 3. Tính toán thống kê tổng quan
        total_reports = db.scalar(
            select(func.count(RestaurantReport.id)).where(RestaurantReport.status == "PENDING")
        ) or 0

        total_flagged = db.scalar(
            select(func.count(Restaurant.id)).where(
                Restaurant.is_closure_highlighted.is_(True),
                Restaurant.is_active.is_(True),
            )
        ) or 0

        return RestaurantReportAdminListResponse(
            total_reports=total_reports,
            total_flagged_restaurants=total_flagged,
            restaurants=groups,
        )

    @staticmethod
    def resolve_reports(
        db: Session,
        restaurant_id: int,
        action: str,
        admin_id: Optional[int] = None,
    ) -> ReportResolveResultDict:
        """Admin xử lý duyệt báo cáo: APPROVE (xác nhận đóng cửa -> ẩn quán) hoặc REJECT (bác bỏ báo cáo rác)."""
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy quán ăn.",
            )

        action_upper = action.upper().strip()
        if action_upper not in ("APPROVE", "RESOLVE_KEEP", "REJECT"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Thao tác không hợp lệ. Chỉ chấp nhận 'APPROVE', 'RESOLVE_KEEP' hoặc 'REJECT'.",
            )

        now = datetime.now(timezone.utc)
        pending_reports = list(
            db.scalars(
                select(RestaurantReport).where(
                    RestaurantReport.restaurant_id == restaurant_id,
                    RestaurantReport.status == "PENDING",
                )
            ).all()
        )

        if action_upper == "APPROVE":
            # Ẩn quán khỏi hệ thống bản đồ
            restaurant.is_active = False
            target_status = "APPROVED"
            msg = f"Đã xác nhận báo cáo và ẩn quán '{restaurant.name}' khỏi ứng dụng."
        elif action_upper == "RESOLVE_KEEP":
            # Đánh dấu đã xử lý nhưng giữ quán tiếp tục hiển thị (ví dụ sau khi đã sửa thông tin)
            target_status = "APPROVED"
            msg = f"Đã đánh dấu xử lý xong các báo cáo của quán '{restaurant.name}'. Quán vẫn tiếp tục hiển thị."
        else:
            # Bác bỏ báo cáo, giữ quán hoạt động bình thường
            target_status = "REJECTED"
            msg = f"Đã bác bỏ toàn bộ báo cáo của quán '{restaurant.name}'. Quán vẫn hiển thị bình thường."

        for rp in pending_reports:
            rp.status = target_status
            rp.resolved_at = now
            rp.resolved_by = admin_id

        # Đặt lại bộ đếm báo cáo và tắt cờ highlight
        restaurant.closure_reports_count = 0
        restaurant.is_closure_highlighted = False
        db.commit()

        logger.info(
            f"[RestaurantReport] Admin #{admin_id} đã xử lý {action_upper} cho quán #{restaurant_id}. "
            f"Số báo cáo xử lý: {len(pending_reports)}"
        )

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
        """Xóa lịch sử báo cáo đã xử lý (status != 'PENDING')."""
        stmt = delete(RestaurantReport).where(RestaurantReport.status != "PENDING")
        if restaurant_id is not None:
            stmt = stmt.where(RestaurantReport.restaurant_id == restaurant_id)

        res = db.execute(stmt)
        deleted_count = res.rowcount
        db.commit()

        logger.info(
            f"[RestaurantReport] Đã xóa {deleted_count} bản ghi lịch sử báo cáo (restaurant_id={restaurant_id})."
        )

        return {
            "success": True,
            "message": f"Đã xóa {deleted_count} bản ghi lịch sử báo cáo thành công.",
            "deleted_count": deleted_count,
            "restaurant_id": restaurant_id,
        }
