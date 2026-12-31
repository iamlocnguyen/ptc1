"""Fixed Backend configuration for the Chapter 3.5 recommendation engine and weather rules.

Per NFR-05 and Section 3.4.1 of the system design report, all core algorithm weights,
budget thresholds, calorie defaults, weather labels, and initial context rules are defined
directly in Backend source configuration and are not editable from Client applications.
"""
from datetime import time
from typing import Dict, List, Optional, Tuple

# Default reference location: Giảng đường Nguyễn Đăng, Học viện Nông nghiệp Việt Nam
DEFAULT_HUB_CODE: str = "HVNN"
DEFAULT_HUB_NAME: str = "Giảng đường Nguyễn Đăng, Học viện Nông nghiệp Việt Nam"
DEFAULT_LOCATION_LAT: float = 21.0046
DEFAULT_LOCATION_LON: float = 105.9387

# Search radius bounds (km) and fixed distance-scoring reference (km)
DEFAULT_RADIUS_KM: float = 3.0
MIN_RADIUS_KM: float = 1.0
MAX_RADIUS_KM: float = 5.0
DISTANCE_SCORE_MAX_KM: float = 5.0
DISTANCE_SCORE_EXPONENT: float = 1.8

# Normalized 5-axis weights: (time, nutrition, distance, personal, weather)
WEIGHTS_PERSONALIZED: Dict[str, float] = {
    "time": 0.25,
    "nutrition": 0.25,
    "distance": 0.20,
    "personal": 0.20,
    "weather": 0.10,
}

WEIGHTS_COLD_START: Dict[str, float] = {
    "time": 0.30,
    "nutrition": 0.25,
    "distance": 0.30,
    "personal": 0.00,
    "weather": 0.15,
}

# Restaurant ranking blend: 0.85 * S_dish + 0.15 * S_trust
RESTAURANT_DISH_WEIGHT: float = 0.85
RESTAURANT_TRUST_WEIGHT: float = 0.15

# Trust score parameters (S_trust in 0..100)
TRUST_ATTP_POINTS: float = 50.0
TRUST_REVIEW_MAX_POINTS: float = 50.0
TRUST_SPONSOR_POINTS: float = 5.0
TRUST_BAYESIAN_PRIOR_COUNT: float = 5.0
TRUST_DEFAULT_ADMIN_RATING: float = 2.5

# Budget ceilings (VND) & score adjustments
BUDGET_CEILINGS_VND: Dict[str, float] = {
    "LOW": 30000.0,
    "MEDIUM": 50000.0,
    "HIGH": 80000.0,
}
DEFAULT_QUICK_BUDGET_VND: float = 30000.0
BUDGET_BONUS_WITHIN: float = 5.0
BUDGET_PENALTY_SLIGHT_OVER: float = -5.0   # C < p <= 1.2C
BUDGET_PENALTY_HIGH_OVER: float = -10.0    # p > 1.2C
SEASON_BONUS_EXACT: float = 5.0

# Activity level and target goal multipliers (Mifflin-St Jeor)
ACTIVITY_MULTIPLIERS: Dict[str, float] = {
    "LOW": 1.2,
    "MODERATE": 1.55,
    "HIGH": 1.725,
    "VERY_HIGH": 1.9,
}

GOAL_MULTIPLIERS: Dict[str, float] = {
    "LOSE_WEIGHT": 0.85,
    "GAIN_WEIGHT": 1.10,
    "MAINTAIN_WEIGHT": 1.00,
    "HEALTHY_EATING": 1.00,
}

DEFAULT_MAIN_MEAL_KCAL: float = 650.0
DEFAULT_SNACK_MEAL_KCAL: float = 230.0

# 6 standard meal periods (Asia/Ho_Chi_Minh)
# (code, name, description, start_time, end_time, sort_order, cal_ratio, is_main_meal)
MEAL_TYPE_SPECS: List[Tuple[str, str, str, time, time, int, float, bool]] = [
    ("BREAKFAST", "Bữa sáng", "Khung giờ ăn sáng 05:00 - 10:00", time(5, 0), time(10, 0), 1, 0.30, True),
    ("LUNCH", "Bữa trưa", "Khung giờ ăn trưa 10:00 - 14:00", time(10, 0), time(14, 0), 2, 0.35, True),
    ("AFTERNOON", "Bữa xế", "Khung giờ ăn xế chiều 14:00 - 17:00", time(14, 0), time(17, 0), 3, 0.10, False),
    ("DINNER", "Bữa tối", "Khung giờ ăn tối 17:00 - 21:00", time(17, 0), time(21, 0), 4, 0.25, True),
    ("LATE_EVENING", "Bữa tối muộn", "Khung giờ tối muộn 21:00 - 23:00", time(21, 0), time(23, 0), 5, 0.10, False),
    ("NIGHT", "Bữa đêm", "Khung giờ ăn đêm 23:00 - 05:00 hôm sau", time(23, 0), time(5, 0), 6, 0.10, False),
]

