"""Module Rule Engine phân loại và gợi ý 10 thể loại món ăn Việt Nam theo điều kiện thời tiết đa chiều.

Định nghĩa ma trận chấm điểm đa trục:
  1. Nhiệt độ (5 mức: freezing, cold, cool, warm, hot)
  2. Độ ẩm tương đối (4 mức: dry <55%, comfort 55-75%, humid 75-85%, very_humid >=85%)
  3. Cường độ mưa & hiện tượng (4 mức: none, drizzle, moderate_rain, heavy_rain — từ precipitation, WMO/OWM code & condition)
  4. Trạng thái tổ hợp khí hậu đặc trưng miền Bắc (7 tổ hợp: cold_rainy, cold_humid, damp_nom, hot_humid, hot_dry, cold_dry, pleasant_dry)
  5. Khung giờ ăn uống (7 khung giờ Việt Nam)
  6. Chu kỳ 4 mùa (spring, summer, autumn, winter)

Phục vụ gán nhãn cho bảng `weather_categories`, `WeatherService` và thuật toán gợi ý CARS (`RecommendationService`).
"""

import math
import re
from typing import List, Optional, Tuple, Dict, Any

# --- CÁC ĐỊNH DANH DANH MỤC CHUẨN TRONG DATABASE ---
CAT_ID_PHO_BUN = 1            # Phở, Bún & Món nước (display_order: 1)
CAT_ID_COM_XOI = 2            # Cơm & Xôi (display_order: 2)
CAT_ID_BANH_MI = 3            # Bánh mì (display_order: 3)
CAT_ID_DO_AN_VAT = 4          # Đồ ăn vặt (display_order: 7)
CAT_ID_CA_PHE_GIAI_KHAT = 5   # Cà phê & Thức uống giải khát (display_order: 9)
CAT_ID_LAU_NUONG = 6          # Lẩu & Nướng (display_order: 5)
CAT_ID_BANH_TRUYEN_THONG = 7  # Bánh truyền thống & Món cuốn (display_order: 4)
CAT_ID_OC_LAI_RAI = 8         # Ốc & Quán lai rai (display_order: 6)
CAT_ID_CHE_TRANG_MIENG = 9    # Chè & Tráng miệng (display_order: 8)
CAT_ID_CHAY = 10              # Ẩm thực Chay & Thực dưỡng (display_order: 10)

ALL_CATEGORY_IDS = [
    CAT_ID_PHO_BUN,
    CAT_ID_COM_XOI,
    CAT_ID_BANH_MI,
    CAT_ID_DO_AN_VAT,
    CAT_ID_CA_PHE_GIAI_KHAT,
    CAT_ID_LAU_NUONG,
    CAT_ID_BANH_TRUYEN_THONG,
    CAT_ID_OC_LAI_RAI,
    CAT_ID_CHE_TRANG_MIENG,
    CAT_ID_CHAY,
]

CATEGORY_DISPLAY_ORDER = {
    CAT_ID_PHO_BUN: 1,
    CAT_ID_COM_XOI: 2,
    CAT_ID_BANH_MI: 3,
    CAT_ID_BANH_TRUYEN_THONG: 4,
    CAT_ID_LAU_NUONG: 5,
    CAT_ID_OC_LAI_RAI: 6,
    CAT_ID_DO_AN_VAT: 7,
    CAT_ID_CHE_TRANG_MIENG: 8,
    CAT_ID_CA_PHE_GIAI_KHAT: 9,
    CAT_ID_CHAY: 10,
}

CATEGORY_NAMES = {
    CAT_ID_PHO_BUN: "Phở, Bún & Món nước",
    CAT_ID_COM_XOI: "Cơm & Xôi",
    CAT_ID_BANH_MI: "Bánh mì",
    CAT_ID_BANH_TRUYEN_THONG: "Bánh truyền thống & Món cuốn",
    CAT_ID_LAU_NUONG: "Lẩu & Nướng",
    CAT_ID_OC_LAI_RAI: "Ốc & Quán lai rai",
    CAT_ID_DO_AN_VAT: "Đồ ăn vặt",
    CAT_ID_CHE_TRANG_MIENG: "Chè & Tráng miệng",
    CAT_ID_CA_PHE_GIAI_KHAT: "Cà phê & Thức uống giải khát",
    CAT_ID_CHAY: "Ẩm thực Chay & Thực dưỡng",
}

