"""Định nghĩa kiểu tĩnh cho hệ thống gợi ý CARS (pipeline 3 tầng, scorers, selectors)."""

from typing import TYPE_CHECKING, Callable, Dict, List, Literal, Mapping, Optional, Protocol, Sequence, Set, Tuple, runtime_checkable
from typing_extensions import NotRequired, TypedDict

from server.app.typedefs.common import AllergenRuleInput

if TYPE_CHECKING:
    from server.app.models.user import User
    from server.app.schemas.recommendation import ContextualRecommendationResponse

MealPeriodKey = Literal["breakfast", "lunch", "snack", "dinner", "late_night"]
BudgetRangeCode = Literal["budget", "moderate", "premium"]
GoalCode = Literal["maintain", "lose_weight", "gain_muscle", "eat_healthy"]


class MealPeriodInfoDict(TypedDict):
    """Thông tin khung giờ ăn uống hiện tại kèm tỷ lệ TDEE và calo dự phòng."""

    key: str
    match_code: str
    name: str
    time_range: str
    ratio: float
    fallback_cal: int


@runtime_checkable
class UserNutritionProfileProtocol(Protocol):
    """Giao diện tối thiểu để kiểm tra hồ sơ thể chất hợp lệ (hỗ trợ cả ORM `User` lẫn `SimpleNamespace`)."""

    height_cm: Optional[float]
    weight_kg: Optional[float]
    birth_year: Optional[int]
    gender: Optional[str]


@runtime_checkable
class TdeeUserProfileProtocol(UserNutritionProfileProtocol, Protocol):
    """Giao diện hồ sơ người dùng đầy đủ để tính TDEE theo Mifflin-St Jeor."""

    activity_level: Optional[str]


class AlgoWeightsLike(Protocol):
    """Giao diện trọng số 5 trục chấm điểm CARS."""

    time: float
    nutrition: float
    distance: float
    personal: float
    weather: float


class BudgetCeilingsLike(Protocol):
    """Giao diện cấu hình trần ngân sách có khả năng xuất dict."""

    budget: float
    moderate: float
    premium: float

    def model_dump(self) -> Dict[str, float]:
        ...


class BonusesLike(Protocol):
    """Giao diện cấu hình điểm thưởng/phạt CARS có khả năng xuất dict."""

    best_seller: float
    attp: float
    sponsor: float
    high_rating: float
    low_rating_penalty: float
    season_exact: float
    season_all_year: float
    season_category_fallback: float

    def model_dump(self) -> Dict[str, float]:
        ...


class AlgoConfigLike(Protocol):
    """Hợp đồng cấu hình thuật toán CARS dùng chung cho `AlgorithmConfigResponse` và mock cấu hình."""

    @property
    def weights_personalized(self) -> AlgoWeightsLike:
        ...

    @property
    def weights_cold_start(self) -> AlgoWeightsLike:
        ...

    @property
    def weather_blend_category_pct(self) -> float:
        ...

    @property
    def budget_ceilings(self) -> BudgetCeilingsLike:
        ...

    @property
    def bonuses(self) -> BonusesLike:
        ...

    @property
    def allergen_rules(self) -> Sequence[AllergenRuleInput]:
        ...

    @property
    def tag_keyword_rules(self) -> Dict[str, List[str]]:
        ...


class LicenseBadgeDict(TypedDict):
    """Thông tin nhãn chứng nhận đã ánh xạ kèm URL ảnh biểu tượng và minh chứng."""

    code: str
    label: str
    image_url: Optional[str]
    proof_image_url: NotRequired[Optional[str]]


class RestaurantInfoDict(TypedDict):
    """Bản ghi thông tin quán ăn chuẩn hóa bên trong pipeline CARS."""

    id: int
    name: str
    address: Optional[str]
    phone: Optional[str]
    latitude: float
    longitude: float
    open_time: Optional[object]
    close_time: Optional[object]
    is_sponsor: bool
    rating: Optional[float]
    overall_rating: Optional[float]
    admin_rating: Optional[float]
    service_licenses: List[str]
    service_license_images: Dict[str, str]
    license_badges: NotRequired[List[LicenseBadgeDict]]
    distance_km: float
    distance_display: str
    image_url: Optional[str]


class DishCandidateDict(TypedDict):
    """Bản ghi món ăn ứng viên bên trong pipeline lọc và chấm điểm CARS."""

    id: int
    name: str
    price: float
    calories: Optional[int]
    spicy_level: Optional[int]
    allergens: List[str]
    dietary_tags: List[str]
    tags: List[str]
    meal_types: List[str]
    category_id: Optional[int]
    image_url: Optional[str]
    best_seller: bool
    context_badge: NotRequired[str]
    is_exact_season: NotRequired[bool]
    is_opinion_match: NotRequired[bool]


class RestaurantDishGroupDict(TypedDict):
    """Nhóm thông tin quán ăn cùng danh sách các món đã qua lọc dị ứng an toàn."""

    info: RestaurantInfoDict
    dishes: List[DishCandidateDict]


class DishEvaluationDict(TypedDict):
    """Kết quả chấm điểm cho từng món ăn của một quán."""

    dish: DishCandidateDict
    dish_score: float
    personal_match: bool
    rest_score: NotRequired[float]


class ScoredRestaurantDict(TypedDict):
    """Ứng viên quán ăn sau bước chấm điểm tổng hợp (đầu vào bộ chọn Hero/Feed)."""

    restaurant: RestaurantInfoDict
    score: float
    featured_dish: DishCandidateDict
    badges: List[str]
    explanation: str
    category_id: NotRequired[Optional[int]]
    scored_dishes: NotRequired[List[DishEvaluationDict]]


