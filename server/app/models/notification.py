from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Text, Boolean, DateTime, Column, func, Index
from sqlmodel import Field
from server.app.db.base import Base


class Notification(Base, table=True):
    """Bảng thông báo chung toàn hệ thống (Global Notifications) gửi đến tất cả người dùng."""
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_created_at", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(sa_type=String(200), nullable=False)
    message: str = Field(sa_type=Text, nullable=False)
    is_active: bool = Field(
        default=True,
        sa_column=Column(Boolean, nullable=False, default=True, server_default="true"),
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now(), nullable=False),
    )
