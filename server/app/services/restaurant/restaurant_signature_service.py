"""Service tự động xác định và đồng bộ ảnh món ăn đặc trưng (Signature Dish Image)
cho các quán ăn trong hệ thống PTC1 từ bảng dishes.
"""

import logging
import re
import unicodedata
from typing import Dict, Iterable, Optional, Set
from sqlalchemy.orm import Session

from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.repositories.dish_repository import DishRepository
from server.app.repositories.restaurant_repository import RestaurantRepository

logger = logging.getLogger(__name__)

# Danh sách từ dừng phổ biến trong tên quán ăn cần loại bỏ khi so khớp
RAW_STOP_WORDS: Set[str] = {
    "quán", "quan", "nhà", "nha", "hàng", "hang", "tiệm", "tiem",
    "cơ", "co", "sở", "so", "bếp", "bep", "ngon", "ẩm", "am", "thực", "thuc",
    "hà", "ha", "nội", "noi", "viet", "việt", "đặc", "dac", "sản", "san",
    "truyền", "truyen", "thống", "thong", "phố", "pho", "cổ",
    "an", "ăn", "uống", "uong", "food", "kitchen", "restaurant",
    "1", "2", "3", "39", "cs", "cs1", "cs2"
}

# Từ khóa món phụ / đồ uống cần phạt điểm đối với quán đồ ăn chính
RAW_SIDE_KEYWORDS: Set[str] = {
    "trà đá", "tra da", "trà chanh", "tra chanh", "nước ngọt", "nuoc ngot",
    "coca", "pepsi", "bia", "khăn lạnh", "khan lanh", "quẩy", "quay",
    "thêm", "them", "topping", "cơm thêm", "com them", "bún thêm", "bun them",
    "trứng trần", "trung tran", "ớt", "chanh"
}

# Từ khóa món chính / suất đặc trưng được cộng điểm ưu tiên
RAW_MAIN_KEYWORDS: Set[str] = {
    "đặc biệt", "dac biet", "thập cẩm", "thap cam", "combo", "set",
    "mẹt", "met", "chảo", "chao", "lẩu", "lau", "nướng", "nuong",
    "tái lăn", "tai lan", "bát lớn", "suất", "suat", "niêu", "nieu"
}

# Từ khóa xác định quán chuyên đồ uống / tráng miệng
RAW_BEVERAGE_SHOP_KEYWORDS: Set[str] = {
    "chè", "che", "dessert", "trà sữa", "tra sua", "cà phê", "ca phe", "cafe",
    "coffee", "tào phớ", "tao pho", "sinh tố", "sinh to", "nước ép", "nuoc ep"
}


def normalize_vietnamese_text(text: Optional[str]) -> str:
    """Chuẩn hóa chuỗi tiếng Việt: chữ thường, không dấu, bỏ ký tự đặc biệt."""
    if not text:
        return ""
    s = text.lower().replace("đ", "d")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9\s]", " ", s).strip()


STOP_WORDS: Set[str] = {normalize_vietnamese_text(w) for w in RAW_STOP_WORDS}
SIDE_KEYWORDS: Set[str] = {normalize_vietnamese_text(w) for w in RAW_SIDE_KEYWORDS}
MAIN_KEYWORDS: Set[str] = {normalize_vietnamese_text(w) for w in RAW_MAIN_KEYWORDS}
BEVERAGE_SHOP_KEYWORDS: Set[str] = {normalize_vietnamese_text(w) for w in RAW_BEVERAGE_SHOP_KEYWORDS}


def extract_tokens(text: Optional[str]) -> Set[str]:
    """Tách tập hợp các từ khóa có nghĩa từ tên quán hoặc tên món."""
    norm = normalize_vietnamese_text(text)
    words = norm.split()
    return {w for w in words if len(w) >= 2 and w not in STOP_WORDS}


def is_valid_image_url(url: Optional[str]) -> bool:
    """Kiểm tra đường dẫn ảnh hợp lệ (chuỗi khác rỗng bắt đầu bằng http:// hoặc https://)."""
    if not url or not isinstance(url, str):
        return False
    clean = url.strip().lower()
    return clean.startswith("http://") or clean.startswith("https://")


