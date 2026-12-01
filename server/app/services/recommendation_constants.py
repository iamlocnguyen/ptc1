"""Hằng số khởi tạo mặc định (Seed / Fallback) cho thuật toán gợi ý món ăn (CARS).

Lưu ý kiến trúc:
    Các từ điển dị ứng và từ khóa thẻ ngữ cảnh trong module này chỉ đóng vai trò dữ liệu hạt giống
    ban đầu (initial seed) và fallback khi CSDL chưa cấu hình. Khi hệ thống vận hành, toàn bộ
    trọng số, ngưỡng ngân sách, điểm thưởng, từ điển dị ứng và từ khóa tag đều được đọc động
    từ bảng `algorithm_configs` và `ingredients` trong PostgreSQL.
"""

from typing import Dict, List, Tuple

# 1. HẰNG SỐ KHUNG GIỜ BỮA ĂN CHUẨN
# (key, match_code, name, time_range_str, start_min, end_min, ratio, fallback_cal)
MEAL_PERIOD_CONFIG = [
    ("breakfast",   "breakfast", "Bữa sáng",        "06:00 - 10:00",  6 * 60,       10 * 60,     0.25, 450),
    ("lunch",       "lunch",     "Bữa trưa",        "10:00 - 14:00", 10 * 60,       14 * 60,     0.35, 650),
    ("snack",       "snack",     "Bữa xế",          "14:00 - 17:00", 14 * 60,       17 * 60,     0.10, 250),
    ("dinner",      "dinner",    "Bữa tối",         "17:00 - 21:30", 17 * 60,       21 * 60 + 30,0.30, 600),
    ("late_dinner", "dinner",    "Bữa tối muộn",    "21:30 - 23:00", 21 * 60 + 30,  23 * 60,     0.25, 500),
    ("late_night",  "snack",     "Bữa đêm",         "23:00 - 06:00", 23 * 60,       6 * 60,      0.10, 250),
]

# 2. HỆ SỐ THỂ TRẠNG, ĐỘ CAY, NGÂN SÁCH & TRỌNG SỐ CHẤM ĐIỂM MẶC ĐỊNH
PAL_MULTIPLIER_MAP: Dict[str, float] = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}

SPICY_TOLERANCE_MAP: Dict[str, int] = {
    "none": 0,
    "mild": 1,
    "medium": 2,
    "hot": 3,
}

BUDGET_CEILING_MAP: Dict[str, float] = {
    "budget": 40000.0,
    "moderate": 80000.0,
    "premium": 300000.0,
}

BUDGET_BAND_MAP: Dict[str, Tuple[float, float]] = {
    "budget": (0.0, 40000.0),
    "moderate": (40000.0, 80000.0),
    "premium": (80000.01, 300000.0),
}

DEFAULT_BUDGET_BAND: Tuple[float, float] = (0.0, 50000.0)

# Bộ trọng số 5 trục: (w_time, w_nutrition, w_distance, w_personal, w_weather)
SCORING_WEIGHTS_PERSONALIZED: Tuple[float, float, float, float, float] = (0.25, 0.25, 0.20, 0.20, 0.10)
SCORING_WEIGHTS_COLD_START: Tuple[float, float, float, float, float] = (0.30, 0.25, 0.30, 0.00, 0.15)

LEGACY_WEATHER_SNAPSHOTS: Dict[str, Dict[str, object]] = {
    "hot": {"temp": 34.0, "humidity": 65.0, "precipitation": 0.0, "condition": "SUNNY"},
    "cold": {"temp": 15.0, "humidity": 70.0, "precipitation": 0.0, "condition": "CLOUDY"},
    "rainy": {"temp": 23.0, "humidity": 88.0, "precipitation": 4.0, "condition": "MODERATE_RAIN"},
    "mild": {"temp": 24.0, "humidity": 65.0, "precipitation": 0.0, "condition": "PARTLY_CLOUDY"},
}

WEATHER_CONDITION_KEYWORD_GROUPS: Tuple[Tuple[str, ...], ...] = (
    ("mưa", "rain", "drizzle", "shower", "storm", "thunder"),
    ("nắng", "sunny", "clear", "oi"),
    ("nồm", "ẩm", "humid", "sương"),
    ("mát", "cloud", "cool", "gió"),
    ("lạnh", "rét", "cold", "freez"),
)