# --- MA TRẬN ĐIỂM THEO NHIỆT ĐỘ (TEMPERATURE MATRIX) ---
SCORE_TEMPERATURE: Dict[str, Dict[int, int]] = {
    "freezing": {  # < 12°C: Rét đậm, rét hại
        CAT_ID_LAU_NUONG: 6,
        CAT_ID_PHO_BUN: 5,
        CAT_ID_COM_XOI: 3,
        CAT_ID_OC_LAI_RAI: 2,
        CAT_ID_DO_AN_VAT: 2,
        CAT_ID_BANH_MI: 1,
        CAT_ID_BANH_TRUYEN_THONG: 0,
        CAT_ID_CHAY: 0,
        CAT_ID_CA_PHE_GIAI_KHAT: -2,
        CAT_ID_CHE_TRANG_MIENG: -5,
    },
    "cold": {  # 12°C <= t < 19°C: Trời lạnh
        CAT_ID_LAU_NUONG: 4,
        CAT_ID_PHO_BUN: 4,
        CAT_ID_COM_XOI: 3,
        CAT_ID_OC_LAI_RAI: 2,
        CAT_ID_DO_AN_VAT: 2,
        CAT_ID_BANH_MI: 2,
        CAT_ID_BANH_TRUYEN_THONG: 1,
        CAT_ID_CHAY: 1,
        CAT_ID_CA_PHE_GIAI_KHAT: -1,
        CAT_ID_CHE_TRANG_MIENG: -3,
    },
    "cool": {  # 19°C <= t < 26°C: Mát mẻ, dễ chịu
        CAT_ID_PHO_BUN: 3,
        CAT_ID_COM_XOI: 3,
        CAT_ID_BANH_MI: 3,
        CAT_ID_BANH_TRUYEN_THONG: 3,
        CAT_ID_OC_LAI_RAI: 2,
        CAT_ID_DO_AN_VAT: 2,
        CAT_ID_LAU_NUONG: 2,
        CAT_ID_CA_PHE_GIAI_KHAT: 2,
        CAT_ID_CHAY: 2,
        CAT_ID_CHE_TRANG_MIENG: 1,
    },
    "warm": {  # 26°C <= t < 32°C: Ấm áp / Hơi oi
        CAT_ID_CA_PHE_GIAI_KHAT: 3,
        CAT_ID_CHE_TRANG_MIENG: 3,
        CAT_ID_BANH_TRUYEN_THONG: 3,
        CAT_ID_COM_XOI: 2,
        CAT_ID_BANH_MI: 2,
        CAT_ID_CHAY: 2,
        CAT_ID_PHO_BUN: 1,
        CAT_ID_DO_AN_VAT: 1,
        CAT_ID_OC_LAI_RAI: 1,
        CAT_ID_LAU_NUONG: -3,
    },
    "hot": {  # >= 32°C: Nắng nóng gắt
        CAT_ID_CA_PHE_GIAI_KHAT: 5,
        CAT_ID_CHE_TRANG_MIENG: 5,
        CAT_ID_BANH_TRUYEN_THONG: 3,
        CAT_ID_CHAY: 3,
        CAT_ID_COM_XOI: 1,
        CAT_ID_BANH_MI: 1,
        CAT_ID_PHO_BUN: 0,
        CAT_ID_DO_AN_VAT: 0,
        CAT_ID_OC_LAI_RAI: 0,
        CAT_ID_LAU_NUONG: -6,
    },
}

# --- MA TRẬN ĐIỂM THEO ĐỘ ẨM TƯƠNG ĐỐI (HUMIDITY MATRIX) ---
SCORE_HUMIDITY: Dict[str, Dict[int, int]] = {
    "dry": {  # < 55%: Hanh khô -> cần món nhiều nước, thanh mát, bù ẩm
        CAT_ID_CA_PHE_GIAI_KHAT: 2,
        CAT_ID_CHE_TRANG_MIENG: 2,
        CAT_ID_CHAY: 2,
        CAT_ID_PHO_BUN: 2,
        CAT_ID_BANH_TRUYEN_THONG: 1,
    },
    "comfort": {  # 55% <= h < 75%: Độ ẩm dễ chịu -> cân bằng mọi món
        CAT_ID_COM_XOI: 1,
        CAT_ID_BANH_MI: 1,
        CAT_ID_DO_AN_VAT: 1,
        CAT_ID_BANH_TRUYEN_THONG: 1,
    },
    "humid": {  # 75% <= h < 85%: Hơi ẩm
        CAT_ID_PHO_BUN: 1,
        CAT_ID_CHAY: 1,
        CAT_ID_BANH_TRUYEN_THONG: 1,
        CAT_ID_CA_PHE_GIAI_KHAT: 1,
    },
    "very_humid": {  # >= 85%: Nồm ẩm / Rất ẩm -> ưu tiên món nóng/khô ráo, giảm đồ quá lạnh/ngọt ngấy
        CAT_ID_PHO_BUN: 2,
        CAT_ID_LAU_NUONG: 2,
        CAT_ID_COM_XOI: 1,
        CAT_ID_OC_LAI_RAI: 1,
        CAT_ID_CHE_TRANG_MIENG: -2,
        CAT_ID_BANH_TRUYEN_THONG: -1,
    },
    "unknown": {},
}

