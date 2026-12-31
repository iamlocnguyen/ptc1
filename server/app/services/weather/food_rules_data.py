"""Bảng hằng số và ma trận trọng số cho Rule Engine gợi ý món ăn theo thời tiết."""
import re
from typing import Dict, List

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
    "dry": {
        CAT_ID_CA_PHE_GIAI_KHAT: 2,
        CAT_ID_CHE_TRANG_MIENG: 2,
        CAT_ID_CHAY: 2,
        CAT_ID_PHO_BUN: 2,
        CAT_ID_BANH_TRUYEN_THONG: 1,
    },
    "comfort": {
        CAT_ID_COM_XOI: 1,
        CAT_ID_BANH_MI: 1,
        CAT_ID_DO_AN_VAT: 1,
        CAT_ID_BANH_TRUYEN_THONG: 1,
    },
    "humid": {
        CAT_ID_PHO_BUN: 1,
        CAT_ID_CHAY: 1,
        CAT_ID_BANH_TRUYEN_THONG: 1,
        CAT_ID_CA_PHE_GIAI_KHAT: 1,
    },
    "very_humid": {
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
    "early_morning": {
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
    "morning": {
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
    "late_morning": {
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
    "lunch": {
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
    "afternoon": {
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
    "dinner": {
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
    "night": {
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

# --- MA TRẬN ĐIỂM THEO MƯA ---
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
    "drizzle": {
        CAT_ID_PHO_BUN: 2,
        CAT_ID_LAU_NUONG: 1,
        CAT_ID_OC_LAI_RAI: 1,
        CAT_ID_DO_AN_VAT: 1,
        CAT_ID_CA_PHE_GIAI_KHAT: 1,
        CAT_ID_CHE_TRANG_MIENG: -1,
    },
    "moderate_rain": {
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
    "heavy_rain": {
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

# --- MA TRẬN ĐIỂM TỔ HỢP KHÍ HẬU ĐẶC TRƯNG ---
SCORE_COMPOUND: Dict[str, Dict[int, int]] = {
    "cold_rainy": {
        CAT_ID_LAU_NUONG: 3,
        CAT_ID_PHO_BUN: 3,
        CAT_ID_COM_XOI: 2,
        CAT_ID_OC_LAI_RAI: 2,
        CAT_ID_CHE_TRANG_MIENG: -3,
        CAT_ID_CA_PHE_GIAI_KHAT: -2,
    },
    "cold_humid": {
        CAT_ID_LAU_NUONG: 3,
        CAT_ID_PHO_BUN: 3,
        CAT_ID_OC_LAI_RAI: 2,
        CAT_ID_COM_XOI: 1,
        CAT_ID_CHE_TRANG_MIENG: -2,
    },
    "damp_nom": {
        CAT_ID_PHO_BUN: 3,
        CAT_ID_LAU_NUONG: 2,
        CAT_ID_COM_XOI: 2,
        CAT_ID_OC_LAI_RAI: 1,
        CAT_ID_CHE_TRANG_MIENG: -2,
        CAT_ID_BANH_TRUYEN_THONG: -1,
    },
    "hot_humid": {
        CAT_ID_CA_PHE_GIAI_KHAT: 3,
        CAT_ID_CHE_TRANG_MIENG: 3,
        CAT_ID_CHAY: 2,
        CAT_ID_BANH_TRUYEN_THONG: 2,
        CAT_ID_LAU_NUONG: -3,
    },
    "hot_dry": {
        CAT_ID_CA_PHE_GIAI_KHAT: 3,
        CAT_ID_CHE_TRANG_MIENG: 3,
        CAT_ID_CHAY: 2,
        CAT_ID_PHO_BUN: 1,
        CAT_ID_LAU_NUONG: -2,
    },
    "cold_dry": {
        CAT_ID_PHO_BUN: 3,
        CAT_ID_LAU_NUONG: 2,
        CAT_ID_COM_XOI: 1,
        CAT_ID_CA_PHE_GIAI_KHAT: 1,
    },
    "pleasant_dry": {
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

# Bảng ánh xạ mã thời tiết WMO (0..99) sang mức mưa
WMO_RAIN_LEVEL_MAP: Dict[int, str] = {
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

RAIN_RANK: Dict[str, int] = {"none": 0, "drizzle": 1, "moderate_rain": 2, "heavy_rain": 3}
COND_SANITIZE_RE = re.compile(r"[^a-z0-9à-ỹ\s_]", re.IGNORECASE)

# Ánh xạ 10 thể loại món ăn (Category ID 1..10) với 15 mã nhãn số `weather.label` (0..14)
CATEGORY_WEATHER_LABELS: Dict[int, List[int]] = {
    CAT_ID_PHO_BUN: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    CAT_ID_COM_XOI: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    CAT_ID_BANH_MI: [0, 1, 2, 6, 8, 10],
    CAT_ID_DO_AN_VAT: [3, 8, 10, 12],
    CAT_ID_CA_PHE_GIAI_KHAT: [4, 6, 8, 9, 10, 11, 12, 13, 14],
    CAT_ID_LAU_NUONG: [0, 1, 2, 3, 5, 6, 7],
    CAT_ID_BANH_TRUYEN_THONG: [4, 8, 9, 10, 11, 12, 13, 14],
    CAT_ID_OC_LAI_RAI: [2, 5, 7],
    CAT_ID_CHE_TRANG_MIENG: [10, 11, 12, 13, 14],
    CAT_ID_CHAY: [8, 9, 10, 11, 12, 13, 14],
}
