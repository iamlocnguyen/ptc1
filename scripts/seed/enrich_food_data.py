"""Script chuẩn hóa & làm giàu dữ liệu ẩm thực trong PostgreSQL (idempotent):
1. Cập nhật `algorithm_configs`: bộ `allergen_rules` và `tag_keyword_rules` chi tiết.
2. Gán `allergen_group` chuẩn cho bảng `ingredients` (và bổ sung nguyên liệu thiết yếu nếu thiếu).
3. Phân loại lại `category_id` cho toàn bộ món ăn vào đủ 11 nhóm món (không còn NULL/dồn cục).
4. Phân bổ lại `dish_meal_types` và `dishes.meal_type` trải dài các bữa (Sáng, Trưa, Xế, Tối, Cả ngày).
5. Bổ sung `dish_ingredients` theo tên món và làm giàu `dishes.tags` đa dạng.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import ensure_repo_paths

ensure_repo_paths()

from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from sqlmodel import col

from server.app.dbs.session import SessionLocal
from server.app.models.dish import Dish
from server.app.models.dish_ingredient import DishIngredient
from server.app.models.dish_meal_type import DishMealType
from server.app.models.ingredient import Ingredient
from server.app.models.meal_type import MealType
from server.app.models.seed_meta import SeedMeta
from server.app.services.system.algorithm_config_service import AlgorithmConfigService


def require_id(value: Optional[int], what: str) -> int:
    """Bảo đảm khóa chính đã có giá trị int (đã flush/commit) trước khi gán FK."""
    if value is None:
        raise RuntimeError(f"{what} is None (chưa flush/commit?)")
    return value


def norm(val: Optional[str]) -> str:
    if not val:
        return ""
    s = unicodedata.normalize("NFD", val.lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.replace("đ", "d")


# 1. Bộ Quy tắc Dị ứng chi tiết (lưu vào algorithm_configs.allergen_rules)
RICH_ALLERGEN_RULES: List[Dict[str, object]] = [
    {
        "name": "Hải sản",
        "aliases": ["Đồ biển", "Thủy hải sản"],
        "children": ["Tôm", "Cua đồng", "Mực", "Cá", "Ốc", "Hàu / Ngao / Sò", "Mắm tôm", "Nước mắm"],
        "name_keywords": ["hải sản"],
        "exclude_keywords": ["chay"],
    },
    {
        "name": "Động vật có vỏ",
        "aliases": ["Tôm, cua, ốc", "Giáp xác & nhuyễn thể"],
        "children": ["Tôm", "Cua đồng", "Ốc", "Mực", "Hàu / Ngao / Sò", "Mắm tôm"],
        "name_keywords": [],
        "exclude_keywords": ["chay"],
    },
    {
        "name": "Tôm",
        "aliases": ["Tép", "Tôm sú", "Tôm thẻ"],
        "children": [],
        "name_keywords": ["tôm", "tép", "mắm tép"],
        "exclude_keywords": ["tôm chay"],
    },
    {
        "name": "Cua đồng",
        "aliases": ["Cua", "Ghẹ", "Riêu cua"],
        "children": [],
        "name_keywords": ["cua", "ghẹ", "riêu"],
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
        "name_keywords": ["hàu", "ngao", "nghêu", "sò", "hến", "trai"],
        "exclude_keywords": [],
    },
    {
        "name": "Cá",
        "aliases": ["Cá hồi", "Cá thu", "Cá basa", "Chả cá"],
        "children": [],
        "name_keywords": ["cá ", "cá hồi", "cá thu", "cá lóc", "cá kho", "chả cá"],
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
        "name_keywords": ["nước mắm", "mắm tỏi", "mắm nêm"],
        "exclude_keywords": ["mắm chay"],
    },
    {
        "name": "Sữa",
        "aliases": ["Sữa bò", "Sữa tươi", "Sữa đặc", "Chế phẩm từ sữa"],
        "children": ["Sữa bò", "Phô mai", "Bơ (sữa)"],
        "name_keywords": ["sữa", "trà sữa", "kem cheese", "bạc xỉu", "latte", "sữa chua", "sữa tươi"],
        "exclude_keywords": ["sữa đậu", "đậu nành", "nước cốt dừa"],
    },
    {
        "name": "Phô mai",
        "aliases": ["Cheese", "Mozzarella", "Kem cheese"],
        "children": [],
        "name_keywords": ["phô mai", "kem cheese", "cheese"],
        "exclude_keywords": [],
    },
    {
        "name": "Bơ (sữa)",
        "aliases": ["Bơ lạt", "Bơ tỏi"],
        "children": [],
        "name_keywords": ["bơ tỏi", "bơ sữa", "sốt bơ", "chảo bơ"],
        "exclude_keywords": ["bơ đậu phộng", "quả bơ", "sinh tố bơ"],
    },
    {
        "name": "Trứng",
        "aliases": ["Trứng gà", "Trứng vịt", "Trứng cút", "Trứng muối"],
        "children": [],
        "name_keywords": ["trứng", "cút lộn", "hột vịt", "ốp la", "mayonnaise"],
        "exclude_keywords": [],
    },
    {
        "name": "Đậu phộng (Lạc)",
        "aliases": ["Lạc", "Đậu phộng", "Lạc rang"],
        "children": [],
        "name_keywords": ["lạc", "đậu phộng", "sa tế lạc"],
        "exclude_keywords": [],
    },
    {
        "name": "Đậu nành",
        "aliases": ["Đậu phụ", "Tàu hũ", "Sữa đậu nành", "Xì dầu"],
        "children": [],
        "name_keywords": ["đậu phụ", "đậu nành", "tàu hũ", "tào phớ", "nước tương", "xì dầu", "chao"],
        "exclude_keywords": [],
    },
    {
        "name": "Mè / Vừng",
        "aliases": ["Vừng", "Mè rang", "Dầu mè"],
        "children": [],
        "name_keywords": ["vừng", "mè rang", "dầu mè"],
        "exclude_keywords": [],
    },
    {
        "name": "Gluten / Bột mì",
        "aliases": ["Bột mì", "Lúa mì", "Bánh mì"],
        "children": [],
        "name_keywords": ["bánh mì", "mì ý", "pasta", "udon", "ramen", "bánh bao", "burger", "chiên xù", "quẩy"],
        "exclude_keywords": ["bún", "phở", "miến"],
    },
    {
        "name": "Mật ong",
        "aliases": ["Ong"],
        "children": [],
        "name_keywords": ["mật ong"],
        "exclude_keywords": [],
    },
]


# 2. Từ khóa nhận diện Tag động (lưu vào algorithm_configs.tag_keyword_rules)
RICH_TAG_KEYWORD_RULES: Dict[str, List[str]] = {
    "nóng": ["nóng", "phở", "bún", "lẩu", "nướng", "cháo", "súp", "xôi", "hầm", "niêu", "rang", "xào"],
    "lạnh": ["đá", "kem", "chè", "trà sữa", "sinh tố", "sữa chua", "tào phớ", "nước ép", "trà đào", "trà chanh"],
    "nước": ["phở", "bún", "miến", "mì", "udon", "ramen", "hủ tiếu", "canh", "súp", "cháo", "lẩu"],
    "nướng": ["nướng", "bbq", "than hoa", "chảo gang", "áp chảo"],
    "lẩu": ["lẩu"],
    "chiên rán": ["chiên", "rán", "giòn", "kén", "xù", "tempura"],
    "hấp luộc": ["hấp", "luộc", "cuốn", "bánh giò", "bánh cuốn"],
    "xào": ["xào", "rang", "cháy cạnh"],
    "cay": ["cay", "sa tế", "ớt", "tiêu", "tokbokki", "mì cay", "thái"],
    "chua cay": ["chua cay", "tom yum", "sả tắc", "me", "lẩu thái"],
    "ngọt": ["chè", "trà sữa", "bạc xỉu", "sữa chua", "mật ong", "đường đen", "flan", "tàu hũ"],
    "thanh đạm": ["chay", "luộc", "hấp", "gỏi", "nộm", "cuốn", "thanh mát", "nấm", "rau"],
    "béo ngậy": ["phô mai", "kem cheese", "bơ", "cốt dừa", "nước cốt", "sốt bơ", "mayonnaise", "cà phê muối"],
    "giải nhiệt": ["chè", "trà", "nước ép", "sinh tố", "sữa chua", "nộm", "gỏi", "bún trộn", "tàu hũ"],
    "lai rai": ["ốc", "hàu", "ngao", "sò", "chân gà", "cút lộn", "lạc", "dồi sụn", "rựa mận", "nầm"],
    "ăn vặt": ["ăn vặt", "khoai", "bánh tráng", "tokbokki", "kimbap", "gà rán", "xúc xích", "trà sữa", "chè"],
    "chay": ["chay", "thực dưỡng", "tàu hũ", "nấm kho"],
    "đậm đà": ["kho", "rim", "sốt", "mắm tỏi", "riềng mẻ", "tàu xì", "cà ri"],
    "cuốn": ["cuốn", "gỏi cuốn", "nem cuốn", "phở cuốn", "bánh tráng cuốn", "bánh cuốn"],
    "bổ dưỡng": ["tiềm", "hầm", "hạt sen", "gà ác", "chân giò", "bồ câu", "cá hồi"],
    "no lâu": ["cơm", "xôi", "bánh mì", "cơm tấm", "cơm niêu", "bún bò"],
    "truyền thống": ["bánh cuốn", "bánh giò", "bánh chưng", "bánh xèo", "bánh đúc", "bánh tẻ", "bánh khúc", "bún thang"],
    "tỉnh táo": ["cà phê", "bạc xỉu", "espresso", "americano", "latte", "matcha"],
    "ấm": ["cháo", "súp", "phở", "gừng", "tiêu", "trà gừng"],
    "ấm bụng": ["cháo", "súp", "phở", "bún", "lẩu", "nướng", "hầm"],
    "nhóm đông": ["set lẩu", "set nướng", "combo", "nồi lẩu", "mẹt", "buffet"],
}


# 3. Phân loại nguyên liệu -> allergen_group (khớp chính xác có dấu theo ranh giới từ \b)
INGREDIENT_ALLERGEN_PATTERNS_EXACT: List[Tuple[str, List[str]]] = [
    ("Mắm tôm", [r"\bmắm tôm\b", r"\bmắm ruốc\b"]),
    ("Nước mắm", [r"\bnước mắm\b", r"\bmắm nêm\b"]),
    ("Tôm", [r"\btôm\b"]),
    ("Cua đồng", [r"\bcua\b", r"\bghẹ\b", r"\briêu cua\b"]),
    ("Mực", [r"\bmực\b", r"\bbạch tuộc\b"]),
    ("Ốc", [r"\bốc\b"]),
    ("Hàu / Ngao / Sò", [r"\bhàu\b", r"\bngao\b", r"\bnghêu\b", r"\bsò\b", r"\bhến\b"]),
    ("Cá", [r"\bcá\b", r"\bchả cá\b"]),
    ("Phô mai", [r"\bphô mai\b", r"\bkem cheese\b", r"\bmozzarella\b", r"\bcheddar\b"]),
    ("Bơ (sữa)", [r"\bbơ lạt\b", r"\bbơ thực vật\b", r"\bbơ sữa\b", r"\bbơ tỏi\b", r"\bbơ động vật\b"]),
    ("Sữa", [r"\bsữa tươi\b", r"\bsữa đặc\b", r"\bsữa chua\b", r"\bkem tươi\b", r"\bwhipping\b"]),
    ("Trứng", [r"\btrứng\b"]),
    ("Đậu phộng (Lạc)", [r"\blạc\b", r"\bđậu phộng\b"]),
    ("Đậu nành", [r"\bđậu phụ\b", r"\bđậu nành\b", r"\btàu hũ\b", r"\bnước tương\b", r"\bxì dầu\b", r"\btương bần\b"]),
    ("Mè / Vừng", [r"\bvừng\b", r"\bmè rang\b", r"\bdầu mè\b"]),
    ("Gluten / Bột mì", [r"\bbột mì\b", r"\bbánh mì\b", r"\bmì ý\b", r"\budon\b", r"\bramen\b", r"\bmì sợi\b", r"\bmì trứng\b", r"\bmì tôm\b"]),
    ("Mật ong", [r"\bmật ong\b"]),
]


def detect_allergen_group(ing_name: str, group_id: Optional[int] = None) -> Optional[str]:
    low = ing_name.lower().strip()
    if "chay" in low:
        return None
    if "sữa đậu nành" in low or "đậu nành" in low:
        return "Đậu nành"
    if "sữa hạt" in low or "nước cốt dừa" in low:
        return None
    for group_name, patterns in INGREDIENT_ALLERGEN_PATTERNS_EXACT:
        for pat in patterns:
            if re.search(pat, low):
                return group_name
    if group_id == 1 and re.search(r"\btép\b", low):
        return "Tôm"
    return None


# 4. Phân loại món ăn -> category_id (1..11)
def classify_dish_category(name: str, current_cat_id: Optional[int]) -> int:
    n = f" {norm(name)} "

    # 11: Ẩm thực Chay & Thực dưỡng (khớp chữ "chay" có dấu để không nhầm với "cháy cạnh")
    name_lower = name.lower()
    if re.search(r"\bchay\b", name_lower) or "thuc duong" in n or "tinh tam" in n:
        return 11

    # 10: Chè & Tráng miệng
    if any(k in n for k in [" che ", "sua chua", "tau hu", "tao pho", "banh flan", "caramen", "kem ", "trang mieng", "pudding", "che buoi", "che khuc bach", "che thai"]):
        return 10

    # 5: Cà phê & Thức uống giải khát
    if any(k in n for k in ["ca phe", "bac xiu", "tra sua", "tra o long", "tra dao", "tra chanh", "tra tac", "tra vai", "nuoc ep", "sinh to", "matcha", "latte", "cacao", "soda", "chanh tuyet", "hong tra"]):
        return 5

    # 9: Ốc & Quán lai rai
    if any(k in n for k in [" oc ", "hau ", "ngao ", "ngheu ", "so ", "cut lon", "hot vit lon", "lac luoc", "lac rang", "chan ga", "doi sun", "rua man", "nam nuong", "tai heo", "nem phung", "bia ", "lai rai"]):
        return 9

    # 6: Lẩu & Nướng
    if any(k in n for k in [" lau ", "nuong", " bbq", "chao bo", "set nuong", "ba chi bo", "suon nuong"]):
        # Bánh mì nướng/xôi/cơm tấm nướng sẽ xử lý riêng
        if "banh mi" not in n and "com tam" not in n and "xoi" not in n and "bun " not in n:
            return 6

    # 7: Món Cuốn & Gỏi
    if any(k in n for k in ["goi cuon", "nem cuon", "nom ", " goi ", "pho cuon", "banh trang cuon", "salad"]):
        return 7

    # 8: Bánh truyền thống & Món cuốn
    if any(k in n for k in ["banh cuon", "banh gio", "banh xeo", "banh khot", "banh beo", "banh bot loc", "banh duc", "banh te", "banh khuc", "banh chung", "banh uot", "banh can"]):
        return 8

    # 3: Bánh mì
    if any(k in n for k in ["banh mi", "sandwich", "burger", "hamburger", "pate "]):
        return 3

    # 1: Phở, Bún & Món nước
    if any(k in n for k in [" pho ", " bun ", " mien ", " mi ", "udon", "ramen", "hu tieu", "banh canh", " chao ", " sup ", "pad thai", "hoanh thanh", "van than", "banh da"]):
        return 1

    # 4: Đồ ăn vặt
    if any(k in n for k in ["khoai tay", "khoai lang", "banh trang", "tokbokki", "kimbap", "ga ran", "xuc xich", "nem chua", "ha cao", "banh bao", "ga vien", "banh ga", "chan ga"]):
        return 4

    # 2: Cơm & Xôi
    if any(k in n for k in [" com ", " xoi ", "thit kho", "ba chi", "suon ", "ca thu", "ca kho", "canh ", "ga sot", "thit rang", "bo luc lac"]):
        return 2

    if current_cat_id and 1 <= current_cat_id <= 11:
        return current_cat_id
    return 2


# 5. Phân bổ bữa ăn hợp lý theo nhóm món & tên món -> (primary_meal_code, list_of_meal_codes)
def assign_meal_types(name: str, cat_id: int) -> Tuple[str, List[str]]:
    n = f" {norm(name)} "

    if cat_id == 1:  # Phở, Bún & Món nước
        if any(k in n for k in ["pho ", "chao ", "bun bo", "bun rieu", "bun ca", "mi van than", "banh da"]):
            return "breakfast", ["breakfast", "lunch", "dinner"]
        if any(k in n for k in ["udon", "ramen", "pad thai", "bun dau", "bun cha", "bun tron"]):
            return "lunch", ["lunch", "dinner"]
        return "breakfast", ["breakfast", "lunch", "dinner"]

    if cat_id == 2:  # Cơm & Xôi
        if " xoi " in n:
            return "breakfast", ["breakfast", "lunch"]
        return "lunch", ["lunch", "dinner"]

    if cat_id == 3:  # Bánh mì
        if "burger" in n:
            return "lunch", ["lunch", "snack", "dinner"]
        return "breakfast", ["breakfast", "snack", "lunch"]

    if cat_id == 4:  # Đồ ăn vặt
        return "snack", ["snack", "dinner"]

    if cat_id == 5:  # Cà phê & Thức uống giải khát
        if any(k in n for k in ["ca phe", "bac xiu", "latte"]):
            return "breakfast", ["breakfast", "snack", "all_day"]
        return "snack", ["snack", "all_day"]

    if cat_id == 6:  # Lẩu & Nướng
        return "dinner", ["dinner", "lunch"]

    if cat_id == 7:  # Món Cuốn & Gỏi
        return "snack", ["lunch", "snack", "dinner"]

    if cat_id == 8:  # Bánh truyền thống & Món cuốn
        if any(k in n for k in ["banh cuon", "banh gio", "banh khuc"]):
            return "breakfast", ["breakfast", "snack"]
        return "snack", ["snack", "dinner"]

    if cat_id == 9:  # Ốc & Quán lai rai
        return "dinner", ["dinner", "snack"]

    if cat_id == 10:  # Chè & Tráng miệng
        return "snack", ["snack", "all_day"]

    if cat_id == 11:  # Ẩm thực Chay & Thực dưỡng
        if any(k in n for k in ["bun ", "pho ", "chao "]):
            return "breakfast", ["breakfast", "lunch", "dinner"]
        return "lunch", ["lunch", "dinner"]

    return "all_day", ["all_day"]


# 6. Gắn thêm tag đa dạng cho món ăn
def generate_dish_tags(name: str, cat_id: int, meal_codes: List[str], price: int) -> List[str]:
    n = f" {norm(name)} "
    tags: List[str] = []

    def add(t: str):
        if t not in tags:
            tags.append(t)

    # Theo tính chất nóng/lạnh & nước/khô
    name_lower = name.lower()
    if cat_id in {1, 6}:
        add("nóng")
    if cat_id == 1 and not any(k in n for k in ["tron", "xao", "pad thai"]):
        add("nước")
    if cat_id == 6 and "lau" in n:
        add("lẩu")
    elif cat_id == 6:
        add("nướng")
    if cat_id in {5, 10} and not any(k in n for k in ["nong", "bac xiu"]):
        add("lạnh")
        add("giải nhiệt")
    if cat_id == 5 and any(k in n for k in ["ca phe", "bac xiu"]):
        add("tỉnh táo")

    # Theo từ khóa trong tên (giữ dấu cho "chay" và loại trừ "nước mắm"/"nước chấm" khỏi tag "nước")
    for tag, kws in RICH_TAG_KEYWORD_RULES.items():
        if tag == "chay":
            if re.search(r"\bchay\b", name_lower) or "thực dưỡng" in name_lower:
                add("chay")
            continue
        if tag == "nước":
            if cat_id == 1 and not any(k in n for k in ["tron", "xao", "pad thai"]):
                add("nước")
            elif re.search(r"\bcanh\b|\bsúp\b|\bcháo\b|\blẩu\b", name_lower):
                add("nước")
            continue
        for kw in kws:
            if norm(kw) in n:
                add(tag)
                break

    # Theo ngữ cảnh nhóm món
    if cat_id == 9:
        add("lai rai")
    if cat_id == 4:
        add("ăn vặt")
    if cat_id == 11:
        add("chay")
        add("thanh đạm")
    if cat_id == 7:
        add("thanh đạm")
        add("giải nhiệt")
    if cat_id == 8:
        add("truyền thống")

    # Theo mức giá
    if price <= 40000:
        add("bình dân")
    elif price >= 150000:
        add("nhóm đông")

    # Theo mùa
    if "lẩu" in tags or "nướng" in tags or "nóng" in tags:
        if cat_id in {6, 9}:
            add("mùa đông")
        else:
            add("quanh năm")
    elif "giải nhiệt" in tags or "lạnh" in tags:
        add("mùa hè")
    else:
        add("quanh năm")

    return tags[:7]


# 7. Gắn nguyên liệu thông minh từ tên món (bổ sung vào dish_ingredients)
NAME_TO_INGREDIENT_KWS: List[Tuple[str, List[str]]] = [
    ("Tôm tươi", ["tom "]),
    ("Mực tươi", ["muc "]),
    ("Ốc hương", ["oc huong"]),
    ("Ốc móng tay", ["oc mong tay"]),
    ("Hàu sữa", ["hau "]),
    ("Ngao", ["ngao ", "ngheu "]),
    ("Cua đồng", ["cua ", "rieu cua"]),
    ("Cá thu", ["ca thu"]),
    ("Cá hồi", ["ca hoi"]),
    ("Thịt bò", [" bo ", "bo tang", "bo vien", "bo kho", "burger bo"]),
    ("Thịt heo", ["heo", "ba chi", "suon", "cha lua", "gio ", "nem ", "xa xiu", "chan gio", "long heo"]),
    ("Thịt gà", [" ga ", "ga ran", "dui ga", "chan ga"]),
    ("Trứng gà", ["trung", "op la", "mayonnaise"]),
    ("Trứng cút", ["cut lon"]),
    ("Sữa tươi", ["sua tuoi", "bac xiu", "tra sua", "latte", "sua chua"]),
    ("Phô mai", ["pho mai", "kem cheese"]),
    ("Bơ", ["bo toi", "chao bo", "sot bo"]),
    ("Lạc (Đậu phộng)", ["lac ", "dau phong"]),
    ("Đậu phụ", ["dau phu", "tau hu", "tao pho"]),
    ("Sữa đậu nành", ["sua dau nanh"]),
    ("Nấm đùi gà", ["nam dui ga", "nam "]),
    ("Bánh mì", ["banh mi"]),
    ("Bún tươi", [" bun "]),
    ("Bánh phở", [" pho "]),
    ("Gạo tẻ", [" com ", " chao "]),
    ("Gạo nếp", [" xoi ", "nep cam"]),
    ("Cà phê", ["ca phe", "bac xiu"]),
    ("Trà xanh", ["tra sua", "tra o long", "tra dao", "tra chanh", "matcha"]),
]


def ensure_ingredients_catalog(db: Session) -> Dict[str, Ingredient]:
    # Xóa các nguyên liệu rác từ test nếu còn sót
    for junk_name in ("Nguyên liệu B", "Nguyên liệu C mới", "Nguyên liệu Cascade X"):
        junk = db.scalar(select(Ingredient).where(col(Ingredient.name) == junk_name))
        if junk:
            db.delete(junk)
    db.flush()

    existing = {norm(ing.name).strip(): ing for ing in db.scalars(select(Ingredient)).all()}

    # Gán nhóm cho Mộc nhĩ nếu chưa có
    moc_nhi = existing.get(norm("Mộc nhĩ").strip())
    if moc_nhi and moc_nhi.group_id is None:
        moc_nhi.group_id = 4

    # Bổ sung vài nguyên liệu thiết yếu nếu chưa có
    essentials = [
        ("Ốc hương", 1, "Ốc"),
        ("Ốc móng tay", 1, "Ốc"),
        ("Hàu sữa", 1, "Hàu / Ngao / Sò"),
        ("Ngao", 1, "Hàu / Ngao / Sò"),
        ("Cua đồng", 1, "Cua đồng"),
        ("Kem cheese", 5, "Phô mai"),
        ("Sữa đậu nành", 7, "Đậu nành"),
        ("Lạc (Đậu phộng)", 7, "Đậu phộng (Lạc)"),
        ("Mật ong", 9, "Mật ong"),
    ]
    for name, gid, ag in essentials:
        k = norm(name).strip()
        if k not in existing:
            ing = Ingredient(name=name, group_id=gid, allergen_group=ag, is_active=True)
            db.add(ing)
            db.flush()
            existing[k] = ing

    # Cập nhật lại allergen_group cho toàn bộ nguyên liệu hiện có (xóa nhãn sai cũ nếu detect ra None)
    for ing in existing.values():
        ing.allergen_group = detect_allergen_group(ing.name, ing.group_id)

    db.flush()
    return existing


# 8. Phân bổ các nguyên liệu đang có 0 món vào các món ăn phù hợp nhóm món
UNUSED_ING_CATEGORY_RULES: List[Tuple[str, List[int]]] = [
    # Hải sản -> Lẩu/Nướng (6), Ốc/Lai rai (9), Phở/Bún (1)
    ("Tôm thẻ chân trắng", [6, 9, 1]),
    ("Tôm càng xanh", [6, 9]),
    ("Tôm hùm Alaska", [6, 9]),
    ("Ghẹ xanh Phan Thiết", [6, 9]),
    ("Mực trứng", [6, 9]),
    ("Bạch tuộc baby", [6, 9]),
    ("Cá ba sa phi lê", [2, 6]),
    ("Cá chép giòn", [6, 2]),
    ("Sò huyết Đầm Ô Loan", [9, 6]),
    ("Ốc mít béo", [9]),
    ("Cồi sò điệp", [6, 9]),
    ("Sứa biển tươi", [7, 9, 1]),
    # Thịt -> Lẩu/Nướng (6), Phở/Bún (1), Cơm (2)
    ("Thịt bò Wagyu A5", [6]),
    ("Dẻ sườn bò", [6, 1]),
    ("Đuôi bò", [6, 1]),
    ("Nạc dăm heo", [2, 6]),
    ("Thịt bê thui", [6, 9, 7]),
    ("Thịt cừu rút xương", [6]),
    ("Ức gà phi lê", [2, 4, 7]),
    ("Lòng mề gà tươi", [1, 9, 6]),
    ("Ức vịt xông khói", [6, 7]),
    ("Đùi vịt tiềm thảo mộc", [1, 2]),
    ("Trứng non gà", [1, 6, 9]),
    # Rau củ & Nấm -> Phở/Bún (1), Cơm (2), Lẩu/Nướng (6), Chay (11)
    ("Hành hoa Hà Nội", [1, 2, 8]),
    ("Nấm Truffle Đen", [6, 11]),
    ("Cải ngọt bánh tẻ", [2, 1, 6]),
    ("Rau dền đỏ", [2, 11]),
    ("Bông cải xanh", [2, 6, 11]),
    ("Rau ngót sạch", [2, 11]),
    ("Rau má tươi", [5, 7, 11]),
    ("Củ cải trắng", [1, 2, 11]),
    ("Khoai môn sáp", [6, 10, 11]),
    ("Bí đỏ hồ lô", [2, 11, 10]),
    ("Nấm rơm tươi", [11, 6, 2]),
    ("Nấm tuyết ngân nhĩ", [10, 11]),
    ("Nấm linh chi nâu", [6, 11]),
    ("Mộc nhĩ", [8, 1, 11]),
    # Sữa & Trứng
    ("Kem tươi whipping", [5, 10]),
    ("Bơ động vật béo ngậy", [3, 6, 9]),
    ("Sữa hạt yến mạch", [5, 10, 11]),
    ("Kem cheese", [5, 10]),
    ("Trứng gà công nghiệp", [2, 3, 4]),
    ("Trứng vịt tươi", [2, 8]),
    ("Trứng vịt lộn", [9]),
    ("Trứng muối lòng đỏ dẻo", [4, 2, 9]),
    ("Trứng bắc thảo", [1, 9]),
    # Đậu & Hạt
    ("Váng đậu khô", [11, 6, 1]),
    ("Đậu đỏ hạt to", [10, 5]),
    ("Đậu đen xanh lòng", [10, 5]),
    ("Hạt dẻ cười", [10, 5]),
    ("Hạt óc chó", [10, 11, 5]),
    ("Hạnh nhân lát", [10, 5]),
    # Tinh bột
    ("Bánh phở tươi", [1, 7]),
    ("Gạo lứt huyết rồng", [2, 11]),
    ("Miến dong Tây Bắc", [1, 6]),
    ("Mì Ý Spaghetti", [4, 3, 1]),
    ("Bánh hỏi Nam Bộ", [8, 7, 2]),
    ("Hủ tiếu dai Sa Đéc", [1]),
    # Gia vị & Nước xốt
    ("Sốt bơ tỏi", [9, 6, 3]),
    ("Tiêu xanh tươi", [6, 2, 9]),
    ("Nghệ vàng tươi", [1, 2]),
    ("Mắm nêm cá cơm", [7, 8, 9]),
    ("Giấm gạo lên men", [1, 7, 9]),
    ("Rượu mai quế lộ", [6, 2]),
    ("Mùi tàu (ngò gai)", [1, 7]),
    ("Sốt BBQ hun khói", [6, 4]),
    ("Mật ong", [6, 2, 5]),
    # Trái cây & Đồ uống
    ("Xoài cát chín ngọt", [10, 5, 7]),
    ("Dưa hấu ruột đỏ", [5, 10]),
    ("Dâu tây Đà Lạt", [5, 10]),
    ("Thạch pudding trứng", [5, 10]),
]


def distribute_unused_ingredients(
    db: Session,
    dishes: List[Dish],
    ing_map: Dict[str, Ingredient],
    existing_links: Dict[int, Set[int]],
) -> int:
    used_ing_ids: Set[int] = set()
    for s in existing_links.values():
        used_ing_ids.update(s)

    dishes_by_cat: Dict[int, List[Dish]] = {}
    for d in dishes:
        if d.category_id:
            dishes_by_cat.setdefault(d.category_id, []).append(d)

    # Map theo quy tắc cụ thể trước
    rule_map = {norm(k).strip(): cats for k, cats in UNUSED_ING_CATEGORY_RULES}
    # Fallback theo group_id của nguyên liệu
    group_cat_fallback: Dict[int, List[int]] = {
        1: [6, 9, 1],
        2: [6, 2, 1],
        3: [2, 6, 1],
        4: [1, 2, 6, 11],
        5: [5, 10, 3],
        6: [2, 3, 4],
        7: [10, 11, 5],
        8: [1, 2, 3],
        9: [2, 6, 9, 1],
        10: [5, 10],
    }

    added = 0
    for idx_ing, ing in enumerate(ing_map.values()):
        ing_id = require_id(ing.id, f"ingredient({ing.name}).id")
        if ing_id in used_ing_ids:
            continue
        target_cats = rule_map.get(norm(ing.name).strip()) or group_cat_fallback.get(ing.group_id or 0, [2, 6, 1])
        candidates: List[Dish] = []
        for cid in target_cats:
            candidates.extend(dishes_by_cat.get(cid, []))
        if not candidates:
            candidates = dishes

        # Chọn 4 món trải đều (step theo vị trí để không dồn vào 1 quán)
        step = max(1, len(candidates) // 4)
        picked = [candidates[(idx_ing + i * step) % len(candidates)] for i in range(min(4, len(candidates)))]
        for d in picked:
            dish_id = require_id(d.id, f"dish({d.name}).id")
            linked = existing_links.setdefault(dish_id, set())
            if ing_id not in linked:
                db.add(DishIngredient(dish_id=dish_id, ingredient_id=ing_id, is_main=False))
                linked.add(ing_id)
                used_ing_ids.add(ing_id)
                added += 1
    return added


def run():
    db = SessionLocal()
    try:
        # 1. Cập nhật algorithm_configs
        cfg_row = AlgorithmConfigService.ensure_config_row(db)
        cfg_row.allergen_rules = RICH_ALLERGEN_RULES
        cfg_row.tag_keyword_rules = RICH_TAG_KEYWORD_RULES
        db.flush()
        AlgorithmConfigService.invalidate_cache()

        # 2. Chuẩn hóa ingredients & allergen_group
        ing_map = ensure_ingredients_catalog(db)

        # 3. Map meal_types
        meal_by_code = {m.code: m for m in db.scalars(select(MealType)).all()}

        # 4. Cập nhật toàn bộ dishes
        dishes = list(db.scalars(select(Dish)).all())
        existing_links: Dict[int, Set[int]] = {}
        for di in db.scalars(select(DishIngredient)).all():
            existing_links.setdefault(di.dish_id, set()).add(di.ingredient_id)

        cat_counts: Dict[int, int] = {}
        meal_counts: Dict[str, int] = {}
        added_ing_links = 0

        # Xóa phân bổ bữa cũ để ghi lại phân bổ đa dạng mới
        db.execute(delete(DishMealType))
        db.flush()

        for d in dishes:
            dish_id = require_id(d.id, f"dish({d.name}).id")
            new_cat_id = classify_dish_category(d.name, d.category_id)
            d.category_id = new_cat_id
            cat_counts[new_cat_id] = cat_counts.get(new_cat_id, 0) + 1

            _, meal_codes = assign_meal_types(d.name, new_cat_id)

            for mcode in meal_codes:
                mt = meal_by_code.get(mcode)
                if mt:
                    mt_id = require_id(mt.id, f"meal_type({mcode}).id")
                    db.add(DishMealType(dish_id=dish_id, meal_type_id=mt_id))
                    meal_counts[mcode] = meal_counts.get(mcode, 0) + 1

            # Làm giàu tags
            d.tags = generate_dish_tags(d.name, new_cat_id, meal_codes, int(d.price or 0))

            # Bổ sung dish_ingredients theo tên món nếu còn thiếu
            n_dish = f" {norm(d.name)} "
            linked = existing_links.setdefault(dish_id, set())
            for ing_name_key, kws in NAME_TO_INGREDIENT_KWS:
                ing_obj = ing_map.get(norm(ing_name_key).strip())
                if not ing_obj:
                    continue
                ing_obj_id = require_id(ing_obj.id, f"ingredient({ing_obj.name}).id")
                if ing_obj_id in linked:
                    continue
                if any(kw in n_dish for kw in kws):
                    db.add(DishIngredient(dish_id=dish_id, ingredient_id=ing_obj_id, is_main=True))
                    linked.add(ing_obj_id)
                    added_ing_links += 1

        added_ing_links += distribute_unused_ingredients(db, dishes, ing_map, existing_links)

        # Đánh dấu đã chuẩn hóa menu để init_db() không ghi đè lại khi server restart
        if not db.scalar(select(SeedMeta).where(col(SeedMeta.key) == "initial_menu_aligned_v1")):
            db.add(SeedMeta(key="initial_menu_aligned_v1", version=1))

        db.commit()
        print("DONE enrich_food_data!")
        print("Allergen rules:", len(RICH_ALLERGEN_RULES))
        print("Tag keyword rules:", len(RICH_TAG_KEYWORD_RULES))
        print("Dishes updated:", len(dishes), "| New dish_ingredients added:", added_ing_links)
        print("Category distribution:", sorted(cat_counts.items()))
        print("Meal type distribution:", meal_counts)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run()