def pick_signature_dish(restaurant: Restaurant, dishes: Iterable[Dish]) -> Optional[Dish]:
    """Thuật toán Heuristic đa tầng chọn món ăn đặc trưng (Signature Dish) của quán ăn:
    1. Lọc các món có ảnh hợp lệ.
    2. Chấm điểm tương quan tên quán và tên món (Token Overlap).
    3. Ưu tiên món chính / suất đặc biệt / mẹt / set (+40đ).
    4. Phạt điểm đồ uống / món kèm (-80đ) đối với quán ăn chính.
    5. Tie-break: Món có giá cao hơn (thường là suất đầy đủ đại diện) -> dish.id nhỏ nhất.
    """
    valid_dishes = [d for d in dishes if is_valid_image_url(d.image_url)]
    if not valid_dishes:
        return None

    r_raw_lower = (restaurant.name or "").lower()
    r_norm = normalize_vietnamese_text(restaurant.name)
    r_tokens = extract_tokens(restaurant.name)

    # Nhận diện quán có phải chuyên đồ uống / tráng miệng
    is_beverage_shop = any(k in r_norm for k in BEVERAGE_SHOP_KEYWORDS)

    def calculate_score(dish: Dish) -> tuple:
        d_raw_lower = (dish.name or "").lower()
        d_norm = normalize_vietnamese_text(dish.name)
        d_tokens = extract_tokens(dish.name)

        # 1. Điểm trùng khớp từ khóa (100đ mỗi từ khóa trùng)
        overlap = len(r_tokens & d_tokens)
        score = overlap * 100

        # Kiểm tra cụm từ nguyên vẹn (ví dụ 'bún đậu' nằm trọn vẹn trong tên món)
        for token in r_tokens:
            if token in d_norm:
                score += 30

        # 2. Điểm món chính (+40đ)
        if any(k in d_raw_lower or k in d_norm for k in MAIN_KEYWORDS):
            score += 40

        # 3. Phạt món phụ / món kèm nếu quán không phải quán nước (-160đ)
        if not is_beverage_shop and any(k in d_raw_lower or k in d_norm for k in SIDE_KEYWORDS):
            score -= 160

        # Phạt các món thuộc category đồ uống / ăn vặt nếu quán không phải quán nước
        if not is_beverage_shop and getattr(dish, "category", None) in ["Đồ uống", "Đồ ăn vặt", "Món ăn kèm"]:
            score -= 50

        price = float(dish.price or 0)
        return (score, price, -dish.id)

    return max(valid_dishes, key=calculate_score)


def sync_all_restaurant_signature_images(
    db: Session,
    force_overwrite: bool = False,
    ensure_unique: bool = True
) -> Dict[str, int]:
    """Đồng bộ ảnh món ăn đặc trưng vào cột restaurants.image_url cho toàn bộ quán ăn:
    - force_overwrite = False: Chỉ cập nhật quán chưa có ảnh (image_url IS NULL hoặc rỗng).
    - force_overwrite = True: Cập nhật lại toàn bộ quán dựa trên thuật toán chọn món tốt nhất.
    - ensure_unique = True: Đảm bảo không có 2 quán nào dùng chung cùng 1 ảnh đại diện.
    """
    rest_repo = RestaurantRepository(db)
    dish_repo = DishRepository(db)
    restaurants = rest_repo.list_all_ordered_asc()

    stats = {
        "total_restaurants": len(restaurants),
        "updated": 0,
        "skipped": 0,
        "no_dish": 0,
    }

    used_urls: Set[str] = set()
    if ensure_unique and not force_overwrite:
        for r in restaurants:
            if r.image_url and r.image_url.strip():
                used_urls.add(r.image_url.strip())

    for r in restaurants:
        if r.image_url and r.image_url.strip() and not force_overwrite:
            stats["skipped"] += 1
            continue

        dishes = dish_repo.list_by_restaurant_simple(int(r.id))
        
        if ensure_unique:
            # Chỉ xét các món có ảnh chưa bị quán khác dùng
            available_dishes = [d for d in dishes if d.image_url and d.image_url.strip() not in used_urls]
            best_dish = pick_signature_dish(r, available_dishes) if available_dishes else None
        else:
            best_dish = pick_signature_dish(r, dishes)

        if best_dish and best_dish.image_url:
            chosen_url = best_dish.image_url.strip()
            r.image_url = chosen_url
            if ensure_unique:
                used_urls.add(chosen_url)
            stats["updated"] += 1
        else:
            if force_overwrite:
                r.image_url = None
            stats["no_dish"] += 1

    rest_repo.commit()
    logger.info(
        "Hoàn tất đồng bộ ảnh quán ăn: %d cập nhật, %d bỏ qua, %d không có món hợp lệ (ensure_unique=%s).",
        stats["updated"], stats["skipped"], stats["no_dish"], ensure_unique
    )
    return stats
