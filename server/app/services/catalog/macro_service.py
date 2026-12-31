from typing import Dict, Iterable, Optional, Tuple


# Hồ sơ tỷ lệ năng lượng (Protein%, Carbs%, Fat%, trọng số đóng góp) theo 10 nhóm nguyên liệu F&B
# (1: Hải sản, 2: Thịt gia súc, 3: Thịt gia cầm, 4: Rau củ & Nấm, 5: Sữa & Chế phẩm,
#  6: Trứng, 7: Đậu & Các loại hạt, 8: Tinh bột & Ngũ cốc, 9: Gia vị & Nước xốt, 10: Trái cây & Đồ uống)
INGREDIENT_GROUP_MACRO_PROFILE: Dict[int, Tuple[float, float, float, float]] = {
    1: (0.72, 0.06, 0.22, 1.2),  # Hải sản
    2: (0.48, 0.04, 0.48, 1.3),  # Thịt gia súc
    3: (0.64, 0.04, 0.32, 1.2),  # Thịt gia cầm
    4: (0.22, 0.68, 0.10, 0.6),  # Rau củ & Nấm
    5: (0.24, 0.36, 0.40, 0.9),  # Sữa & Chế phẩm
    6: (0.35, 0.05, 0.60, 0.9),  # Trứng
    7: (0.30, 0.35, 0.35, 1.0),  # Đậu & Các loại hạt
    8: (0.12, 0.80, 0.08, 1.3),  # Tinh bột & Ngũ cốc
    9: (0.05, 0.45, 0.50, 0.35), # Gia vị & Nước xốt
    10: (0.05, 0.90, 0.05, 1.0), # Trái cây & Đồ uống
}

# Hồ sơ dự phòng theo 10 nhóm danh mục món ăn khi món chưa gắn nguyên liệu vào bảng dish_ingredients
CATEGORY_MACRO_PROFILE: Dict[int, Tuple[float, float, float]] = {
    1: (0.28, 0.52, 0.20),  # Phở, Bún & Món nước
    2: (0.24, 0.54, 0.22),  # Cơm & Xôi
    3: (0.22, 0.52, 0.26),  # Bánh mì
    4: (0.14, 0.52, 0.34),  # Đồ ăn vặt
    5: (0.08, 0.74, 0.18),  # Cà phê & Thức uống giải khát
    6: (0.40, 0.22, 0.38),  # Lẩu & Nướng
    7: (0.24, 0.52, 0.24),  # Bánh truyền thống & Món cuốn
    8: (0.44, 0.20, 0.36),  # Ốc & Quán lai rai
    9: (0.08, 0.76, 0.16),  # Chè & Tráng miệng
    10: (0.22, 0.58, 0.20), # Ẩm thực Chay & Thực dưỡng
}


def estimate_dish_macros(
    calories: Optional[int],
    ingredient_group_ids: Optional[Iterable[Optional[int]]] = None,
    category_id: Optional[int] = None,
) -> Optional[dict]:
    """
    Ước tính thành phần dinh dưỡng đa lượng (Protein / Carbs / Fat) theo hệ số Atwater (P=4, C=4, F=9 kcal/g).
    Ưu tiên tính từ phân bố nhóm nguyên liệu thật (`ingredient_groups`), dự phòng theo `category_id`.
    Trả về None nếu món ăn không có calo hợp lệ (> 0).
    """
    if calories is None or calories <= 0:
        return None

    valid_groups = [
        gid for gid in (ingredient_group_ids or [])
        if isinstance(gid, int) and gid in INGREDIENT_GROUP_MACRO_PROFILE
    ]

    if valid_groups:
        sum_p = sum_c = sum_f = total_w = 0.0
        for gid in valid_groups:
            p, c, f, w = INGREDIENT_GROUP_MACRO_PROFILE[gid]
            sum_p += p * w
            sum_c += c * w
            sum_f += f * w
            total_w += w
        p_ratio = sum_p / total_w
        c_ratio = sum_c / total_w
        f_ratio = sum_f / total_w
        source = "ingredients"
    elif category_id in CATEGORY_MACRO_PROFILE:
        p_ratio, c_ratio, f_ratio = CATEGORY_MACRO_PROFILE[category_id]
        source = "category_profile"
    else:
        return None

    # Chuẩn hóa tỷ lệ % sao cho tổng = 100
    protein_pct = round(p_ratio * 100)
    carbs_pct = round(c_ratio * 100)
    fat_pct = max(0, 100 - protein_pct - carbs_pct)

    # Quy đổi gram theo hệ số Atwater: Protein = 4 kcal/g, Carbs = 4 kcal/g, Fat = 9 kcal/g
    protein_g = max(0, round((calories * (protein_pct / 100.0)) / 4.0))
    carbs_g = max(0, round((calories * (carbs_pct / 100.0)) / 4.0))
    fat_g = max(0, round((calories * (fat_pct / 100.0)) / 9.0))

    return {
        "protein_g": protein_g,
        "carbs_g": carbs_g,
        "fat_g": fat_g,
        "protein_pct": protein_pct,
        "carbs_pct": carbs_pct,
        "fat_pct": fat_pct,
        "source": source,
    }
