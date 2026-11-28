"""Hằng số cấu hình khung giờ ăn, nhóm dị ứng và thông báo cho thuật toán gợi ý món ăn (CARS)."""

# 1. HẰNG SỐ NGUỒN SỰ THẬT DUY NHẤT CHO BỮA ĂN
# (key, match_code, name, time_range_str, start_min, end_min, ratio, fallback_cal)
MEAL_PERIOD_CONFIG = [
    ("breakfast",   "breakfast", "Bữa sáng",        "06:00 - 10:00",  6 * 60,       10 * 60,     0.25, 450),
    ("lunch",       "lunch",     "Bữa trưa",        "10:00 - 14:00", 10 * 60,       14 * 60,     0.35, 650),
    ("snack",       "snack",     "Bữa xế",          "14:00 - 17:00", 14 * 60,       17 * 60,     0.10, 250),
    ("dinner",      "dinner",    "Bữa tối",         "17:00 - 21:30", 17 * 60,       21 * 60 + 30,0.30, 600),
    ("late_dinner", "dinner",    "Bữa tối muộn",    "21:30 - 23:00", 21 * 60 + 30,  23 * 60,     0.25, 500),
    ("late_night",  "snack",     "Bữa đêm",         "23:00 - 06:00", 23 * 60,       6 * 60,      0.10, 250),
]

VALID_ALLERGENS = {
    "Hải sản", "Động vật có vỏ", "Tôm", "Cua đồng", "Mực", "Cá", "Ốc",
    "Nước mắm", "Mắm tôm", "Sữa", "Sữa bò", "Bơ (sữa)", "Bơ", "Phô mai",
    "Gluten", "Bột mì", "Trứng", "Đậu phộng", "Đậu nành", "Các loại hạt",
    "Vừng", "Mè (vừng)", "Mì chính", "Bột ngọt (mì chính)",
    "Thịt bò", "Nấm", "Trái cây", "Đường mía", "Tôm, cua, ốc",
}

# Ánh xạ các nhãn dị ứng thân thiện trên UI Mobile (OnboardingSurveyDialog / AppStrings)
# về đúng nhóm/nhãn chuẩn của bộ lọc CARS để không rơi vào unverified hoặc bỏ lọt Lớp 2/Lớp 3.
ALLERGEN_ALIASES = {
    "Sữa bò": "Sữa",
    "Bột mì": "Gluten",
    "Tôm, cua, ốc": "Động vật có vỏ",
    "Bơ": "Bơ (sữa)",
    "Mè (vừng)": "Vừng",
    "Bột ngọt (mì chính)": "Mì chính",
}

ALLERGEN_GROUPS = {
    "Hải sản": ["Tôm", "Cua đồng", "Mực", "Cá", "Ốc", "Nước mắm", "Mắm tôm"],
    "Động vật có vỏ": ["Tôm", "Cua đồng", "Ốc", "Mực", "Mắm tôm"],
    "Sữa": ["Sữa", "Sữa bò", "Bơ (sữa)", "Phô mai"],
}

NAME_ALLERGEN_REGEX = {
    "Tôm": r"\btôm\b",
    "Cua đồng": r"\b(cua|riêu)\b",
    "Mực": r"\bmực\b",
    "Ốc": r"\bốc\b",
    "Cá": r"\bcá\b",
    "Mắm tôm": r"\bmắm tôm\b",
    "Nước mắm": r"\bnước mắm\b",
    # Dùng negative lookahead (?!\s*đậu) để không chặn nhầm sữa đậu nành khi user chỉ dị ứng Sữa bò,
    # đồng thời bắt cả trà sữa và kem cheese vốn có nền sữa bò/kem sữa.
    "Sữa": r"\b(sữa(?!\s*đậu)|trà sữa|kem cheese)\b",
    "Phô mai": r"\b(phô mai|kem cheese)\b",
    "Bơ (sữa)": r"\bbơ\s+sữa\b",
    "Trứng": r"\btrứng\b",
    "Đậu phộng": r"\b(đậu phộng|lạc)\b",
    "Đậu nành": r"\b(đậu nành|đậu phụ|đậu hũ|tàu hũ|tahu)\b",
}

DISCLAIMER_TEXT = (
    "Thông tin dị ứng và thành phần dinh dưỡng được tổng hợp tự động và chỉ mang tính chất tham khảo. "
    "Vui lòng xác nhận trực tiếp với nhà hàng trước khi sử dụng nếu bạn có tiền sử dị ứng nghiêm trọng."
)
