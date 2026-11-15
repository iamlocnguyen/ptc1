from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from server.app.models.notification import Notification
from server.app.schemas.notification import (
    NotificationCreate,
    NotificationUpdate,
    NotificationResponse,
)


class NotificationService:
    """Dịch vụ quản lý thông báo chung toàn hệ thống."""

    @staticmethod
    def get_notifications(
        db: Session,
        skip: int = 0,
        limit: int = 50,
        is_active_only: bool = True,
    ) -> List[NotificationResponse]:
        """Lấy danh sách thông báo chung, mới nhất xếp trước."""
        query = select(Notification)
        if is_active_only:
            query = query.where(Notification.is_active == True)
        query = query.order_by(Notification.created_at.desc()).offset(skip).limit(limit)
        results = db.execute(query).scalars().all()
        return [NotificationResponse.model_validate(n) for n in results]

    @staticmethod
    def get_notification_by_id(
        db: Session, notification_id: int
    ) -> NotificationResponse:
        """Lấy chi tiết một thông báo theo ID."""
        notif = db.get(Notification, notification_id)
        if not notif:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy thông báo có id = {notification_id}",
            )
        return NotificationResponse.model_validate(notif)

    @staticmethod
    def create_notification(
        db: Session, data: NotificationCreate
    ) -> NotificationResponse:
        """Tạo thông báo chung mới."""
        notif = Notification(
            title=data.title,
            message=data.message,
            is_active=data.is_active,
        )
        db.add(notif)
        db.commit()
        db.refresh(notif)
        return NotificationResponse.model_validate(notif)

    @staticmethod
    def update_notification(
        db: Session, notification_id: int, data: NotificationUpdate
    ) -> NotificationResponse:
        """Cập nhật thông báo."""
        notif = db.get(Notification, notification_id)
        if not notif:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy thông báo có id = {notification_id}",
            )

        if data.title is not None:
            notif.title = data.title
        if data.message is not None:
            notif.message = data.message
        if data.is_active is not None:
            notif.is_active = data.is_active

        db.add(notif)
        db.commit()
        db.refresh(notif)
        return NotificationResponse.model_validate(notif)

    @staticmethod
    def delete_notification(db: Session, notification_id: int) -> bool:
        """Xóa thông báo."""
        notif = db.get(Notification, notification_id)
        if not notif:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy thông báo có id = {notification_id}",
            )
        db.delete(notif)
        db.commit()
        return True
