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
    name: str = Field(..., min_length=1, max_length=255, description="Tên quán ăn")
    address: str = Field(..., min_length=1, max_length=500, description="Địa chỉ cụ thể của quán ăn")
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Vĩ độ (-90 đến 90)")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Kinh độ (-180 đến 180)")
    phone: Optional[str] = Field(None, max_length=50, description="Số điện thoại quán")
    description: Optional[str] = Field(None, max_length=1000, description="Mô tả quán ăn")
    image_url: Optional[str] = Field(None, max_length=1000, description="Đường dẫn ảnh đại diện quán")
    open_time: Optional[HHMMTime] = Field(None, description="Thời gian mở cửa (HH:MM)")
    close_time: Optional[HHMMTime] = Field(None, description="Thời gian đóng cửa (HH:MM)")
    service_licenses: List[str] = Field(default_factory=list, description="Danh sách giấy phép dịch vụ của quán (ATTP, PCCC, GPKD...)")
    is_sponsor: bool = Field(False, description="Đánh dấu quán ăn là nhà tài trợ")
    rating: Optional[float] = Field(None, ge=0.0, le=5.0, description="Điểm đánh giá chất lượng quán ăn (0.0 đến 5.0)")
    admin_rating: Optional[float] = Field(None, ge=0.0, le=5.0, description="Điểm đánh giá thẩm định của Quản trị viên (0.0 đến 5.0)")
    maps_url: Optional[str] = Field(None, description="Đường dẫn Google Maps của quán ăn")
    coords_source: Optional[str] = Field(None, max_length=50, description="Nguồn dữ liệu tọa độ")
    reviews_count: int = Field(0, ge=0, description="Số lượng lượt đánh giá trên Google Maps")
    is_open: Optional[bool] = Field(None, description="Trạng thái mở cửa hiện thời")
    open_status: Optional[str] = Field(None, max_length=100, description="Mô tả trạng thái mở cửa")
    open_status_raw: Optional[str] = Field(None, description="Chuỗi trạng thái mở cửa gốc")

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
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="Tên quán ăn")
    address: Optional[str] = Field(None, min_length=1, max_length=500, description="Địa chỉ quán ăn")
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0, description="Vĩ độ (-90 đến 90)")
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0, description="Kinh độ (-180 đến 180)")
    phone: Optional[str] = Field(None, max_length=50, description="Số điện thoại quán")
    description: Optional[str] = Field(None, max_length=1000, description="Mô tả quán ăn")
    image_url: Optional[str] = Field(None, max_length=1000, description="Đường dẫn ảnh đại diện quán")
    open_time: Optional[HHMMTime] = Field(None, description="Thời gian mở cửa (HH:MM)")
    close_time: Optional[HHMMTime] = Field(None, description="Thời gian đóng cửa (HH:MM)")
    service_licenses: Optional[List[str]] = Field(None, description="Danh sách giấy phép dịch vụ của quán")
    is_sponsor: Optional[bool] = Field(None, description="Đánh dấu quán ăn là nhà tài trợ")
    rating: Optional[float] = Field(None, ge=0.0, le=5.0, description="Điểm đánh giá chất lượng quán ăn (0.0 đến 5.0)")
    admin_rating: Optional[float] = Field(None, ge=0.0, le=5.0, description="Điểm đánh giá thẩm định của Quản trị viên (0.0 đến 5.0)")
    maps_url: Optional[str] = Field(None, description="Đường dẫn Google Maps của quán ăn")
    coords_source: Optional[str] = Field(None, max_length=50, description="Nguồn dữ liệu tọa độ")
    reviews_count: Optional[int] = Field(None, ge=0, description="Số lượng lượt đánh giá trên Google Maps")
    is_open: Optional[bool] = Field(None, description="Trạng thái mở cửa hiện thời")
    open_status: Optional[str] = Field(None, max_length=100, description="Mô tả trạng thái mở cửa")
    open_status_raw: Optional[str] = Field(None, description="Chuỗi trạng thái mở cửa gốc")
    is_active: Optional[bool] = Field(None, description="Trạng thái hoạt động")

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
    closure_reports_count: int = Field(0, description="Số lượt báo cáo quán đã đóng cửa")
    is_closure_highlighted: bool = Field(False, description="Đánh dấu quán có 10+ lượt báo cáo đóng cửa (Cần kiểm duyệt ngay)")
    dish_count: int = Field(0, description="Số lượng món ăn của quán")
    service_license_images: Dict[str, str] = Field(
        default_factory=dict,
        description="Bản đồ mã chứng chỉ -> URL ảnh minh chứng riêng của quán",
    )
    license_badges: List[LicenseBadge] = Field(default_factory=list, description="Danh sách nhãn chứng nhận đang kích hoạt (kèm tên hiển thị, ảnh biểu tượng và ảnh minh chứng riêng)")
    created_at: datetime

    @field_validator("image_url", mode="before")
    @classmethod
    def sanitize_output_image_url(cls, v: Optional[str]) -> Optional[str]:
        return public_restaurant_image(v)

    model_config = ConfigDict(from_attributes=True)