# --- MA TRẬN ĐIỂM THEO KHUNG GIỜ ĂN UỐNG (HOUR SLOT MATRIX) ---
SCORE_HOUR: Dict[str, Dict[int, int]] = {
    "early_morning": {  # 5h - 6h: Sáng sớm
        CAT_ID_PHO_BUN: 4,
        CAT_ID_BANH_MI: 4,
        CAT_ID_COM_XOI: 3,
        CAT_ID_CA_PHE_GIAI_KHAT: 3,
        CAT_ID_BANH_TRUYEN_THONG: 1,
        CAT_ID_CHAY: 0,
        CAT_ID_CHE_TRANG_MIENG: -4,
        CAT_ID_DO_AN_VAT: -4,
        CAT_ID_OC_LAI_RAI: -6,
        CAT_ID_LAU_NUONG: -6,
    },
    "morning": {  # 7h - 9h: Bữa sáng chính
        CAT_ID_PHO_BUN: 5,
        CAT_ID_BANH_MI: 5,
        CAT_ID_COM_XOI: 4,
        CAT_ID_CA_PHE_GIAI_KHAT: 4,
        CAT_ID_BANH_TRUYEN_THONG: 2,
        CAT_ID_CHAY: 1,
        CAT_ID_CHE_TRANG_MIENG: -4,
        CAT_ID_DO_AN_VAT: -4,
        CAT_ID_OC_LAI_RAI: -6,
        CAT_ID_LAU_NUONG: -6,
    },
    "late_morning": {  # 10h: Chuyển tiếp trưa
        CAT_ID_BANH_MI: 3,
        CAT_ID_PHO_BUN: 3,
        CAT_ID_CA_PHE_GIAI_KHAT: 3,
        CAT_ID_COM_XOI: 2,
        CAT_ID_BANH_TRUYEN_THONG: 2,
        CAT_ID_CHAY: 2,
        CAT_ID_CHE_TRANG_MIENG: -2,
        CAT_ID_DO_AN_VAT: -1,
        CAT_ID_OC_LAI_RAI: -4,
        CAT_ID_LAU_NUONG: -4,
    },
    "lunch": {  # 11h - 13h: Bữa trưa chính
        CAT_ID_COM_XOI: 5,
        CAT_ID_CHAY: 4,
        CAT_ID_PHO_BUN: 3,
        CAT_ID_BANH_TRUYEN_THONG: 3,
        CAT_ID_BANH_MI: 2,
        CAT_ID_CA_PHE_GIAI_KHAT: 2,
        CAT_ID_CHE_TRANG_MIENG: 0,
        CAT_ID_DO_AN_VAT: -1,
        CAT_ID_LAU_NUONG: -2,
        CAT_ID_OC_LAI_RAI: -3,
    },
    "afternoon": {  # 14h - 17h: Bữa xế chiều, trà bánh
        CAT_ID_DO_AN_VAT: 5,
        CAT_ID_CHE_TRANG_MIENG: 5,
        CAT_ID_CA_PHE_GIAI_KHAT: 4,
        CAT_ID_BANH_TRUYEN_THONG: 3,
        CAT_ID_BANH_MI: 2,
        CAT_ID_PHO_BUN: -2,
        CAT_ID_CHAY: -2,
        CAT_ID_OC_LAI_RAI: -2,
        CAT_ID_COM_XOI: -4,
        CAT_ID_LAU_NUONG: -5,
    },
    "dinner": {  # 18h - 21h: Bữa tối chính, tụ tập
        CAT_ID_LAU_NUONG: 5,
        CAT_ID_OC_LAI_RAI: 5,
        CAT_ID_COM_XOI: 4,
        CAT_ID_BANH_TRUYEN_THONG: 3,
        CAT_ID_PHO_BUN: 2,
        CAT_ID_CHAY: 2,
        CAT_ID_DO_AN_VAT: 1,
        CAT_ID_CA_PHE_GIAI_KHAT: 1,
        CAT_ID_CHE_TRANG_MIENG: 1,
        CAT_ID_BANH_MI: 0,
    },
    "night": {  # 22h - 4h: Ăn khuya, nhậu đêm
        CAT_ID_OC_LAI_RAI: 5,
        CAT_ID_PHO_BUN: 4,
        CAT_ID_DO_AN_VAT: 4,
        CAT_ID_BANH_MI: 3,
        CAT_ID_LAU_NUONG: 2,
        CAT_ID_CA_PHE_GIAI_KHAT: -2,
        CAT_ID_COM_XOI: -3,
        CAT_ID_CHAY: -3,
        CAT_ID_CHE_TRANG_MIENG: -3,
        CAT_ID_BANH_TRUYEN_THONG: 0,
    },
}