class ScoreableItemDict(TypedDict):
    """Giao diện tối thiểu cho hàm `softmax_sample_order` (chỉ yêu cầu khóa `score`)."""

    score: float


class SelectorRestaurantRefDict(TypedDict):
    """Giao diện tối thiểu phần tử `restaurant` mà `SoftmaxRotationSelector` đọc tới."""

    id: int
    service_licenses: List[str]


class SelectorDishRefDict(TypedDict):
    """Giao diện tối thiểu phần tử `featured_dish` mà `SoftmaxRotationSelector` đọc tới."""

    name: Optional[str]


class SelectorRestaurantItemDict(TypedDict):
    """Giao diện tối thiểu của một ứng viên đầu vào `SoftmaxRotationSelector` (tương thích test fixture gọn)."""

    restaurant: SelectorRestaurantRefDict
    score: float
    badges: List[str]
    category_id: NotRequired[Optional[int]]
    featured_dish: NotRequired[Optional[SelectorDishRefDict]]


class ScoringContextDict(TypedDict, total=False):
    """Ngữ cảnh dùng chung truyền cho các `RecommendationScorer`."""

    match_code: str
    target_meal_cal: float
    effective_goal: str
    weather_category_ids: Set[int]
    active_context_tags: Sequence[str]
    norm_context_tags: Set[str]
    category_blend_pct: float
    tag_keyword_rules: Optional[Dict[str, List[str]]]


class UserNutritionContextDict(TypedDict):
    """Ngữ cảnh dinh dưỡng và ràng buộc an toàn thực phẩm của người dùng hiện tại."""

    user: "Optional[User]"
    guest_notice: Optional[str]
    expanded_allergies: List[str]
    canonical_allergies: List[str]
    db_dynamic_name_terms: List[str]
    unverified_allergies: List[str]
    spicy_max: Optional[int]
    is_vegetarian: bool
    is_vegan: bool
    user_dietary: List[str]
    effective_goal: str
    target_meal_cal: float
    target_cal_display: str
    recent_restaurant_ids: NotRequired[Set[int]]


class WeatherContextDict(TypedDict):
    """Ngữ cảnh thời tiết, mùa và thẻ gợi ý `context_rules` đã giải mã."""

    current_season_id: Optional[int]
    season_name: Optional[str]
    season_category_ids: Set[int]
    weather_label: int
    weather_label_name: str
    weather_category_ids: Set[int]
    weather_desc: str
    active_context_tags: List[str]


class UserPreferencesContextDict(TypedDict):
    """Ngữ cảnh sở thích cá nhân nạp từ `favourite_dishes`, `user_history` và `opinion`."""

    favourite_dish_ids: Set[int]
    explicit_category_ids: Set[int]
    implicit_category_ids: Set[int]
    opinion_scores: Dict[int, int]
    recent_restaurant_ids: Set[int]
    has_personal_data: bool


class DishSafetyFilterParamsDict(TypedDict):
    """Bộ tham số bind cho truy vấn SQL PostGIS tìm quán và lọc cứng an toàn."""

    lon: float
    lat: float
    now_time: str
    spicy_max: Optional[int]
    is_vegetarian: bool
    is_vegan: bool
    is_guest: bool
    expanded_allergies_count: int
    expanded_allergies: List[str]
    canonical_allergies_count: int
    canonical_allergies_lower: List[str]
    search_radius: NotRequired[float]


class ContextualBundleDict(TypedDict):
    """Kết quả tổng hợp nội bộ của pipeline CARS dùng chung cho `/contextual` và `/curated-hub`."""

    contextual_response: "ContextualRecommendationResponse"
    user: "Optional[User]"
    scored_restaurants: List[ScoredRestaurantDict]
    period_info: MealPeriodInfoDict
    season_name: Optional[str]
    algo_cfg: AlgoConfigLike


@runtime_checkable
class NearbyDishRowProtocol(Protocol):
    """Cấu trúc một dòng kết quả trả về từ truy vấn SQL PostGIS `_build_nearby_dishes_sql`."""

    id: int
    name: str
    address: Optional[str]
    phone: Optional[str]
    latitude: float
    longitude: float
    open_time: Optional[object]
    close_time: Optional[object]
    is_sponsor: bool
    service_licenses: Optional[List[str]]
    service_license_images: Optional[Dict[str, str]]
    rating: Optional[float]
    admin_rating: Optional[float]
    distance_km: float
    image_url: Optional[str]
    dish_id: int
    dish_name: str
    dish_price: float
    dish_calories: Optional[int]
    dish_spicy_level: Optional[int]
    dish_allergens: Optional[List[str]]
    dish_dietary_tags: Optional[List[str]]
    dish_meal_types: Optional[List[str]]
    dish_category_id: Optional[int]
    dish_image_url: Optional[str]
    dish_ingredients: Optional[List[str]]
    dish_ingredient_allergens: Optional[List[str]]
    dish_tags: Optional[List[str]]
    dish_best_seller: Optional[bool]


DiverseFilterFn = Callable[[List[ScoredRestaurantDict], int], List[ScoredRestaurantDict]]
SortKeyMapping = Mapping[str, object]
TupleSortKeyFn = Callable[[DishEvaluationDict, RestaurantInfoDict], Tuple[object, ...]]