# 5 normalized seasons (code, name, start_month, end_month)
SEASON_SPECS: List[Tuple[str, str, Optional[int], Optional[int]]] = [
    ("SPRING", "Xuân", 2, 4),
    ("SUMMER", "Hạ", 5, 7),
    ("AUTUMN", "Thu", 8, 10),
    ("WINTER", "Đông", 11, 1),
    ("ALL_YEAR", "Quanh năm", None, None),
]

# 15 weather labels per Table 3.42
# (code, priority, name, description, min_temp, max_temp, min_humidity, weather_codes)
WEATHER_LABEL_SPECS: List[
    Tuple[str, int, str, str, Optional[float], Optional[float], Optional[float], Optional[List[int]]]
] = [
    ("THUNDERSTORM", 100, "Dông", "Mã OpenWeatherMap 200-232", None, None, None, list(range(200, 233))),
    ("HEAVY_RAIN", 90, "Mưa to", "Mã OpenWeatherMap 502-504, 522", None, None, None, [502, 503, 504, 522]),
    ("RAINY", 80, "Mưa", "Mã OpenWeatherMap 500, 501, 511, 520, 521, 531", None, None, None, [500, 501, 511, 520, 521, 531]),
    ("DRIZZLE", 70, "Mưa phùn", "Mã OpenWeatherMap 300-321", None, None, None, list(range(300, 322))),
    ("VERY_HOT", 60, "Nắng nóng", "Nhiệt độ >= 35°C", 35.0, None, None, None),
    ("VERY_COLD", 58, "Rét đậm, rét hại", "Nhiệt độ <= 15°C", None, 15.0, None, None),
    ("HOT_HUMID", 50, "Oi bức", "Nhiệt độ >= 30°C và độ ẩm >= 75%", 30.0, None, 75.0, None),
    ("HOT", 45, "Nóng", "Nhiệt độ >= 30°C", 30.0, None, None, None),
    ("COLD", 40, "Lạnh", "Nhiệt độ trên 15°C đến dưới 20°C", 15.01, 19.99, None, None),
    ("FOGGY", 35, "Sương mù", "Mã OpenWeatherMap 701, 741", None, None, None, [701, 741]),
    ("HAZY", 33, "Mù khô, khói bụi", "Mã OpenWeatherMap 711, 721, 731, 761", None, None, None, [711, 721, 731, 761]),
    ("COOL", 30, "Mát", "Nhiệt độ từ 20°C đến dưới 24°C", 20.0, 23.99, None, None),
    ("SUNNY", 20, "Trời nắng", "Mã OpenWeatherMap 800, 801", None, None, None, [800, 801]),
    ("CLOUDY", 15, "Nhiều mây", "Mã OpenWeatherMap 802-804", None, None, None, [802, 803, 804]),
    ("MILD", 0, "Ôn hòa", "Các trường hợp còn lại", None, None, None, None),
]

# Standard allergen catalog (code, name, keywords_for_matching)
ALLERGEN_SPECS: List[Tuple[str, str, List[str]]] = [
    ("SEAFOOD", "Hải sản", ["hải sản", "đồ biển", "thủy hải sản", "tôm", "cua", "mực", "ốc", "hàu", "ngao", "sò", "cá", "mắm"]),
    ("SHELLFISH", "Động vật có vỏ", ["động vật có vỏ", "tôm", "cua", "ghẹ", "ốc", "mực", "hàu", "ngao", "sò", "giáp xác"]),
    ("FISH", "Cá", ["cá", "chả cá", "nước mắm"]),
    ("PEANUT", "Lạc / Đậu phộng", ["lạc", "đậu phộng"]),
    ("DAIRY", "Sữa", ["sữa", "phô mai", "bơ sữa", "kem cheese", "dairy"]),
    ("EGG", "Trứng", ["trứng", "egg"]),
    ("GLUTEN", "Gluten / Bột mì", ["gluten", "bột mì", "lúa mì", "bánh mì"]),
    ("SOY", "Đậu nành", ["đậu nành", "đậu phụ", "tàu hũ", "xì dầu", "soy"]),
    ("SESAME", "Vừng / Mè", ["vừng", "mè", "sesame"]),
    ("TREE_NUT", "Các loại hạt", ["hạt điều", "hạnh nhân", "óc chó", "hạt dẻ", "tree nut"]),
    ("MSG", "Mì chính / Bột ngọt", ["mì chính", "bột ngọt", "msg"]),
    ("MUSHROOM", "Nấm", ["nấm", "mộc nhĩ", "mushroom"]),
    ("BEEF", "Thịt bò", ["thịt bò", "bò", "beef"]),
    ("HONEY", "Mật ong", ["mật ong", "honey"]),
]