# --- MA TRẬN ĐIỂM THEO MƯA (GIỮ SCORE_RAIN TƯƠNG THÍCH NGƯỢC + BỔ SUNG PHÂN TẦNG SCORE_RAIN_LEVEL) ---
SCORE_RAIN = {
    CAT_ID_LAU_NUONG: 3,
    CAT_ID_PHO_BUN: 3,
    CAT_ID_OC_LAI_RAI: 2,
    CAT_ID_DO_AN_VAT: 2,
    CAT_ID_COM_XOI: 1,
    CAT_ID_BANH_TRUYEN_THONG: -1,
    CAT_ID_BANH_MI: -1,
    CAT_ID_CA_PHE_GIAI_KHAT: -2,
    CAT_ID_CHE_TRANG_MIENG: -2,
}

SCORE_RAIN_LEVEL: Dict[str, Dict[int, int]] = {
    "none": {},
    "drizzle": {  # Mưa phùn / mưa bụi (0.1 - 1.5mm hoặc WMO 51-57)
        CAT_ID_PHO_BUN: 2,
        CAT_ID_LAU_NUONG: 1,
        CAT_ID_OC_LAI_RAI: 1,
        CAT_ID_DO_AN_VAT: 1,
        CAT_ID_CA_PHE_GIAI_KHAT: 1,
        CAT_ID_CHE_TRANG_MIENG: -1,
    },
    "moderate_rain": {  # Mưa vừa (1.5 - 7.5mm hoặc WMO 61, 63, 80, 81)
        CAT_ID_LAU_NUONG: 3,
        CAT_ID_PHO_BUN: 3,
        CAT_ID_OC_LAI_RAI: 2,
        CAT_ID_DO_AN_VAT: 2,
        CAT_ID_COM_XOI: 1,
        CAT_ID_BANH_TRUYEN_THONG: -1,
        CAT_ID_BANH_MI: -1,
        CAT_ID_CA_PHE_GIAI_KHAT: -2,
        CAT_ID_CHE_TRANG_MIENG: -2,
    },
    "heavy_rain": {  # Mưa to / giông bão (> 7.5mm hoặc WMO 65-67, 82, 95-99)
        CAT_ID_LAU_NUONG: 4,
        CAT_ID_PHO_BUN: 4,
        CAT_ID_COM_XOI: 2,
        CAT_ID_OC_LAI_RAI: 2,
        CAT_ID_BANH_MI: 1,
        CAT_ID_DO_AN_VAT: -1,
        CAT_ID_BANH_TRUYEN_THONG: -2,
        CAT_ID_CA_PHE_GIAI_KHAT: -3,
        CAT_ID_CHE_TRANG_MIENG: -3,
    },
}

# --- MA TRẬN ĐIỂM TỔ HỢP KHÍ HẬU ĐẶC TRƯNG (COMPOUND WEATHER MATRIX) ---
SCORE_COMPOUND: Dict[str, Dict[int, int]] = {
    "cold_rainy": {  # Lạnh/Rét + Mưa vừa/Mưa to
        CAT_ID_LAU_NUONG: 3,
        CAT_ID_PHO_BUN: 3,
        CAT_ID_COM_XOI: 2,
        CAT_ID_OC_LAI_RAI: 2,
        CAT_ID_CHE_TRANG_MIENG: -3,
        CAT_ID_CA_PHE_GIAI_KHAT: -2,
    },
    "cold_humid": {  # Rét ẩm / Lạnh kèm độ ẩm cao hoặc mưa phùn
        CAT_ID_LAU_NUONG: 3,
        CAT_ID_PHO_BUN: 3,
        CAT_ID_OC_LAI_RAI: 2,
        CAT_ID_COM_XOI: 1,
        CAT_ID_CHE_TRANG_MIENG: -2,
    },
    "damp_nom": {  # Trời nồm ẩm đặc trưng miền Bắc (19-26°C, ẩm >= 85%)
        CAT_ID_PHO_BUN: 3,
        CAT_ID_LAU_NUONG: 2,
        CAT_ID_COM_XOI: 2,
        CAT_ID_OC_LAI_RAI: 1,
        CAT_ID_CHE_TRANG_MIENG: -2,
        CAT_ID_BANH_TRUYEN_THONG: -1,
    },
    "hot_humid": {  # Nắng nóng oi bức (nóng/ấm + ẩm >= 75%) -> ưu tiên thanh đạm, giải nhiệt, tránh dầu mỡ
        CAT_ID_CA_PHE_GIAI_KHAT: 3,
        CAT_ID_CHE_TRANG_MIENG: 3,
        CAT_ID_CHAY: 2,
        CAT_ID_BANH_TRUYEN_THONG: 2,
        CAT_ID_LAU_NUONG: -3,
    },
    "hot_dry": {  # Nắng nóng hanh khô (nóng/ấm + ẩm < 55%) -> ưu tiên đồ uống giải khát, chè, món nước nhẹ
        CAT_ID_CA_PHE_GIAI_KHAT: 3,
        CAT_ID_CHE_TRANG_MIENG: 3,
        CAT_ID_CHAY: 2,
        CAT_ID_PHO_BUN: 1,
        CAT_ID_LAU_NUONG: -2,
    },
    "cold_dry": {  # Trời lạnh hanh khô (lạnh/rét + ẩm < 55%) -> món nước nóng, lẩu nướng, đồ ấm
        CAT_ID_PHO_BUN: 3,
        CAT_ID_LAU_NUONG: 2,
        CAT_ID_COM_XOI: 1,
        CAT_ID_CA_PHE_GIAI_KHAT: 1,
    },
    "pleasant_dry": {  # Mát mẻ khô ráo dễ chịu (19-26°C, ẩm < 75%, không mưa)
        CAT_ID_BANH_MI: 2,
        CAT_ID_DO_AN_VAT: 2,
        CAT_ID_BANH_TRUYEN_THONG: 2,
        CAT_ID_COM_XOI: 1,
        CAT_ID_CHAY: 1,
    },
    "normal": {},
}

