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
        "aliases": ["Đồ biển", "Thủy hải sản"],
        "children": ["Tôm", "Cua đồng", "Mực", "Cá", "Ốc", "Hàu / Ngao / Sò", "Nước mắm", "Mắm tôm"],
        "name_keywords": ["hải sản"],
        "exclude_keywords": ["chay"],
    },
    {
        "name": "Động vật có vỏ",
        "aliases": ["Tôm, cua, ốc", "Giáp xác & nhuyễn thể"],
        "children": ["Tôm", "Cua đồng", "Ốc", "Mực", "Hàu / Ngao / Sò", "Mắm tôm"],
        "name_keywords": ["tôm", "cua", "ghẹ", "ốc", "mực", "hàu", "ngao", "sò"],
        "exclude_keywords": ["chay"],
    },
    {
        "name": "Tôm",
        "aliases": ["Tép", "Tôm sú", "Tôm thẻ"],
        "children": [],
        "name_keywords": ["tôm", "tép"],
        "exclude_keywords": ["tôm chay"],
    },
    {
        "name": "Cua đồng",
        "aliases": ["Cua", "Ghẹ", "Riêu cua"],
        "children": [],
        "name_keywords": ["cua", "ghẹ", "riêu cua"],
        "exclude_keywords": ["riêu chay", "cua chay"],
    },
    {
        "name": "Mực",
        "aliases": ["Bạch tuộc"],
        "children": [],
        "name_keywords": ["mực", "bạch tuộc"],
        "exclude_keywords": ["mực chay"],
    },
    {
        "name": "Ốc",
        "aliases": ["Ốc hương", "Ốc móng tay", "Ốc mít", "Ốc bươu"],
        "children": [],
        "name_keywords": ["ốc"],
        "exclude_keywords": ["ốc chay"],
    },
    {
        "name": "Hàu / Ngao / Sò",
        "aliases": ["Hàu", "Ngao", "Nghêu", "Sò", "Hến"],
        "children": [],
        "name_keywords": ["hàu", "ngao", "nghêu", "sò", "hến"],
        "exclude_keywords": ["chay"],
    },
    {
        "name": "Cá",
        "aliases": ["Cá hồi", "Cá thu", "Cá basa", "Chả cá"],
        "children": [],
        "name_keywords": ["cá hồi", "cá thu", "cá chép", "cá lăng", "chả cá", "cá basa"],
        "exclude_keywords": ["cá chay"],
    },
    {
        "name": "Mắm tôm",
        "aliases": ["Mắm ruốc"],
        "children": [],
        "name_keywords": ["mắm tôm", "mắm ruốc"],
        "exclude_keywords": ["chay"],
    },
    {
        "name": "Nước mắm",
        "aliases": ["Mắm"],
        "children": [],
        "name_keywords": ["nước mắm", "mắm nêm"],
        "exclude_keywords": ["mắm chay"],
    },
    {
        "name": "Sữa",
        "aliases": ["Sữa bò", "Sữa tươi", "Sữa đặc", "Chế phẩm từ sữa"],
        "children": ["Sữa bò", "Bơ (sữa)", "Phô mai"],
        "name_keywords": ["sữa", "trà sữa", "kem cheese", "kem tươi", "whipping"],
        "exclude_keywords": ["sữa đậu", "sữa hạt", "sữa yến mạch", "sữa dừa", "nước cốt dừa"],
    },
    {
        "name": "Phô mai",
        "aliases": ["Cheese", "Mozzarella", "Kem cheese"],
        "children": [],
        "name_keywords": ["phô mai", "cheese", "mozzarella", "cheddar"],
        "exclude_keywords": ["phô mai chay"],
    },
    {
        "name": "Bơ (sữa)",
        "aliases": ["Bơ", "Bơ lạt"],
        "children": [],
        "name_keywords": ["bơ sữa", "bơ lạt", "sốt bơ tỏi"],
        "exclude_keywords": ["bơ đậu phộng", "quả bơ", "sinh tố bơ"],
    },
    {
        "name": "Gluten",
        "aliases": ["Bột mì", "Gluten / Bột mì", "Lúa mì", "Bánh mì"],
        "children": [],
        "name_keywords": ["bột mì", "bánh mì", "mì ý", "spaghetti", "udon", "mì tôm", "quẩy", "bánh bao", "bột chiên"],
        "exclude_keywords": ["bún", "phở", "miến"],
    },
    {
        "name": "Trứng",
        "aliases": ["Trứng gà", "Trứng vịt", "Trứng cút", "Trứng muối"],
        "children": [],
        "name_keywords": ["trứng", "trứng muối", "trứng cút", "trứng lộn"],
        "exclude_keywords": [],
    },
    {
        "name": "Đậu phộng",
        "aliases": ["Lạc", "Đậu phộng (Lạc)", "Lạc rang"],
        "children": [],
        "name_keywords": ["đậu phộng", "lạc rang", "bơ đậu phộng"],
        "exclude_keywords": [],
    },
    {
        "name": "Đậu nành",
        "aliases": ["Đậu phụ", "Tàu hũ", "Sữa đậu nành", "Xì dầu"],
        "children": [],
        "name_keywords": ["đậu nành", "đậu phụ", "đậu hũ", "tàu hũ", "sữa đậu", "nước tương", "xì dầu"],
        "exclude_keywords": [],
    },
    {
        "name": "Vừng",
        "aliases": ["Mè (vừng)", "Mè / Vừng", "Mè trắng", "Mè đen"],
        "children": [],
        "name_keywords": ["vừng", "mè rang", "dầu mè"],
        "exclude_keywords": [],
    },
    {
        "name": "Các loại hạt",
        "aliases": ["Hạt dinh dưỡng"],
        "children": [],
        "name_keywords": ["hạt điều", "hạnh nhân", "óc chó", "hạt dẻ"],
        "exclude_keywords": [],
    },
    {
        "name": "Mật ong",
        "aliases": ["Ong"],
        "children": [],
        "name_keywords": ["mật ong"],
        "exclude_keywords": [],
    },
    {
        "name": "Mì chính",
        "aliases": ["Bột ngọt (mì chính)", "Bột ngọt"],
        "children": [],
        "name_keywords": ["mì chính", "bột ngọt"],
        "exclude_keywords": [],
    },
    {
        "name": "Nấm",
        "aliases": ["Các loại nấm"],
        "children": [],
        "name_keywords": ["nấm hương", "nấm kim châm", "nấm đùi gà", "nấm rơm", "nấm đông cô", "mộc nhĩ"],
        "exclude_keywords": [],
    },
    {
        "name": "Thịt bò",
        "aliases": ["Bò"],
        "children": [],
        "name_keywords": ["thịt bò", "bắp bò", "ba chỉ bò", "gầu bò", "nạm bò", "thăn bò", "bò wagyu"],
        "exclude_keywords": ["bò chay", "bò bía"],
    },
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