# Standard dietary types (code, name, description, is_strict)
DIETARY_TYPE_SPECS: List[Tuple[str, str, str, bool]] = [
    ("VEGAN", "Thuần chay", "Không sử dụng bất kỳ nguyên liệu nào có nguồn gốc động vật.", True),
    ("VEGETARIAN", "Ăn chay", "Không sử dụng thịt, cá và hải sản.", True),
    ("GLUTEN_FREE", "Không gluten", "Không chứa lúa mì hoặc gluten.", True),
    ("KETO", "Keto", "Ít tinh bột, giàu chất béo tốt và đạm.", False),
    ("LOW_CARB", "Ít tinh bột", "Hạn chế tinh bột và đường.", False),
    ("HIGH_PROTEIN", "Giàu đạm", "Ưu tiên món giàu protein.", False),
    ("HEALTHY", "Ăn lành mạnh", "Ưu tiên món thanh đạm, cân bằng dinh dưỡng.", False),
]

# Standard dish tags (code, name, keywords_for_auto_tagging)
TAG_SPECS: List[Tuple[str, str, List[str]]] = [
    ("HOT", "Nóng", ["nóng", "ấm", "ấm bụng", "lẩu", "phở", "bún", "cháo", "súp", "canh", "nướng", "kho", "rim", "hầm"]),
    ("COOL", "Mát", ["mát", "lạnh", "giải nhiệt", "đá", "chè", "trà", "sinh tố", "nước ép", "sữa chua", "kem", "cà phê"]),
    ("SOUP", "Món nước", ["nước", "phở", "bún", "miến", "mì nước", "hủ tiếu", "canh", "súp", "cháo", "lẩu"]),
    ("FAST", "Ăn nhanh", ["ăn nhanh", "bánh mì", "xôi", "cơm hộp", "bình dân"]),
    ("SPICY", "Cay", ["cay", "chua cay", "sa tế", "ớt", "kim chi", "thái"]),
    ("HOTPOT", "Lẩu", ["lẩu"]),
    ("GRILL", "Nướng", ["nướng", "bbq"]),
    ("LIGHT", "Thanh đạm", ["thanh đạm", "cuốn", "gỏi", "nộm", "salad", "luộc", "hấp", "chay"]),
    ("SNACK", "Ăn vặt", ["ăn vặt", "nem", "ốc", "há cảo", "xíu mại", "bánh tráng", "khoai"]),
    ("DRINK", "Đồ uống", ["trà", "cà phê", "sinh tố", "nước ép", "trà sữa", "đồ uống"]),
    ("FILLING", "No lâu", ["cơm", "xôi", "no lâu", "suất"]),
]