# --- MA TRẬN ĐIỂM THEO MÙA ---
SCORE_SEASON: Dict[str, Dict[int, int]] = {
    "winter": {
        CAT_ID_LAU_NUONG: 1,
        CAT_ID_PHO_BUN: 1,
    },
    "summer": {
        CAT_ID_CA_PHE_GIAI_KHAT: 1,
        CAT_ID_CHE_TRANG_MIENG: 1,
        CAT_ID_BANH_TRUYEN_THONG: 1,
    },
    "autumn": {
        CAT_ID_CA_PHE_GIAI_KHAT: 1,
        CAT_ID_PHO_BUN: 1,
        CAT_ID_BANH_MI: 1,
    },
    "spring": {
        CAT_ID_COM_XOI: 1,
        CAT_ID_CHAY: 1,
    },
}

# Bảng ánh xạ mã thời tiết WMO (0..99) và OpenWeatherMap (200..899) sang mức mưa
_WMO_RAIN_LEVEL_MAP: Dict[int, str] = {
    0: "none",
    1: "none",
    2: "none",
    3: "none",
    45: "none",
    48: "none",
    51: "drizzle",
    53: "drizzle",
    55: "drizzle",
    56: "drizzle",
    57: "drizzle",
    61: "moderate_rain",
    63: "moderate_rain",
    80: "moderate_rain",
    81: "moderate_rain",
    65: "heavy_rain",
    66: "heavy_rain",
    67: "heavy_rain",
    82: "heavy_rain",
    95: "heavy_rain",
    96: "heavy_rain",
    99: "heavy_rain",
}

_RAIN_RANK = {"none": 0, "drizzle": 1, "moderate_rain": 2, "heavy_rain": 3}
_COND_SANITIZE_RE = re.compile(r"[^a-z0-9à-ỹ\s_]", re.IGNORECASE)


def _safe_float(
    val: Any,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
) -> Optional[float]:
    """Chuyển đổi giá trị sang float an toàn, loại bỏ NaN/Inf/sai kiểu và kiểm tra miền hợp lệ."""
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    if min_val is not None and f < min_val:
        return None
    if max_val is not None and f > max_val:
        return None
    return f


def _sanitize_condition(condition: Optional[Any]) -> str:
    """Làm sạch chuỗi condition để tránh ký tự đặc biệt/injection khi so khớp từ khóa."""
    if not isinstance(condition, str):
        return ""
    cleaned = _COND_SANITIZE_RE.sub(" ", condition[:100]).lower()
    return " ".join(cleaned.split())


def get_temperature_bucket(temperature: Optional[float]) -> str:
    """Xác định nhóm nhiệt độ (5 mức chuẩn hóa theo khoảng nửa mở)."""
    t = _safe_float(temperature, -50.0, 60.0)
    if t is None:
        return "cool"
    if t < 12.0:
        return "freezing"
    if t < 19.0:
        return "cold"
    if t < 26.0:
        return "cool"
    if t < 32.0:
        return "warm"
    return "hot"


def get_humidity_bucket(humidity: Optional[float]) -> str:
    """Xác định nhóm độ ẩm tương đối (4 mức cho khí hậu Việt Nam / miền Bắc)."""
    h = _safe_float(humidity, 0.0, 100.0)
    if h is None:
        return "unknown"
    if h < 55.0:
        return "dry"
    if h < 75.0:
        return "comfort"
    if h < 85.0:
        return "humid"
    return "very_humid"


def get_hour_slot(hour: Optional[int]) -> str:
    """Xác định khung giờ ăn uống theo tập quán sinh hoạt Việt Nam."""
    h_float = _safe_float(hour)
    if h_float is None:
        return "lunch"
    h = int(h_float) % 24
    if 5 <= h <= 6:
        return "early_morning"
    if 7 <= h <= 9:
        return "morning"
    if h == 10:
        return "late_morning"
    if 11 <= h <= 13:
        return "lunch"
    if 14 <= h <= 17:
        return "afternoon"
    if 18 <= h <= 21:
        return "dinner"
    return "night"


