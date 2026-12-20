import re
from datetime import datetime, time
from typing import Dict, Optional, List, Annotated
from pydantic import BaseModel, ConfigDict, Field, BeforeValidator, PlainSerializer, field_validator, model_validator
from server.app.core.url_validation import (
    public_restaurant_image,
    validate_image_url,
    validate_restaurant_image_url,
)
from server.app.schemas.dish import DishResponse
from server.app.schemas.service_license import LicenseBadge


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
    service_licenses: List[str] = Field(default_factory=list)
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

    @field_validator("service_licenses")
    @classmethod
    def normalize_licenses(cls, v: List[str]) -> List[str]:
        cleaned: List[str] = []
        for lic in v:
            lic = lic.strip()
            if lic and lic not in cleaned:
                cleaned.append(lic)
        return cleaned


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
    service_licenses: Optional[List[str]] = Field(None)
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

    @field_validator("service_licenses")
    @classmethod
    def normalize_licenses(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is not None:
            cleaned: List[str] = []
            for lic in v:
                lic = lic.strip()
                if lic and lic not in cleaned:
                    cleaned.append(lic)
            return cleaned
        return None


class RestaurantResponse(RestaurantBase):
    id: int
    is_active: bool
    closure_reports_count: int = Field(0)
    is_closure_highlighted: bool = Field(False)
    dish_count: int = Field(0)
    service_license_images: Dict[str, str] = Field(
        default_factory=dict,
    )
    license_badges: List[LicenseBadge] = Field(default_factory=list)
    created_at: datetime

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
    "PRICE_SCAM",
    "INAPPROPRIATE",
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
    action: str = Field(
        ...,
    )