class RestaurantDetailResponse(RestaurantResponse):
    dishes: List[DishResponse] = Field(default_factory=list, description="Danh sách món ăn của quán")


class NearbyRestaurantResponse(RestaurantResponse):
    distance_km: float = Field(..., description="Khoảng cách từ người dùng đến quán (km)")
    distance_meters: float = Field(..., description="Khoảng cách từ người dùng đến quán (mét)")
    applied_radius_km: Optional[float] = Field(None, description="Bán kính thực tế áp dụng (km)")
    is_fallback: Optional[bool] = Field(False, description="Đã kích hoạt tự động mở rộng bán kính khi ít quán hay chưa")
    hub_code: Optional[str] = Field(None, description="Mã trung tâm (HVNN - Giảng đường Nguyễn Đăng)")
    hub_name: Optional[str] = Field(None, description="Tên trung tâm")
    walking_duration_s: Optional[float] = Field(None, description="Thời gian đi bộ ước tính từ trung tâm (giây)")


class DistanceResponse(BaseModel):
    restaurant_id: int
    restaurant_name: str
    distance_km: float = Field(..., description="Khoảng cách (km)")
    distance_meters: float = Field(..., description="Khoảng cách (mét)")


class RestaurantRouteResponse(BaseModel):
    restaurant_id: int
    restaurant_name: str
    distance_meters: float = Field(..., description="Quãng đường đi bộ thực tế (mét)")
    duration_seconds: float = Field(..., description="Thời gian đi bộ ước tính (giây)")
    coordinates: List[List[float]] = Field(..., description="Mảng toạ độ tuyến đường [[lon, lat], ...]")
    is_fallback: bool = Field(False, description="Đánh dấu nếu đang dùng tuyến ước lượng đường chim bay")


VALID_REPORT_TYPES = (
    "CLOSED",
    "WRONG_INFO",
    "FOOD_SAFETY",
    "PRICE_SCAM",
    "INAPPROPRIATE",
    "OTHER",
)


class RestaurantReportCreate(BaseModel):
    report_type: str = Field("CLOSED", description="Loại báo cáo: CLOSED, WRONG_INFO, FOOD_SAFETY, PRICE_SCAM, INAPPROPRIATE, OTHER")
    note: Optional[str] = Field(None, max_length=1000, description="Ghi chú chi tiết lý do báo cáo")
    device_id: Optional[str] = Field(None, max_length=100, description="Mã thiết bị / UUID client (nếu có)")
    user_id: Optional[int] = Field(None, description="ID người dùng đã đăng nhập (nếu có)")
    user_name: Optional[str] = Field(None, description="Tên hiển thị người dùng (nếu có)")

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
        description="APPROVE (xác nhận & ẩn quán), RESOLVE_KEEP (đánh dấu đã xử lý & giữ quán hiển thị) hoặc REJECT (bác bỏ báo cáo)",
    )