def _rain_level_from_weather_code(weather_code: Optional[Any]) -> str:
    """Ánh xạ mã WMO (0..99) hoặc OpenWeatherMap (200..899) sang 4 mức mưa."""
    if weather_code is None or isinstance(weather_code, bool):
        return "none"
    try:
        code = int(weather_code)
    except (TypeError, ValueError):
        return "none"

    if code in _WMO_RAIN_LEVEL_MAP:
        return _WMO_RAIN_LEVEL_MAP[code]

    # Hỗ trợ thêm mã OpenWeatherMap (2xx giông, 3xx mưa phùn, 5xx mưa)
    if 200 <= code < 300:
        return "heavy_rain"
    if 300 <= code < 400:
        return "drizzle"
    if code in (500, 501, 520):
        return "moderate_rain"
    if 502 <= code < 600:
        return "heavy_rain"
    return "none"


def _rain_level_from_condition(condition: Optional[Any]) -> str:
    """Nhận diện mức độ mưa từ chuỗi mô tả / condition đã làm sạch."""
    cond = _sanitize_condition(condition)
    if not cond:
        return "none"
    if any(w in cond for w in ("heavy rain", "heavy_rain", "thunder", "storm", "mưa to", "mưa lớn", "giông", "bão")):
        return "heavy_rain"
    if any(w in cond for w in ("moderate rain", "moderate_rain", "slight rain", "slight_rain", "mưa vừa", "mưa rào", "shower")):
        return "moderate_rain"
    if any(w in cond for w in ("drizzle", "phùn", "mưa bụi", "mưa nhỏ")):
        return "drizzle"
    if any(w in cond for w in ("rain", "mưa")):
        return "moderate_rain"
    return "none"


def get_rain_level(
    precipitation: Optional[float],
    condition: Optional[str] = None,
    weather_code: Optional[int] = None,
) -> str:
    """Phân tầng cường độ mưa 4 mức: none, drizzle, moderate_rain, heavy_rain."""
    precip = _safe_float(precipitation, 0.0, 500.0)
    level_precip = "none"
    if precip is not None:
        if precip > 7.5:
            level_precip = "heavy_rain"
        elif precip > 1.5:
            level_precip = "moderate_rain"
        elif precip > 0.1:
            level_precip = "drizzle"

    level_code = _rain_level_from_weather_code(weather_code)
    level_cond = _rain_level_from_condition(condition)

    return max(
        (level_precip, level_code, level_cond),
        key=lambda lv: _RAIN_RANK[lv],
    )


def is_rainy_condition(
    precipitation: Optional[float],
    condition: Optional[str],
    weather_code: Optional[int] = None,
) -> bool:
    """Kiểm tra điều kiện thời tiết có mưa hay ẩm ướt đáng kể (tương thích ngược)."""
    return get_rain_level(precipitation, condition, weather_code) != "none"


def classify_compound_weather(
    t_bucket: str,
    h_bucket: str,
    rain_level: str,
) -> str:
    """Xác định 1 trạng thái tổ hợp khí hậu đặc trưng nhất theo thứ tự ưu tiên rõ ràng."""
    if t_bucket in ("freezing", "cold") and rain_level in ("moderate_rain", "heavy_rain"):
        return "cold_rainy"
    if t_bucket in ("freezing", "cold") and (
        h_bucket in ("humid", "very_humid") or rain_level == "drizzle"
    ):
        return "cold_humid"
    if t_bucket == "cool" and h_bucket == "very_humid" and rain_level in ("none", "drizzle"):
        return "damp_nom"
    if t_bucket in ("warm", "hot") and h_bucket in ("humid", "very_humid") and rain_level == "none":
        return "hot_humid"
    if t_bucket in ("warm", "hot") and h_bucket == "dry" and rain_level == "none":
        return "hot_dry"
    if t_bucket in ("freezing", "cold") and h_bucket == "dry" and rain_level == "none":
        return "cold_dry"
    if t_bucket == "cool" and h_bucket in ("dry", "comfort") and rain_level == "none":
        return "pleasant_dry"
    return "normal"


