from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Boolean, DateTime, SmallInteger, String, Text, func, text
from sqlmodel import Column, Field
from server.app.db.base import Base


class ServiceLicenseType(Base, table=True):
    """Bảng danh mục loại giấy phép / nhãn chứng nhận của quán ăn (ATTP, PCCC, GPKD và nhãn do Admin tạo)."""

    __tablename__ = "service_license_types"

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(
        sa_column=Column(String(40), nullable=False),
        description="Mã định danh bất biến (VD: ATTP, PCCC, QUAN_SACH), lưu trong restaurants.service_licenses",
    )
    label: str = Field(
        sa_column=Column(String(24), nullable=False),
        description="Tên hiển thị cho người dùng và Admin (có thể đổi tên mà không ảnh hưởng dữ liệu quán)",
    )
    image_url: Optional[str] = Field(
        default=None,
        sa_column=Column(String(1000), nullable=True),
        description="URL ảnh biểu tượng/nhãn chứng nhận tải từ thiết bị (tuỳ chọn)",
    )
    sort_order: int = Field(
        default=100,
        sa_column=Column(SmallInteger, nullable=False, server_default=text("100")),
        description="Thứ tự ưu tiên hiển thị (số nhỏ hiển thị trước)",
    )
    is_active: bool = Field(
        default=True,
        sa_column=Column(Boolean, nullable=False, server_default=text("true")),
        description="Trạng thái kích hoạt (false = ẩn mềm khỏi picker và Mobile)",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=func.now()),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()),
    )
