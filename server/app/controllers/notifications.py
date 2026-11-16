from typing import List
from fastapi import APIRouter, Depends, Query, Path, status
from sqlalchemy.orm import Session

from server.app.db.session import get_db
from server.app.schemas.notification import (
    NotificationCreate,
    NotificationUpdate,
    NotificationResponse,
)
from server.app.services.notification_service import NotificationService

router = APIRouter()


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
) -> List[NotificationResponse]:
    return NotificationService.get_notifications(
        db=db, skip=skip, limit=limit, is_active_only=is_active_only
    )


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
) -> NotificationResponse:
    return NotificationService.create_notification(db=db, data=data)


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
) -> NotificationResponse:
    return NotificationService.update_notification(
        db=db, notification_id=notification_id, data=data
    )


@router.delete(
    "/{notification_id}",
    summary="Xóa thông báo",
    description="Xóa vĩnh viễn một thông báo khỏi hệ thống.",
)
def delete_notification(
    notification_id: int = Path(..., ge=1, description="ID của thông báo cần xóa"),
    db: Session = Depends(get_db),
) -> dict:
    NotificationService.delete_notification(db=db, notification_id=notification_id)
    return {"message": "Đã xóa thông báo thành công.", "id": notification_id}
