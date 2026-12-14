"""Định nghĩa kiểu tĩnh cho dịch vụ quản trị Admin và xác thực RoleLoginResponse."""

from typing import Dict, List, Literal, Optional, Union
from typing_extensions import NotRequired, TypedDict


class SystemStatsDict(TypedDict):
    """Số liệu thống kê tổng quan hệ thống trả về cho Admin Dashboard."""

    total_restaurants: int
    active_restaurants: int
    inactive_restaurants: int
    total_dishes: int
    total_categories: int
    total_users: int
    pending_reports_count: int
    flagged_restaurants_count: int
    total_ingredients: int
    total_notifications: int
    total_reviews: int
    total_route_clicks: int
    average_rating: float


class TopRestaurantStatDict(TypedDict):
    """Thống kê một quán ăn nằm trong Top hành vi tương tác."""

    restaurant_id: int
    restaurant_name: str
    count: int
    rating: Optional[float]


class InteractionDistributionDict(TypedDict):
    """Mục phân bố lượt tương tác theo khung giờ hoặc nhãn thời tiết."""

    label: str
    count: int


class BehaviorStatsDict(TypedDict):
    """Báo cáo phân tích hành vi người dùng từ bảng `user_history`."""

    top_route_restaurants: List[TopRestaurantStatDict]
    top_viewed_restaurants: List[TopRestaurantStatDict]
    by_time_slot: List[InteractionDistributionDict]
    by_weather: List[InteractionDistributionDict]


class TagSummaryDict(TypedDict):
    """Thông tin tổng hợp của một tag món ăn / luật CARS."""

    name: str
    dish_count: int
    rule_count: int
    keywords: List[str]
    in_config: bool


class TagMutationResultDict(TypedDict):
    """Kết quả sau khi cập nhật / gộp / xóa một tag trên hệ thống."""

    message: str
    affected_dishes: int
    affected_rules: int
    tag: Optional[TagSummaryDict]


class RoleLoginUserDataDict(TypedDict):
    """Thông tin chi tiết tài khoản thực khách trả về trong `RoleLoginResponse.data`."""

    id: Optional[int]
    email: str
    full_name: Optional[str]
    phone: Optional[str]
    avatar_url: Optional[str]
    is_onboarded: bool


class RoleLoginAdminDataDict(TypedDict):
    """Thông tin chi tiết tài khoản quản trị viên trả về trong `RoleLoginResponse.data`."""

    id: Optional[int]
    email: str
    full_name: Optional[str]
    is_active: bool


RoleLoginData = Union[RoleLoginUserDataDict, RoleLoginAdminDataDict]


class ImageUploadResultDict(TypedDict):
    """Kết quả trả về khi tải ảnh lên Cloudinary CDN hoặc lưu cục bộ."""

    url: str
    public_id: NotRequired[Optional[str]]
    local_path: NotRequired[Optional[str]]
    filename: str
    size: int
    storage: Literal["cloudinary", "local"]


class DishDedupSummaryDict(TypedDict):
    """Thống kê kết quả khử trùng ảnh món ăn."""

    duplicate_groups: int
    dishes_cleared: int
    distinct_dishes_with_image: int


class RestaurantDedupSummaryDict(TypedDict):
    """Thống kê kết quả khử trùng ảnh cửa hàng."""

    duplicate_groups: int
    restaurants_cleared: int


class AllDedupSummaryDict(TypedDict):
    """Tổng hợp kết quả khử trùng ảnh toàn CSDL."""

    dishes: DishDedupSummaryDict
    restaurants: RestaurantDedupSummaryDict


class ReportSubmitResultDict(TypedDict):
    """Kết quả sau khi người dùng gửi báo cáo quán ăn."""

    success: bool
    message: str
    restaurant_id: int
    report_type: str
    pending_reports_count: int
    is_highlighted: bool


class ReportResolveResultDict(TypedDict):
    """Kết quả sau khi Admin duyệt/từ chối báo cáo quán ăn."""

    success: bool
    message: str
    restaurant_id: int
    resolved_count: int
    is_active: bool


class ReportHistoryDeleteResultDict(TypedDict):
    """Kết quả xóa lịch sử báo cáo đã xử lý."""

    success: bool
    message: str
    deleted_count: int
    restaurant_id: Optional[int]


class MenuAlignSummaryDict(TypedDict):
    """Báo cáo tổng kết chuẩn hóa thực đơn cho toàn bộ quán ăn."""

    total_restaurants: int
    total_dishes: int
    theme_counts: Dict[str, int]


class DishDescriptionRepairResultDict(TypedDict):
    """Kết quả quét và sửa mô tả món ăn bị lệch tên."""

    dry_run: bool
    total_scanned: int
    already_matched: int
    skipped_non_template: int
    mismatched_template_found: int
    updated: int
    skipped_cas_conflict: int
    sample_ids: List[int]

