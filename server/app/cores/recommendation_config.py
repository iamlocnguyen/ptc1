"""Fixed settings for the recommendation engine and weather rules (Chapter 3.5).

Weights, budget limits, default calories, weather labels, and initial context rules
live here in the Backend and cannot be edited by clients (NFR-05, Section 3.4.1).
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

# Initial context rules seeded from Backend configuration (matched by temperature + rain + meal_type)
# (rule_code, rule_name, meal_type_code, min_temp, max_temp, requires_rain, priority, category_keywords, tag_codes)
INITIAL_CONTEXT_RULES: List[
    Tuple[str, str, Optional[str], Optional[float], Optional[float], bool, int, List[str], List[str]]
] = [
    ("RULE_VERY_HOT_COOL", "Nắng nóng ưu tiên đồ uống và món mát", None, 34.0, None, False, 80, ["cà phê", "thức uống", "chè", "tráng miệng"], ["COOL", "DRINK", "LIGHT"]),
    ("RULE_VERY_COLD_HOTPOT", "Rét đậm ưu tiên lẩu, nướng, món nước nóng", None, None, 15.0, False, 75, ["lẩu", "nướng", "phở", "bún"], ["HOT", "HOTPOT", "SOUP"]),
    ("RULE_HOT_COOL", "Trời nóng ưu tiên đồ uống mát và món nhẹ", None, 29.0, 33.99, False, 65, ["cà phê", "thức uống", "chè", "cuốn"], ["COOL", "LIGHT"]),
    ("RULE_RAIN_WARM", "Trời mưa ưu tiên món nước và món nóng", None, None, None, True, 60, ["phở", "bún", "lẩu"], ["HOT", "SOUP"]),
    ("RULE_COLD_HOT", "Trời lạnh ưu tiên lẩu, món nước và món nóng", None, 15.01, 20.0, False, 55, ["lẩu", "nướng", "phở", "bún"], ["HOT", "SOUP"]),
    ("RULE_COOL_AFTERNOON", "Trời mát buổi xế ưu tiên ăn vặt và đồ uống", "AFTERNOON", 20.01, 28.99, False, 45, ["ăn vặt", "chè", "cà phê"], ["SNACK", "COOL"]),
    ("RULE_COOL_GENERAL", "Trời mát ưu tiên món nước, nướng và cơm", None, 20.01, 28.99, False, 40, ["phở", "bún", "lẩu", "nướng", "cơm"], ["HOT", "GRILL"]),
    ("RULE_MILD_GENERAL", "Thời tiết ôn hòa ưu tiên đa dạng cơm và món nước", None, None, None, False, 10, ["cơm", "phở", "bún", "bánh mì"], ["FILLING", "LIGHT"]),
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

# Weather cache TTL in minutes (Table 3.56)
WEATHER_CACHE_TTL_MINUTES: int = 30

# Random dish selection parameters (Section 3.5.7)
LUCKY_TOP_POOL_SIZE: int = 20
LUCKY_NO_REPEAT_RECENT: int = 3

# Default pagination (Section 3.5.8)
DEFAULT_RECOMMENDATION_PAGE_SIZE: int = 10
