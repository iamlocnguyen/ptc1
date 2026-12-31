from typing import Optional

# Từ khóa phân loại mùa cho nguyên liệu (1=Xuân, 2=Hạ, 3=Thu, 4=Đông, 5=Quanh năm)
SPRING_KEYWORDS = (
    "măng", "giá đỗ", "rau mùi", "ngò", "hành hoa", "hành lá", "nấm hương",
    "cải ngọt", "xà lách", "hoa chuối", "cần tây", "rau cần",
    "cà rốt", "nấm đùi gà", "nấm kim châm", "nấm tuyết", "trứng cút", "trứng vịt lộn",
    "bánh hỏi", "hủ tiếu", "bún tươi", "thịt gà ta", "ức gà", "đậu xanh",
    "bánh tráng", "rau răm", "rau kinh giới", "tía tô", "thì là", "thịt bê", "tôm thẻ",
)
SUMMER_KEYWORDS = (
    "rau muống", "mồng tơi", "rau dền", "rau đay", "rau má", "rau ngót",
    "dưa leo", "dưa chuột", "dưa hấu", "khổ qua", "mướp đắng", "bí đao",
    "đậu bắp", "sấu", "me", "khế", "xoài", "bưởi", "sứa", "ngao", "hàu",
    "ốc", "ghẹ", "cua biển", "trà xanh", "thạch dừa", "chanh", "quất",
    "mướp hương", "cà chua", "bắp mỹ", "tôm sú", "tôm càng xanh", "tôm hùm",
    "mực ống", "mực một nắng", "bạch tuộc", "sò huyết", "cồi sò điệp",
    "thịt vịt", "vịt cỏ", "ngan", "đậu đen", "đậu hũ non", "dừa", "cốt dừa",
    "trà đen", "trân châu", "thạch pudding", "cá bống", "đu đủ",
)
AUTUMN_KEYWORDS = (
    "cốm", "hạt sen", "củ sen", "ngó sen", "khoai môn", "bí đỏ", "cải cúc",
    "tần ô", "cá chép", "cua đồng", "chả cá", "cá lăng", "dâu tây",
    "mực trứng", "cá thu", "gạo nếp", "gạo tám", "nấm rơm", "nấm linh chi",
    "đậu đỏ", "hạt điều", "hạt dẻ", "trứng muối", "bánh đa đỏ", "cá ba sa",
    "sườn non", "sườn sụn", "mật ong", "cà phê",
)
WINTER_KEYWORDS = (
    "gừng", "riềng", "nghệ", "sả", "quế", "hồi", "thảo quả", "tiêu đen",
    "tiêu xanh", "cải thảo", "su hào", "bông cải", "cải thìa", "khoai lang",
    "khoai tây", "ba chỉ bò", "gầu bò", "nạm bò", "đuôi bò", "dẻ sườn bò",
    "thịt dê", "thịt cừu", "rượu mai quế lộ", "truffle", "vịt tiềm",
    "bò wagyu", "bắp hoa", "thăn bò", "móng giò", "nầm heo", "nấm đông cô",
    "mộc nhĩ", "miến dong", "mì trứng", "mì udon", "quẩy", "hạnh nhân",
    "hạt óc chó", "trứng bắc thảo", "lá lốt", "mắm tôm",
)

# Từ khóa nguyên liệu phụ / gia vị / rau ăn kèm
SUB_INGREDIENT_KEYWORDS = (
    "hành hoa", "hành lá", "hành tím", "hành phi", "tỏi", "ớt", "gừng", "sả",
    "riềng", "nghệ", "tiêu", "quế", "hồi", "thảo quả", "húng", "rau mùi", "ngò",
    "nước mắm", "nước tương", "dầu hào", "hạt nêm", "muối", "đường", "giấm",
    "mắm tôm", "mắm nêm", "nước cốt me", "mật ong", "rượu", "sốt", "xốt",
    "bột chiên", "quẩy", "vừng", "mè", "đậu phộng", "lạc", "chanh", "quất",
    "giá đỗ", "hoa chuối", "dưa leo", "gia vị",
)


def classify_ingredient_weather_season(name: str, group_id: Optional[int] = None) -> int:
    """Xác định weather_season_id (1=Xuân, 2=Hạ, 3=Thu, 4=Đông, 5=Quanh năm) cho nguyên liệu."""
    lower = (name or "").strip().lower()
    if any(kw in lower for kw in WINTER_KEYWORDS):
        return 4
    if any(kw in lower for kw in SUMMER_KEYWORDS):
        return 2
    if any(kw in lower for kw in AUTUMN_KEYWORDS):
        return 3
    if any(kw in lower for kw in SPRING_KEYWORDS):
        return 1
    return 5


def is_main_ingredient_for_dish(
    dish_name: str,
    ingredient_name: str,
    group_id: Optional[int] = None,
) -> bool:
    """Xác định nguyên liệu có phải là nguyên liệu chính của món ăn hay không."""
    d_lower = (dish_name or "").strip().lower()
    i_lower = (ingredient_name or "").strip().lower()

    # Nhóm gia vị & nước xốt luôn là nguyên liệu phụ
    if group_id == 9:
        return False

    # Kiểm tra từ khóa gia vị / rau thơm / đồ ăn kèm
    if any(kw in i_lower for kw in SUB_INGREDIENT_KEYWORDS):
        # Ngoại lệ nếu tên nguyên liệu xuất hiện trực tiếp trong tên món đồ uống/tráng miệng (vd Trà chanh)
        if group_id == 10 and any(tok in d_lower for tok in ("chanh", "quất", "me")):
            return True
        return False

    # Nhóm đạm chính & tinh bột nền: Hải sản (1), Thịt gia súc (2), Gia cầm (3), Trứng (6), Tinh bột (8)
    if group_id in (1, 2, 3, 6, 8):
        return True

    # Nhóm Đậu & Hạt (7): Đậu hũ / Váng đậu là chính; các loại hạt trang trí/chè là phụ trừ khi xuất hiện trong tên món
    if group_id == 7:
        if "đậu hũ" in i_lower or "váng đậu" in i_lower:
            return True
        return any(word in d_lower for word in i_lower.split() if len(word) >= 3)

    # Nhóm Trái cây & Đồ uống (10): Cà phê, trà, trân châu, xoài, dưa hấu... là chính cho đồ uống/tráng miệng
    if group_id == 10:
        return True

    # Nhóm Rau củ & Nấm (4) hoặc Sữa (5): chính nếu xuất hiện trong tên món hoặc là nấm/khoai/đậu bắp
    if group_id == 4:
        if "nấm" in i_lower or "khoai" in i_lower or "đậu bắp" in i_lower:
            return True
        return any(word in d_lower for word in i_lower.split() if len(word) >= 3)

    if group_id == 5:
        if any(tok in d_lower for tok in ("sữa", "kem", "phô mai", "cheese", "bơ", "trà sữa", "caramen")):
            return True
        return False

    # Group None: kiểm tra theo tên (vd Bánh phở tươi, Bánh tráng, Đậu bắp)
    if any(tok in i_lower for tok in ("bánh phở", "bún", "mì", "cơm", "bánh tráng", "đậu bắp", "thịt", "cá", "tôm")):
        return True

    return False
