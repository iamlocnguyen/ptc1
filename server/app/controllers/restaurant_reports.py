from typing import Optional
from fastapi import APIRouter, Depends, Query, Path, Request, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from server.app.db.session import get_db
from server.app.models.restaurant_report import RestaurantReport
from server.app.models.restaurant import Restaurant
from server.app.services.restaurant_report_service import RestaurantReportService
from server.app.schemas.restaurant import (
    RestaurantReportCreate,
    RestaurantReportAdminListResponse,
    RestaurantReportResolveRequest,
)

router = APIRouter()


# ==============================================================================
# NHÓM 1: DÀNH CHO KHÁCH HÀNG & ỨNG DỤNG MOBILE
# ==============================================================================
@router.post(
    "/restaurants/{restaurant_id}/reports",
    status_code=status.HTTP_201_CREATED,
    summary="Khách hàng báo cáo quán ăn đóng cửa hoặc sai phạm",
    tags=["Restaurant Reports (Public)"],
)
def submit_closure_report(
    restaurant_id: int = Path(..., description="ID của quán ăn"),
    payload: RestaurantReportCreate = None,
    request: Request = None,
    db: Session = Depends(get_db),
):
    """
    Người dùng gửi báo cáo quán đóng cửa.
    - Chống spam: Mỗi thiết bị/IP chỉ được báo cáo 1 lần trong 24h.
    - Đạt ngưỡng >= 10 báo cáo: Tự động kích hoạt cờ Highlight cho Admin và Mobile.
    """
    if payload is None:
        payload = RestaurantReportCreate()

    client_ip = None
    if request and request.client:
        client_ip = request.client.host

    user_id = payload.user_id if payload else None

    return RestaurantReportService.submit_report(
        db=db,
        restaurant_id=restaurant_id,
        payload=payload,
        user_id=user_id,
        client_ip=client_ip,
    )


# ==============================================================================
# NHÓM 2: DÀNH CHO QUẢN TRỊ VIÊN (WEB ADMIN)
# ==============================================================================
@router.get(
    "/admin/restaurant-reports",
    response_model=RestaurantReportAdminListResponse,
    summary="Admin xem danh sách báo cáo quán đóng cửa (ưu tiên quán >= 10 báo cáo)",
    tags=["Restaurant Reports (Admin)"],
)
def list_reports_for_admin(
    status: Optional[str] = Query("PENDING", description="Trạng thái báo cáo: PENDING, APPROVED, REJECTED hoặc ALL"),
    highlighted_only: bool = Query(False, description="Chỉ lấy các quán có >= 10 báo cáo (Cần duyệt gấp)"),
    skip: int = Query(0, ge=0, description="Số lượng bản ghi bỏ qua"),
    limit: int = Query(50, ge=1, le=200, description="Số lượng bản ghi tối đa"),
    db: Session = Depends(get_db),
):
    status_filter: Optional[str] = None
    if status:
        normalized = status.strip().upper()
        if normalized not in ("ALL", "", "NONE"):
            status_filter = normalized

    return RestaurantReportService.get_reports_for_admin(
        db=db,
        status_filter=status_filter,
        highlighted_only=highlighted_only,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/admin/restaurant-reports/stats",
    summary="Lấy số lượng báo cáo chờ xử lý phục vụ hiển thị badge trên menu sidebar",
    tags=["Restaurant Reports (Admin)"],
)
def get_reports_stats(db: Session = Depends(get_db)):
    pending_count = db.scalar(
        select(func.count(RestaurantReport.id)).where(RestaurantReport.status == "PENDING")
    ) or 0
    flagged_restaurants = db.scalar(
        select(func.count(Restaurant.id)).where(
            Restaurant.is_closure_highlighted.is_(True),
            Restaurant.is_active.is_(True),
        )
    ) or 0
    return {
        "pending_reports_count": pending_count,
        "flagged_restaurants_count": flagged_restaurants,
    }


@router.post(
    "/admin/restaurant-reports/{restaurant_id}/resolve",
    summary="Admin xử lý duyệt báo cáo (APPROVE ẩn quán, RESOLVE_KEEP xử lý & giữ quán, REJECT bác bỏ)",
    tags=["Restaurant Reports (Admin)"],
)
def resolve_restaurant_reports(
    restaurant_id: int = Path(..., description="ID quán ăn"),
    payload: RestaurantReportResolveRequest = None,
    db: Session = Depends(get_db),
):
    action = payload.action if payload else "APPROVE"
    return RestaurantReportService.resolve_reports(
        db=db,
        restaurant_id=restaurant_id,
        action=action,
        admin_id=None,
    )


@router.delete(
    "/admin/restaurant-reports/{restaurant_id}/history",
    summary="Admin xóa toàn bộ lịch sử báo cáo đã xử lý của một quán ăn",
    tags=["Restaurant Reports (Admin)"],
)
def delete_restaurant_report_history(
    restaurant_id: int = Path(..., description="ID quán ăn"),
    db: Session = Depends(get_db),
):
    return RestaurantReportService.delete_report_history(
        db=db,
        restaurant_id=restaurant_id,
    )


@router.delete(
    "/admin/restaurant-reports/history",
    summary="Admin xóa toàn bộ lịch sử tất cả các báo cáo đã xử lý trong hệ thống",
    tags=["Restaurant Reports (Admin)"],
)
def delete_all_report_history(
    db: Session = Depends(get_db),
):
    return RestaurantReportService.delete_report_history(
        db=db,
        restaurant_id=None,
    )
