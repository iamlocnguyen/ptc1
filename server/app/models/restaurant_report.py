from datetime import datetime, timezone
from typing import Optional
from sqlmodel import Field
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Index
from server.app.db.base import Base


class RestaurantReport(Base, table=True):
    """Bảng lưu trữ các lượt báo cáo quán ăn đóng cửa / sai thông tin từ người dùng."""
    __tablename__ = "restaurant_reports"
    __table_args__ = (
        Index("ix_restaurant_reports_restaurant_status", "restaurant_id", "status"),
        Index("ix_restaurant_reports_created_at", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    restaurant_id: int = Field(sa_column=Column(Integer, ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False))
    user_id: Optional[int] = Field(default=None, sa_column=Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    user_name: Optional[str] = Field(default=None, sa_column=Column(String(255), nullable=True))
    device_id: Optional[str] = Field(default=None, sa_column=Column(String(100), nullable=True))
    client_ip: Optional[str] = Field(default=None, sa_column=Column(String(50), nullable=True))
    report_type: str = Field(default="CLOSED", sa_column=Column(String(50), nullable=False, server_default="'CLOSED'"))
    note: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    status: str = Field(default="PENDING", sa_column=Column(String(20), nullable=False, server_default="'PENDING'"))  # PENDING, APPROVED, REJECTED
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False),
    )
    resolved_at: Optional[datetime] = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    resolved_by: Optional[int] = Field(default=None, sa_column=Column(Integer, ForeignKey("admins.id", ondelete="SET NULL"), nullable=True))