def describe_weather_context(
    temperature: Optional[float] = None,
    humidity: Optional[float] = None,
    precipitation: Optional[float] = None,
    condition: Optional[str] = None,
    weather_code: Optional[int] = None,
) -> str:
    """Sinh mô tả ngữ cảnh thời tiết tiếng Việt rõ ràng dựa trên nhiệt độ, độ ẩm và cường độ mưa."""
    t_val = _safe_float(temperature, -50.0, 60.0)
    h_val = _safe_float(humidity, 0.0, 100.0)
    t_bucket = get_temperature_bucket(t_val)
    h_bucket = get_humidity_bucket(h_val)
    rain_level = get_rain_level(precipitation, condition, weather_code)
    compound = classify_compound_weather(t_bucket, h_bucket, rain_level)

    compound_labels = {
        "cold_rainy": "Trời lạnh có mưa",
        "cold_humid": "Trời rét ẩm",
        "damp_nom": "Trời nồm ẩm",
        "hot_humid": "Nắng nóng oi bức",
        "hot_dry": "Nắng nóng hanh khô",
        "cold_dry": "Trời lạnh hanh khô",
        "pleasant_dry": "Mát mẻ khô ráo",
    }

    if compound in compound_labels:
        base_label = compound_labels[compound]
    elif rain_level == "heavy_rain":
        base_label = "Trời mưa to gió lớn"
    elif rain_level == "moderate_rain":
        base_label = "Trời mưa rào ẩm ướt"
    elif rain_level == "drizzle":
        base_label = "Trời mưa phùn ẩm ướt"
    elif t_bucket == "freezing":
        base_label = "Trời rét đậm"
    elif t_bucket == "cold":
        base_label = "Trời se lạnh"
    elif t_bucket == "hot":
        base_label = "Trời nắng nóng"
    elif t_bucket == "warm":
        base_label = "Trời ấm áp"
    else:
        base_label = "Mát mẻ dễ chịu"

    details: List[str] = []
    if t_val is not None:
        details.append(f"{int(round(t_val))}°C")
    if h_val is not None:
        details.append(f"độ ẩm {int(round(h_val))}%")

    if details:
        return f"{base_label} ({', '.join(details)})"
    return base_label


def get_weather_category_cache_key(
    temperature: Optional[float],
    hour: Optional[int],
    precipitation: Optional[float] = 0.0,
    condition: Optional[str] = None,
    season: Optional[str] = None,
    humidity: Optional[float] = None,
    weather_code: Optional[int] = None,
) -> Tuple[str, str, str, str, str, str]:
    """Tạo cache key gom nhóm theo bucket đa chiều tối ưu hóa cho Memoization (96,000 mẫu)."""
    t_bucket = get_temperature_bucket(temperature)
    h_slot = get_hour_slot(hour)
    h_bucket = get_humidity_bucket(humidity)
    rain_level = get_rain_level(precipitation, condition, weather_code)

    cond_key = "normal"
    cond_clean = _sanitize_condition(condition)
    if cond_clean:
        if "fog" in cond_clean or "sương" in cond_clean:
            cond_key = "fog"
        elif "cloud" in cond_clean or "u ám" in cond_clean:
            cond_key = "cloudy"

    s_key = str(season).lower().strip() if isinstance(season, str) and season.strip() else "unknown"
    return (t_bucket, h_slot, h_bucket, rain_level, cond_key, s_key)


def classify_food_categories(
    temperature: Optional[float],
    hour: Optional[int],
    precipitation: Optional[float] = 0.0,
    condition: Optional[str] = None,
    season: Optional[str] = None,
    humidity: Optional[float] = None,
    weather_code: Optional[int] = None,
) -> List[int]:
    """Tính toán và trả về danh sách 2–4 ID thể loại món ăn phù hợp nhất với điều kiện thời tiết đa chiều."""
    scores: Dict[int, int] = {cid: 0 for cid in ALL_CATEGORY_IDS}

    # 1. Điểm theo Nhiệt độ
    t_bucket = get_temperature_bucket(temperature)
    for cid, pts in SCORE_TEMPERATURE.get(t_bucket, {}).items():
        scores[cid] += pts

    # 2. Điểm theo Độ ẩm tương đối
    h_bucket = get_humidity_bucket(humidity)
    for cid, pts in SCORE_HUMIDITY.get(h_bucket, {}).items():
        scores[cid] += pts

    # 3. Điểm theo Khung giờ
    h_slot = get_hour_slot(hour)
    for cid, pts in SCORE_HOUR.get(h_slot, {}).items():
        scores[cid] += pts

    # 4. Điểm theo Cường độ mưa (4 mức: none / drizzle / moderate_rain / heavy_rain)
    rain_level = get_rain_level(precipitation, condition, weather_code)
    for cid, pts in SCORE_RAIN_LEVEL.get(rain_level, {}).items():
        scores[cid] += pts

    # 5. Điểm theo Tổ hợp khí hậu đặc trưng (Nhiệt độ × Độ ẩm × Mưa)
    compound = classify_compound_weather(t_bucket, h_bucket, rain_level)
    for cid, pts in SCORE_COMPOUND.get(compound, {}).items():
        scores[cid] += pts

    # 6. Điểm theo sương mù
    cond_clean = _sanitize_condition(condition)
    if cond_clean and ("fog" in cond_clean or "sương" in cond_clean):
        scores[CAT_ID_PHO_BUN] += 1
        scores[CAT_ID_LAU_NUONG] += 1
        scores[CAT_ID_CA_PHE_GIAI_KHAT] += 1

    # 7. Điểm theo Mùa
    if isinstance(season, str) and season.strip():
        s_norm = season.lower().strip()
        for cid, pts in SCORE_SEASON.get(s_norm, {}).items():
            scores[cid] += pts

    # Sắp xếp các categories theo:
    # 1. Điểm giảm dần (-scores[cid])
    # 2. Thứ tự hiển thị ưu tiên chuẩn trong UI (CATEGORY_DISPLAY_ORDER[cid])
    ranked = sorted(
        ALL_CATEGORY_IDS,
        key=lambda cid: (-scores[cid], CATEGORY_DISPLAY_ORDER.get(cid, 99)),
    )

    # Chọn số lượng danh mục (2–4 danh mục), mặc định chọn 3
    top_0_score = scores[ranked[0]]
    top_2_score = scores[ranked[2]]
    top_3_score = scores[ranked[3]] if len(ranked) > 3 else -999

    # Nếu 2 món đầu tiên quá vượt trội so với món thứ 3 (chênh >= 5 điểm)
    if top_0_score - top_2_score >= 5 and (scores[ranked[1]] - top_2_score >= 3):
        n = 2
    # Nếu món thứ 4 có điểm rất sát với món thứ 3 (chênh <= 1 điểm) và không quá âm
    elif top_3_score >= top_2_score - 1 and top_3_score > 0:
        n = 4
    else:
        n = 3

    return ranked[:n]


