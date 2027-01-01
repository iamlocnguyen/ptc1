"""Pydantic DTOs for `restaurants` and `restaurant_reports` (Tables 3.22 & 3.52)."""
import re
from datetime import datetime, time
from typing import Annotated, List, Literal, Optional
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer, field_validator, model_validator
from server.app.cores.url_validation import (
    public_restaurant_image,
    validate_restaurant_image_url,
)
from server.app.dtos.dish import DishResponse

ALLOWED_LICENSE_TYPES = ("ATTP", "PCCC", "GPKD")


class RestaurantLicenseItem(BaseModel):
    """Structured service license entry stored in `restaurants.licenses` JSONB (Table 3.22)."""

    type: Literal["ATTP", "PCCC", "GPKD"]
    image_url: Optional[str] = Field(None)
    expires_at: Optional[str] = Field(None)

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, v: object) -> str:
        s = str(v or "").strip().upper()
        if s not in ALLOWED_LICENSE_TYPES:
            raise ValueError(f"Loại giấy phép không hợp lệ. Chỉ chấp nhận: {', '.join(ALLOWED_LICENSE_TYPES)}.")
        return s

    model_config = ConfigDict(from_attributes=True)


class LicenseBadge(BaseModel):
    """Derived service license badge (ATTP, PCCC, GPKD) returned to Mobile/Web."""

    code: str = Field(...)
    label: str = Field(...)
    image_url: Optional[str] = Field(None)
    proof_image_url: Optional[str] = Field(None)
    expires_at: Optional[str] = Field(None)

    model_config = ConfigDict(from_attributes=True)


def parse_time_or_none(v: Optional[object]) -> Optional[object]:
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    return v


HHMMTime = Annotated[
    Optional[time],
    BeforeValidator(parse_time_or_none),
    PlainSerializer(
        lambda t: t.strftime("%H:%M") if t else None,
        return_type=Optional[str],
        when_used="json-unless-none",
    ),
]


class RestaurantBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    address: str = Field(..., min_length=1, max_length=500)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    phone: Optional[str] = Field(None, max_length=50)
    description: Optional[str] = Field(None, max_length=1000)
    image_url: Optional[str] = Field(None, max_length=1000)
    open_time: Optional[HHMMTime] = Field(None)
    close_time: Optional[HHMMTime] = Field(None)
    licenses: List[RestaurantLicenseItem] = Field(default_factory=list)
    is_sponsor: bool = Field(False)
    rating: Optional[float] = Field(None, ge=0.0, le=5.0)
    admin_rating: Optional[float] = Field(None, ge=0.0, le=5.0)
    maps_url: Optional[str] = Field(None)
    coords_source: Optional[str] = Field(None, max_length=50)
    reviews_count: int = Field(0, ge=0)
    is_open: Optional[bool] = Field(None)
    open_status: Optional[str] = Field(None, max_length=100)
    open_status_raw: Optional[str] = Field(None)

    @field_validator("name")
    @classmethod
    def validate_restaurant_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Tên quán ăn không được để trống.")
        return v

    @field_validator("address")
    @classmethod
    def validate_restaurant_address(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Địa chỉ quán ăn không được để trống.")
        return v

    @field_validator("phone")
    @classmethod
    def validate_restaurant_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        cleaned_phone = v.replace("-", "").replace(".", "").replace(" ", "")
        phone_regex = r"^(0|\+84)[0-9]{9,10}$"
        if not re.match(phone_regex, cleaned_phone):
            raise ValueError("Số điện thoại quán ăn không hợp lệ (phải từ 10-11 chữ số).")
        return cleaned_phone


class RestaurantCreate(RestaurantBase):
    @field_validator("image_url", mode="before")
    @classmethod
    def check_image_url(cls, v: Optional[str]) -> Optional[str]:
        return validate_restaurant_image_url(v)


class RestaurantUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    address: Optional[str] = Field(None, min_length=1, max_length=500)
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0)
    phone: Optional[str] = Field(None, max_length=50)
    description: Optional[str] = Field(None, max_length=1000)
    image_url: Optional[str] = Field(None, max_length=1000)
    open_time: Optional[HHMMTime] = Field(None)
    close_time: Optional[HHMMTime] = Field(None)
    licenses: Optional[List[RestaurantLicenseItem]] = Field(None)
    is_sponsor: Optional[bool] = Field(None)
    rating: Optional[float] = Field(None, ge=0.0, le=5.0)
    admin_rating: Optional[float] = Field(None, ge=0.0, le=5.0)
    maps_url: Optional[str] = Field(None)
    coords_source: Optional[str] = Field(None, max_length=50)
    reviews_count: Optional[int] = Field(None, ge=0)
    is_open: Optional[bool] = Field(None)
    open_status: Optional[str] = Field(None, max_length=100)
    open_status_raw: Optional[str] = Field(None)
    is_active: Optional[bool] = Field(None)

    @field_validator("image_url", mode="before")
    @classmethod
    def check_image_url(cls, v: Optional[str]) -> Optional[str]:
        return validate_restaurant_image_url(v)

    @field_validator("name")
    @classmethod
    def validate_restaurant_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Tên quán ăn không được để trống.")
            return v
        return None

    @field_validator("address")
    @classmethod
    def validate_restaurant_address(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Địa chỉ quán ăn không được để trống.")
            return v
        return None

    @field_validator("phone")
    @classmethod
    def validate_restaurant_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        cleaned_phone = v.replace("-", "").replace(".", "").replace(" ", "")
        phone_regex = r"^(0|\+84)[0-9]{9,10}$"
        if not re.match(phone_regex, cleaned_phone):
            raise ValueError("Số điện thoại quán ăn không hợp lệ (phải từ 10-11 chữ số).")
        return cleaned_phone


class RestaurantResponse(RestaurantBase):
    id: int
    is_active: bool
    closure_reports_count: int = Field(0)
    is_closure_highlighted: bool = Field(False)
    dish_count: int = Field(0)
    license_badges: List[LicenseBadge] = Field(default_factory=list)
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_validator("image_url", mode="before")
    @classmethod
    def sanitize_output_image_url(cls, v: Optional[str]) -> Optional[str]:
        return public_restaurant_image(v)

    model_config = ConfigDict(from_attributes=True)


class RestaurantDetailResponse(RestaurantResponse):
    dishes: List[DishResponse] = Field(default_factory=list)


class NearbyRestaurantResponse(RestaurantResponse):
    distance_km: float = Field(...)
    distance_meters: float = Field(...)
    applied_radius_km: Optional[float] = Field(None)
    is_fallback: Optional[bool] = Field(False)
    hub_code: Optional[str] = Field(None)
    hub_name: Optional[str] = Field(None)
    walking_duration_s: Optional[float] = Field(None)


class DistanceResponse(BaseModel):
    restaurant_id: int
    restaurant_name: str
    distance_km: float = Field(...)
    distance_meters: float = Field(...)


class RestaurantRouteResponse(BaseModel):
    restaurant_id: int
    restaurant_name: str
    distance_meters: float = Field(...)
    duration_seconds: float = Field(...)
    coordinates: List[List[float]] = Field(...)
    is_fallback: bool = Field(False)


VALID_REPORT_TYPES = (
    "CLOSED",
    "WRONG_INFO",
    "FOOD_SAFETY",
    "OTHER",
)


class RestaurantReportCreate(BaseModel):
    report_type: str = Field("CLOSED")
    note: Optional[str] = Field(None, max_length=1000)
    device_id: Optional[str] = Field(None, max_length=100)
    user_id: Optional[int] = Field(None)
    user_name: Optional[str] = Field(None)

    @field_validator("report_type", mode="before")
    @classmethod
    def validate_report_type(cls, v: object) -> str:
        if v is None:
            return "CLOSED"
        if not isinstance(v, str):
            raise ValueError("Loại báo cáo phải là chuỗi ký tự hợp lệ.")
        normalized = v.strip().upper()
        if not normalized:
            return "CLOSED"
        if normalized not in VALID_REPORT_TYPES:
            raise ValueError(
                f"Loại báo cáo không hợp lệ. Chỉ chấp nhận: {', '.join(VALID_REPORT_TYPES)}."
            )
        return normalized

    @field_validator("note", mode="before")
    @classmethod
    def normalize_note(cls, v: object) -> Optional[str]:
        if v is None:
            return None
        if not isinstance(v, str):
            raise ValueError("Ghi chú phải là chuỗi ký tự.")
        stripped = v.strip()
        return stripped if stripped else None

    @model_validator(mode="after")
    def validate_other_requires_note(self) -> "RestaurantReportCreate":
        if self.report_type == "OTHER" and (not self.note or len(self.note) < 5):
            raise ValueError("Vui lòng nhập mô tả chi tiết tối thiểu 5 ký tự khi chọn 'Sai phạm khác'.")
        return self


class RestaurantReportItemResponse(BaseModel):
    id: int
    restaurant_id: int
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    user_email: Optional[str] = None
    report_type: str
    note: Optional[str] = None
    status: str
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[int] = None
    created_at: datetime
    client_ip: Optional[str] = None


class RestaurantReportGroupResponse(BaseModel):
    restaurant_id: int
    restaurant_name: str
    restaurant_address: str
    is_active: bool
    pending_reports_count: int
    is_highlighted: bool
    latest_report_at: datetime
    reports: List[RestaurantReportItemResponse] = Field(default_factory=list)


class RestaurantReportAdminListResponse(BaseModel):
    total_reports: int
    total_flagged_restaurants: int
    restaurants: List[RestaurantReportGroupResponse]


class RestaurantReportResolveRequest(BaseModel):
    action: str = Field(...)
