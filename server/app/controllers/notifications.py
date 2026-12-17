from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Path, status
from sqlalchemy.orm import Session

from server.app.core.auth import AuthPrincipal, get_optional_principal, require_admin
from server.app.db.session import get_db
from server.app.schemas.notification import (
    NotificationCreate,
    NotificationUpdate,
    NotificationResponse,
)
from server.app.services.notification_service import NotificationService

router = APIRouter()


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/notifications?skip=0&limit=50&is_active_only=true
# Headers: (Không bắt buộc)
# Đầu vào (Query Params):
#   - skip          : 0 (int >= 0, default: 0)
#   - limit         : 50 (int 1..100, default: 50)
#   - is_active_only: true (bool, default: true)
# Status Code gợi ý:
#   - 200 OK                   : Lấy danh sách thông báo hệ thống thành công
#   - 422 Unprocessable Content: Sai định dạng query params
@router.get(
    "",
    response_model=List[NotificationResponse],
    summary="Lấy danh sách thông báo chung toàn hệ thống",
    description="Truy vấn danh sách thông báo chung (tin nhắn hệ thống, ưu đãi, tin tức), sắp xếp mới nhất lên đầu.",
)
def get_notifications(
    skip: int = Query(0, ge=0, description="Số lượng bản ghi bỏ qua"),
    limit: int = Query(50, ge=1, le=100, description="Số lượng bản ghi tối đa"),
    is_active_only: bool = Query(True, description="Chỉ lấy thông báo đang kích hoạt"),
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> List[NotificationResponse]:
    # Only authenticated admins may view hidden/inactive notifications.
    if not is_active_only:
        if principal is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Vui lòng đăng nhập quản trị để xem toàn bộ thông báo.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if principal.actor_type != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Chỉ quản trị viên mới có quyền xem thông báo đang ẩn.",
            )
    return NotificationService.get_notifications(
        db=db, skip=skip, limit=limit, is_active_only=is_active_only
    )


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/notifications/1
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - notification_id: 1 (int >= 1, bắt buộc)
# Status Code gợi ý:
#   - 200 OK                   : Lấy chi tiết thông báo thành công
#   - 404 Not Found            : Không tìm thấy thông báo
#   - 422 Unprocessable Content: notification_id sai định dạng
@router.get(
    "/{notification_id}",
    response_model=NotificationResponse,
    summary="Xem chi tiết một thông báo",
    description="Lấy thông tin chi tiết của một thông báo theo ID.",
)
def get_notification(
    notification_id: int = Path(..., ge=1, description="ID của thông báo"),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    return NotificationService.get_notification_by_id(
        db=db, notification_id=notification_id
    )


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/notifications
# Headers:
#   Content-Type: application/json
# Đầu vào (Body raw JSON):
# {
#   "title": "Cập nhật tính năng gợi ý CARS mới",   // string (bắt buộc, 1-200 ký tự)
#   "message": "Hệ thống vừa bổ sung ma trận gợi ý ẩm thực theo thời tiết thực tế tại Gia Lâm.", // string (bắt buộc)
#   "is_active": true                              // bool (tuỳ chọn, default: true)
# }
# Status Code gợi ý:
#   - 201 Created              : Đăng thông báo mới thành công
#   - 422 Unprocessable Content: Tiêu đề hoặc nội dung để trống hoặc sai kiểu
@router.post(
    "",
    response_model=NotificationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo thông báo chung mới",
    description="Đăng một thông báo chung mới gửi tới tất cả người dùng ứng dụng.",
)
def create_notification(
    data: NotificationCreate,
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
) -> NotificationResponse:
    return NotificationService.create_notification(db=db, data=data)


# [POSTMAN GUIDE]
# PUT http://localhost:8001/api/v1/notifications/1
# Headers:
#   Content-Type: application/json
# Đầu vào (Path Param):
#   - notification_id: 1 (int >= 1, bắt buộc)
# Đầu vào (Body raw JSON):
# {
#   "title": "Tiêu đề thông báo đã chỉnh sửa",     // string (tuỳ chọn)
#   "message": "Nội dung cập nhật mới",           // string (tuỳ chọn)
#   "is_active": false                            // bool (tuỳ chọn)
# }
# Status Code gợi ý:
#   - 200 OK                   : Cập nhật thông báo thành công
#   - 404 Not Found            : Không tìm thấy thông báo
#   - 422 Unprocessable Content: Sai định dạng body hoặc ID
@router.put(
    "/{notification_id}",
    response_model=NotificationResponse,
    summary="Cập nhật thông báo",
    description="Cập nhật tiêu đề, nội dung hoặc trạng thái kích hoạt của thông báo.",
)
def update_notification(
    data: NotificationUpdate,
    notification_id: int = Path(..., ge=1, description="ID của thông báo"),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
) -> NotificationResponse:
    return NotificationService.update_notification(
        db=db, notification_id=notification_id, data=data
    )


# [POSTMAN GUIDE]
# DELETE http://localhost:8001/api/v1/notifications/1
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - notification_id: 1 (int >= 1, bắt buộc)
# Status Code gợi ý:
#   - 200 OK                   : Xoá thông báo thành công
#   - 404 Not Found            : Không tìm thấy thông báo
#   - 422 Unprocessable Content: notification_id sai định dạng
@router.delete(
    "/{notification_id}",
    summary="Xóa thông báo",
    description="Xóa vĩnh viễn một thông báo khỏi hệ thống.",
)
def delete_notification(
    notification_id: int = Path(..., ge=1, description="ID của thông báo cần xóa"),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
) -> dict:
    NotificationService.delete_notification(db=db, notification_id=notification_id)
    return {"message": "Đã xóa thông báo thành công.", "id": notification_id}