# Ánh xạ 10 thể loại món ăn (Category ID 1..10) với 15 mã nhãn số `weather.label` (0..14)
# Quy ước mã số `weather.label`:
#   0: heavy_rain_storm | 1: cold_rainy     | 2: warm_rainy    | 3: cold_drizzle  | 4: humid_drizzle
#   5: freezing_cold    | 6: cold_dry       | 7: cold_humid    | 8: cool_pleasant | 9: cool_humid
#  10: warm_pleasant    | 11: warm_humid    | 12: hot_sunny    | 13: hot_humid    | 14: extreme_heat
CATEGORY_WEATHER_LABELS: Dict[int, List[int]] = {
    # [1] Phở, Bún & Món nước: Hợp trời lạnh, mưa, nồm ẩm và mát mẻ
    CAT_ID_PHO_BUN: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    # [2] Cơm & Xôi: Món ăn chắc bụng quanh năm (trừ nắng nóng gay gắt)
    CAT_ID_COM_XOI: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    # [3] Bánh mì: Tiện lợi, nóng giòn khi lạnh/mưa/mát/ấm
    CAT_ID_BANH_MI: [0, 1, 2, 6, 8, 10],
    # [4] Đồ ăn vặt: Hợp mưa phùn, se lạnh hoặc nắng nhẹ
    CAT_ID_DO_AN_VAT: [3, 8, 10, 12],
    # [5] Cà phê & Thức uống giải khát: Đặc biệt hợp nắng nóng, oi bức, mát/ấm
    CAT_ID_CA_PHE_GIAI_KHAT: [4, 6, 8, 9, 10, 11, 12, 13, 14],
    # [6] Lẩu & Nướng: Lý tưởng khi trời rét, lạnh ẩm hoặc mưa
    CAT_ID_LAU_NUONG: [0, 1, 2, 3, 5, 6, 7],
    # [7] Bánh truyền thống & Món cuốn: Thanh nhẹ, hợp nồm ẩm, mát, ấm, nắng nóng
    CAT_ID_BANH_TRUYEN_THONG: [4, 8, 9, 10, 11, 12, 13, 14],
    # [8] Ốc & Quán lai rai: Hợp trời rét, lạnh ẩm hoặc mưa rào buổi tối
    CAT_ID_OC_LAI_RAI: [2, 5, 7],
    # [9] Chè & Tráng miệng: Giải nhiệt trời ấm/nóng/oi bức
    CAT_ID_CHE_TRANG_MIENG: [10, 11, 12, 13, 14],
    # [10] Ẩm thực Chay & Thực dưỡng: Thanh đạm, hợp trời mát, ấm và nắng nóng
    CAT_ID_CHAY: [8, 9, 10, 11, 12, 13, 14],
}


def get_category_ids_for_weather_label(weather_label: Optional[int]) -> List[int]:
    """Trả về danh sách ID thể loại món ăn phù hợp với mã nhãn số `weather.label` (0..14)."""
    if weather_label is None or isinstance(weather_label, bool):
        return []
    try:
        lbl = int(weather_label)
    except (TypeError, ValueError):
        return []
    matched = [
        cid for cid, labels in CATEGORY_WEATHER_LABELS.items()
        if lbl in labels
    ]
    return sorted(matched, key=lambda cid: CATEGORY_DISPLAY_ORDER.get(cid, 99))