# 3. HẠT GIỐNG TỪ ĐIỂN DỊ ỨNG & TỪ KHÓA NGỮ CẢNH (SEED CHO `algorithm_configs`)
DEFAULT_ALLERGEN_RULES: List[Dict[str, object]] = [
    {
        "name": "Hải sản",
        "aliases": [],
        "children": ["Tôm", "Cua đồng", "Mực", "Cá", "Ốc", "Nước mắm", "Mắm tôm"],
        "name_keywords": [],
        "exclude_keywords": [],
    },
    {
        "name": "Động vật có vỏ",
        "aliases": ["Tôm, cua, ốc"],
        "children": ["Tôm", "Cua đồng", "Ốc", "Mực", "Mắm tôm"],
        "name_keywords": [],
        "exclude_keywords": [],
    },
    {
        "name": "Tôm",
        "aliases": [],
        "children": [],
        "name_keywords": ["tôm"],
        "exclude_keywords": [],
    },
    {
        "name": "Cua đồng",
        "aliases": [],
        "children": [],
        "name_keywords": ["cua", "riêu"],
        "exclude_keywords": [],
    },
    {
        "name": "Mực",
        "aliases": [],
        "children": [],
        "name_keywords": ["mực"],
        "exclude_keywords": [],
    },
    {
        "name": "Ốc",
        "aliases": [],
        "children": [],
        "name_keywords": ["ốc"],
        "exclude_keywords": [],
    },
    {
        "name": "Cá",
        "aliases": [],
        "children": [],
        "name_keywords": ["cá"],
        "exclude_keywords": [],
    },
    {
        "name": "Mắm tôm",
        "aliases": [],
        "children": [],
        "name_keywords": ["mắm tôm"],
        "exclude_keywords": [],
    },
    {
        "name": "Nước mắm",
        "aliases": [],
        "children": [],
        "name_keywords": ["nước mắm"],
        "exclude_keywords": [],
    },
    {
        "name": "Sữa",
        "aliases": ["Sữa bò"],
        "children": ["Sữa", "Sữa bò", "Bơ (sữa)", "Phô mai"],
        "name_keywords": ["sữa", "trà sữa", "kem cheese"],
        "exclude_keywords": ["sữa đậu"],
    },
    {
        "name": "Phô mai",
        "aliases": [],
        "children": [],
        "name_keywords": ["phô mai", "kem cheese"],
        "exclude_keywords": [],
    },
    {
        "name": "Bơ (sữa)",
        "aliases": ["Bơ"],
        "children": [],
        "name_keywords": ["bơ sữa"],
        "exclude_keywords": [],
    },
    {
        "name": "Gluten",
        "aliases": ["Bột mì"],
        "children": [],
        "name_keywords": [],
        "exclude_keywords": [],
    },
    {
        "name": "Trứng",
        "aliases": [],
        "children": [],
        "name_keywords": ["trứng"],
        "exclude_keywords": [],
    },
    {
        "name": "Đậu phộng",
        "aliases": [],
        "children": [],
        "name_keywords": ["đậu phộng", "lạc"],
        "exclude_keywords": [],
    },
    {
        "name": "Đậu nành",
        "aliases": [],
        "children": [],
        "name_keywords": ["đậu nành", "đậu phụ", "đậu hũ", "tàu hũ", "tahu"],
        "exclude_keywords": [],
    },
    {
        "name": "Vừng",
        "aliases": ["Mè (vừng)"],
        "children": [],
        "name_keywords": [],
        "exclude_keywords": [],
    },
    {
        "name": "Mì chính",
        "aliases": ["Bột ngọt (mì chính)"],
        "children": [],
        "name_keywords": [],
        "exclude_keywords": [],
    },
    {"name": "Các loại hạt", "aliases": [], "children": [], "name_keywords": [], "exclude_keywords": []},
    {"name": "Thịt bò", "aliases": [], "children": [], "name_keywords": [], "exclude_keywords": []},
    {"name": "Nấm", "aliases": [], "children": [], "name_keywords": [], "exclude_keywords": []},
    {"name": "Trái cây", "aliases": [], "children": [], "name_keywords": [], "exclude_keywords": []},
    {"name": "Đường mía", "aliases": [], "children": [], "name_keywords": [], "exclude_keywords": []},
]

_SOUP_KW = ["phở", "bún", "miến", "mì nước", "mì vằn thắn", "canh", "súp", "cháo", "hủ tiếu", "lẩu"]
_WARM_KW = [*_SOUP_KW, "nóng", "hấp", "nướng", "rim", "kho", "hầm", "sốt", "chảo"]
_COOL_SWEET_KW = ["chè", "trà", "cà phê", "sinh tố", "nước ép", "sữa chua", "kem", "đá", "mát"]

DEFAULT_TAG_KEYWORD_RULES: Dict[str, List[str]] = {
    "nước": list(_SOUP_KW),
    "nóng": list(_WARM_KW),
    "ấm bụng": list(_WARM_KW),
    "ấm": list(_WARM_KW),
    "thanh đạm": ["hấp", "luộc", "cuốn", "canh", "chay", "thanh mát", "tươi", "salad", "nộm", "gỏi", "bún"],
    "no lâu": ["cơm", "xôi", "bánh mì", "phở", "bún", "mì", "suất"],
    "lạnh": list(_COOL_SWEET_KW),
    "giải nhiệt": list(_COOL_SWEET_KW),
    "ngọt": list(_COOL_SWEET_KW),
    "ăn vặt": ["ăn vặt", "bánh tráng", "nem", "ốc", "há cảo", "xíu mại", "ram", "khoai", "chéo"],
    "đậm đà": ["kho", "rim", "nướng", "lẩu", "bò", "sốt", "mắm", "bún bò", "cơm tấm"],
    "chua cay": ["chua cay", "thái", "tom yum", "lẩu thái", "bún thái", "kim chi", "me", "sấu"],
    "cuốn": ["cuốn", "gỏi", "nem lụi", "bánh tráng", "phở cuốn", "bò bía"],
    "lai rai": ["ốc", "lẩu", "nướng", "chân gà", "nem", "ngao", "sò", "bia", "nhậu"],
    "cay": ["cay", "sa tế", "ớt", "thái", "kim chi", "tứ xuyên", "mì cay"],
}

DISCLAIMER_TEXT = (
    "Thông tin dị ứng và thành phần dinh dưỡng được tổng hợp tự động và chỉ mang tính chất tham khảo. "
    "Vui lòng xác nhận trực tiếp với nhà hàng trước khi sử dụng nếu bạn có tiền sử dị ứng nghiêm trọng."
)