# Initial context rules seeded from Backend configuration (Section 3.5.8)
# (rule_code, rule_name, weather_label_code, meal_type_code, min_temp, max_temp, priority, category_keywords, tag_codes)
INITIAL_CONTEXT_RULES: List[
    Tuple[str, str, Optional[str], Optional[str], Optional[float], Optional[float], int, List[str], List[str]]
] = [
    ("RULE_THUNDERSTORM_HOT", "Trời dông ưu tiên món nóng, món nước", "THUNDERSTORM", None, None, None, 100, ["phở", "bún", "lẩu"], ["HOT", "SOUP"]),
    ("RULE_HEAVY_RAIN_HOT", "Mưa to ưu tiên món nước nóng ấm", "HEAVY_RAIN", None, None, None, 95, ["phở", "bún", "lẩu", "cơm"], ["HOT", "SOUP"]),
    ("RULE_RAINY_HOT", "Trời mưa ưu tiên món nước và món nóng", "RAINY", None, None, None, 90, ["phở", "bún", "món nước", "lẩu"], ["HOT", "SOUP"]),
    ("RULE_DRIZZLE_WARM", "Mưa phùn ưu tiên món nước ấm bụng", "DRIZZLE", None, None, None, 80, ["phở", "bún", "cơm"], ["HOT", "SOUP"]),
    ("RULE_VERY_HOT_COOL", "Nắng nóng ưu tiên đồ uống và món mát", "VERY_HOT", None, 35.0, None, 75, ["cà phê", "thức uống", "chè", "tráng miệng"], ["COOL", "DRINK", "LIGHT"]),
    ("RULE_VERY_COLD_HOTPOT", "Rét đậm ưu tiên lẩu, nướng, món nước nóng", "VERY_COLD", None, None, 15.0, 72, ["lẩu", "nướng", "phở", "bún"], ["HOT", "HOTPOT", "SOUP"]),
    ("RULE_HOT_HUMID_COOL", "Oi bức ưu tiên đồ uống giải nhiệt và món thanh đạm", "HOT_HUMID", None, 30.0, None, 65, ["cà phê", "thức uống", "chè", "cuốn"], ["COOL", "LIGHT", "DRINK"]),
    ("RULE_HOT_COOL", "Trời nóng ưu tiên đồ uống mát và món nhẹ", "HOT", None, 30.0, None, 60, ["cà phê", "thức uống", "chè", "cuốn"], ["COOL", "LIGHT"]),
    ("RULE_COLD_HOT", "Trời lạnh ưu tiên lẩu, món nước và món nóng", "COLD", None, None, 19.99, 55, ["lẩu", "nướng", "phở", "bún"], ["HOT", "SOUP"]),
    ("RULE_COOL_AFTERNOON", "Trời mát buổi xế ưu tiên ăn vặt và đồ uống", "COOL", "AFTERNOON", None, None, 45, ["ăn vặt", "chè", "cà phê"], ["SNACK", "COOL"]),
    ("RULE_COOL_GENERAL", "Trời mát ưu tiên món nước, nướng và ăn vặt", "COOL", None, None, None, 40, ["phở", "bún", "lẩu", "nướng", "cơm"], ["HOT", "GRILL"]),
    ("RULE_SUNNY_AFTERNOON", "Trời nắng buổi xế ưu tiên giải khát", "SUNNY", "AFTERNOON", None, None, 35, ["cà phê", "thức uống", "chè"], ["COOL", "DRINK"]),
    ("RULE_SUNNY_GENERAL", "Trời nắng ưu tiên món thanh đạm và giải nhiệt", "SUNNY", None, None, None, 30, ["cơm", "bún", "cuốn", "cà phê"], ["LIGHT", "COOL"]),
    ("RULE_CLOUDY_GENERAL", "Trời nhiều mây ưu tiên cơm và món nước", "CLOUDY", None, None, None, 20, ["cơm", "phở", "bún"], ["FILLING", "SOUP"]),
    ("RULE_MILD_GENERAL", "Thời tiết ôn hòa ưu tiên đa dạng cơm và món nước", "MILD", None, None, None, 10, ["cơm", "phở", "bún", "bánh mì"], ["FILLING", "LIGHT"]),
]

# Category interest score rules (Section 3.5.7)
CATEGORY_SCORE_DEFAULT: int = 50
CATEGORY_SCORE_MIN: int = 0
CATEGORY_SCORE_MAX: int = 100
CATEGORY_SCORE_VIEW_DISH_DELTA: int = 1
CATEGORY_SCORE_FAV_DISH_DELTA: int = 10
CATEGORY_SCORE_SURVEY_FAV_DELTA: int = 30

# Auth brute-force lockout (NFR-02)
MAX_FAILED_LOGIN_ATTEMPTS: int = 5
ACCOUNT_LOCKOUT_MINUTES: int = 15

# Weather cache TTL in minutes (Table 3.58)
WEATHER_CACHE_TTL_MINUTES: int = 30

# Random dish selection parameters (Section 3.5.7)
LUCKY_TOP_POOL_SIZE: int = 20
LUCKY_NO_REPEAT_RECENT: int = 3

# Default pagination (Section 3.5.8)
DEFAULT_RECOMMENDATION_PAGE_SIZE: int = 10
