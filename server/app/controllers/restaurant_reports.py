from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Path, Request, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from server.app.core.auth import (
    AuthPrincipal,
    ensure_owner_or_admin,
    get_optional_principal,
    require_admin,
)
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
# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/restaurants/1/reports
# Headers:
#   Content-Type: application/json
# Đầu vào (Path Param):
#   - restaurant_id: 1 (int, bắt buộc)
# Đầu vào (Body raw JSON):
# {
#   "report_type": "CLOSED",                   // string: CLOSED, WRONG_INFO, FOOD_SAFETY, PRICE_SCAM, INAPPROPRIATE, OTHER (default: CLOSED)
#   "note": "Quán đã sang nhượng hoặc đóng cửa vĩnh viễn", // string (tuỳ chọn, tối đa 1000 ký tự)
#   "device_id": "device_uuid_12345",          // string (tuỳ chọn)
#   "user_id": 1,                              // int (tuỳ chọn - nếu đã đăng nhập)
#   "user_name": "Nguyễn Văn A"                // string (tuỳ chọn)
# }
# Status Code gợi ý:
#   - 201 Created              : Gửi báo cáo sai phạm quán ăn thành công
#   - 400 Bad Request          : Đã báo cáo quán này trong vòng 24h (chống spam)
#   - 404 Not Found            : Quán ăn không tồn tại
#   - 422 Unprocessable Content: Sai định dạng body hoặc ID quán
@router.post(
    "/restaurants/{restaurant_id}/reports",
    status_code=status.HTTP_201_CREATED,
)
def submit_closure_report(
    restaurant_id: int = Path(...),
    payload: RestaurantReportCreate = None,
    request: Request = None,
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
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
    if user_id is not None:
        if principal is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Vui lòng đăng nhập để gửi báo cáo dưới danh nghĩa tài khoản.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        ensure_owner_or_admin(principal, user_id)
    elif principal is not None and principal.actor_type == "user":
        user_id = principal.actor_id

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
# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/admin/restaurant-reports?status=PENDING&highlighted_only=false&skip=0&limit=50
# Headers:
#   Authorization: Bearer <admin_token> (tuỳ chọn theo cấu hình)
# Đầu vào (Query Params):
#   - status          : "PENDING" (string: PENDING, APPROVED, REJECTED, ALL - default: PENDING)
#   - highlighted_only: false (bool, default: false - chỉ lấy quán có >= 10 báo cáo)
#   - skip            : 0 (int >= 0, default: 0)
#   - limit           : 50 (int 1..200, default: 50)
# Status Code gợi ý:
#   - 200 OK                   : Lấy danh sách báo cáo cho Web Admin thành công
#   - 422 Unprocessable Content: Sai định dạng query params
@router.get(
    "/admin/restaurant-reports",
    response_model=RestaurantReportAdminListResponse,
)
def list_reports_for_admin(
    status: Optional[str] = Query("PENDING"),
    highlighted_only: bool = Query(False),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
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


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/admin/restaurant-reports/stats
# Headers:
#   Authorization: Bearer <admin_token>
# Status Code gợi ý:
#   - 200 OK: Lấy thống kê số lượng báo cáo chờ xử lý và quán bị gắn cờ thành công
@router.get(
    "/admin/restaurant-reports/stats",
)
def get_reports_stats(
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
):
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


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/admin/restaurant-reports/1/resolve
# Headers:
#   Content-Type: application/json
#   Authorization: Bearer <admin_token>
# Đầu vào (Path Param):
#   - restaurant_id: 1 (int, bắt buộc)
# Đầu vào (Body raw JSON):
# {
#   "action": "APPROVE"                 // string: "APPROVE" (ẩn quán), "RESOLVE_KEEP" (giữ quán & đóng báo cáo), "REJECT" (bác bỏ)
# }
# Status Code gợi ý:
#   - 200 OK                   : Xử lý duyệt báo cáo thành công
#   - 404 Not Found            : Quán ăn không tồn tại
#   - 422 Unprocessable Content: Sai action hoặc thiếu body
@router.post(
    "/admin/restaurant-reports/{restaurant_id}/resolve",
)
def resolve_restaurant_reports(
    restaurant_id: int = Path(...),
    payload: RestaurantReportResolveRequest = None,
    db: Session = Depends(get_db),
    admin: AuthPrincipal = Depends(require_admin),
):
    action = payload.action if payload else "APPROVE"
    return RestaurantReportService.resolve_reports(
        db=db,
        restaurant_id=restaurant_id,
        action=action,
        admin_id=admin.actor_id,
    )


# [POSTMAN GUIDE]
# DELETE http://localhost:8001/api/v1/admin/restaurant-reports/1/history
# Headers:
#   Authorization: Bearer <admin_token>
# Đầu vào (Path Param):
#   - restaurant_id: 1 (int, bắt buộc)
# Status Code gợi ý:
#   - 200 OK                   : Xoá toàn bộ lịch sử báo cáo đã xử lý của quán thành công
#   - 422 Unprocessable Content: restaurant_id sai định dạng
@router.delete(
    "/admin/restaurant-reports/{restaurant_id}/history",
)
def delete_restaurant_report_history(
    restaurant_id: int = Path(...),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
):
    return RestaurantReportService.delete_report_history(
        db=db,
        restaurant_id=restaurant_id,
    )


# [POSTMAN GUIDE]
# DELETE http://localhost:8001/api/v1/admin/restaurant-reports/history
# Headers:
#   Authorization: Bearer <admin_token>
# Status Code gợi ý:
#   - 200 OK: Xoá toàn bộ lịch sử tất cả các báo cáo đã xử lý trong hệ thống thành công
@router.delete(
    "/admin/restaurant-reports/history",
)
def delete_all_report_history(
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
):
    return RestaurantReportService.delete_report_history(
        db=db,
        restaurant_id=None,
    )
