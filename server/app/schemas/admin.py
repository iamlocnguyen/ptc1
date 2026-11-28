import re
from datetime import datetime
from typing import Optional, List, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class AdminLogin(BaseModel):
    email: str = Field(
        ...,
        min_length=3,
        max_length=255,
        description="Email đăng nhập quản trị viên",
        examples=["admin@example.com"],
    )
    password: str = Field(
        ...,
        min_length=6,
        max_length=72,
        description="Mật khẩu",
        examples=["AdminPass123"],
    )

    @field_validator("email")
    @classmethod
    def clean_admin_email(cls, v: str) -> str:
        v = v.strip().lower()
        email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if not re.match(email_regex, v):
            raise ValueError("Địa chỉ email quản trị viên không đúng định dạng.")
        return v


class AdminResponse(BaseModel):
    id: int = Field(..., description="ID của quản trị viên", examples=[1])
    email: str = Field(..., description="Địa chỉ email", examples=["admin@example.com"])
    full_name: Optional[str] = Field(None, description="Họ và tên")
    is_active: bool = Field(True, description="Trạng thái kích hoạt")
    created_at: datetime = Field(..., description="Thời gian tạo tài khoản")

    model_config = ConfigDict(from_attributes=True)


class SystemStatsResponse(BaseModel):
    total_restaurants: int = Field(..., description="Tổng số quán ăn")
    active_restaurants: int = Field(..., description="Số quán ăn đang hoạt động")
    inactive_restaurants: int = Field(..., description="Số quán ăn tạm dừng")
    total_dishes: int = Field(..., description="Tổng số món ăn")
    total_categories: int = Field(..., description="Tổng số nhóm danh mục")
    total_users: int = Field(..., description="Tổng số tài khoản thực khách")
    pending_reports_count: int = Field(0, description="Số lượng báo cáo quán đóng cửa/sai phạm đang chờ duyệt")
    flagged_restaurants_count: int = Field(0, description="Số lượng quán ăn bị gắn cờ cảnh báo (>= 10 báo cáo)")
    total_ingredients: int = Field(0, description="Tổng số nguyên liệu trong hệ thống")
    total_notifications: int = Field(0, description="Tổng số thông báo hệ thống")


class AdminUserItem(BaseModel):
    id: int
    email: str
    full_name: Optional[str] = None
    phone: Optional[str] = None
    avatar_url: Optional[str] = None
    status: str = "active"
    created_at: datetime
    # Thông tin thể chất và hồ sơ dinh dưỡng của người dùng phục vụ hiển thị trực tiếp cho Admin
    is_onboarded: bool = False
    target_goal: Optional[str] = None
    dietary_preferences: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    gender: Optional[str] = None
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    birth_year: Optional[int] = None
    activity_level: Optional[str] = None
    budget_range: Optional[str] = None
    spicy_tolerance: Optional[str] = None
    favorite_category_ids: List[int] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class RestaurantStatusUpdate(BaseModel):
    is_active: bool = Field(..., description="Trạng thái hoạt động mới")


class UserStatusUpdate(BaseModel):
    status: Literal["active", "banned"] = Field(..., description="Trạng thái tài khoản (active | banned)")


class AdminActionResponse(BaseModel):
    message: str = Field(..., description="Thông báo kết quả thao tác")
    user_id: Optional[int] = Field(None, description="ID người dùng đã thao tác")
    restaurant_id: Optional[int] = Field(None, description="ID quán ăn đã thao tác")
