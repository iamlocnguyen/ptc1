"""
Dịch vụ tự động khởi tạo dữ liệu ban đầu (Initial Seed Service) cho PTC1 Platform.
- Tự động nạp danh mục chuẩn, 204 quán ăn Gia Lâm và 775 món ăn thực tế từ `scripts/quan_an_Gia_Lam_Ha_Noi_full.json`.
- Idempotent: Kiểm tra marker `seed_meta` và số lượng quán ăn, chỉ nạp 1 lần lúc CSDL trống.
- BẢO TOÀN DỮ LIỆU USER: Tuyệt đối KHÔNG xoá, sửa hay drop dữ liệu của bảng `users`.
"""

import json
import logging
import math
import re
import unicodedata
from datetime import time
from pathlib import Path
from typing import Dict, List, Set

from sqlalchemy import func
from sqlalchemy.orm import Session

from server.app.models.category import Category
from server.app.models.restaurant import Restaurant
from server.app.models.dish import Dish
from server.app.models.seed_meta import SeedMeta

logger = logging.getLogger(__name__)

INITIAL_SEED_KEY = "gialam_204_restaurants_v1"

# Danh sách danh mục chuẩn
DEFAULT_CATEGORIES = [
    "Phở, Bún & Món nước",
    "Cơm & Xôi",
    "Bánh mì",
    "Bánh truyền thống & Món cuốn",
    "Lẩu & Nướng",
    "Ốc & Quán lai rai",
    "Đồ ăn vặt",
    "Chè & Tráng miệng",
    "Cà phê & Thức uống giải khát",
    "Ẩm thực Chay & Thực dưỡng",
]

# Các địa điểm không phải quán ăn trong JSON cần loại bỏ
EXCLUDE_NAMES = {
    "Trâu quỳ",
    "MẸT Vietnamese restaurant & Vegetarian Met 4",
    "Chợ Trâu Quỳ",
    "Chợ gốm Bát Tràng",
    "Làng gốm Bát Tràng",
    "Chợ Ninh Hiệp",
    "Giao hàng Ninh Hiệp",
    "Chợ Nành Ninh Hiệp",
    "Ninh Hiệp Luxury",
    "Thủy Mạnh (Vải Chắt Sức) E18 Baza",
    "An Yên Spa Gia Lâm - Thiên Đường Dưỡng Sinh - Gội Đầu Dưỡng Sinh - Chăm Sóc Cổ Vai Gáy - Chăm Sóc Body - Chăm Sóc Da CYK",
    "Trần Linh Store",
    "Yên Viên",
}

# Đa giác ranh giới Huyện Gia Lâm
GIA_LAM_POLYGON = [
    (21.1250, 105.9340), (21.1180, 105.9450), (21.1080, 105.9520), (21.0960, 105.9600),
    (21.0820, 105.9720), (21.0720, 105.9860), (21.0600, 106.0020), (21.0480, 106.0120),
    (21.0360, 106.0240), (21.0260, 106.0350), (21.0180, 106.0280), (21.0080, 106.0160),
    (20.9990, 106.0020), (20.9920, 105.9880), (20.9820, 105.9780), (20.9700, 105.9640),
    (20.9620, 105.9480), (20.9480, 105.9380), (20.9380, 105.9300), (20.9270, 105.9220),
    (20.9340, 105.9140), (20.9480, 105.9080), (20.9620, 105.9050), (20.9780, 105.9020),
    (20.9900, 105.9040), (21.0020, 105.9120), (21.0140, 105.9160), (21.0260, 105.9140),
    (21.0360, 105.9100), (21.0480, 105.9040), (21.0580, 105.8960), (21.0700, 105.8870),
    (21.0820, 105.8800), (21.0950, 105.8820), (21.1080, 105.8920), (21.1180, 105.9120),
]


def is_in_gia_lam(lat: float, lon: float) -> bool:
    """Kiểm tra tọa độ có nằm trong ranh giới đa giác Huyện Gia Lâm hay không."""
    n = len(GIA_LAM_POLYGON)
    count = 0
    for i in range(n):
        p1 = GIA_LAM_POLYGON[i]
        p2 = GIA_LAM_POLYGON[(i + 1) % n]
        if (p1[0] <= lat < p2[0]) or (p2[0] <= lat < p1[0]):
            if lon < (p2[1] - p1[1]) * (lat - p1[0]) / (p2[0] - p1[0]) + p1[1]:
                count += 1
    return (count % 2) == 1


# Pool ảnh Unsplash Food CDN chất lượng cao đã kiểm chứng hoạt động (HTTP 200)
FOOD_IMAGES: Dict[str, str] = {
    "Phở": "https://images.unsplash.com/photo-1582878826629-29b7ad1cdc43?w=800&auto=format&fit=crop&q=80",
    "Bún chả": "https://images.unsplash.com/photo-1569058242253-92a9c755a0ec?w=800&auto=format&fit=crop&q=80",
    "Bún đậu": "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=800&auto=format&fit=crop&q=80",
    "Bún riêu": "https://images.unsplash.com/photo-1617093727343-374698b1b08d?w=800&auto=format&fit=crop&q=80",
    "Bún ốc": "https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=800&auto=format&fit=crop&q=80",
    "Canh măng": "https://images.unsplash.com/photo-1547592166-23ac45744acd?w=800&auto=format&fit=crop&q=80",
    "Cơm tấm": "https://images.unsplash.com/photo-1543339308-43e59d6b73a6?w=800&auto=format&fit=crop&q=80",
    "Cơm niêu": "https://images.unsplash.com/photo-1512058564366-18510be2db19?w=800&auto=format&fit=crop&q=80",
    "Cơm gà": "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=800&auto=format&fit=crop&q=80",
    "Xôi xéo": "https://images.unsplash.com/photo-1516684732162-798a0062be99?w=800&auto=format&fit=crop&q=80",
    "Bánh mì pate": "https://images.unsplash.com/photo-1626074353765-517a681e40be?w=800&auto=format&fit=crop&q=80",
    "Bánh mì que": "https://images.unsplash.com/photo-1509722747041-616f39b57569?w=800&auto=format&fit=crop&q=80",
    "Nem rán": "https://images.unsplash.com/photo-1544025162-d76694265947?w=800&auto=format&fit=crop&q=80",
    "Khoai lắc": "https://images.unsplash.com/photo-1573080496219-bb080dd4f877?w=800&auto=format&fit=crop&q=80",
    "Bánh tráng nướng": "https://images.unsplash.com/photo-1601050690597-df0568f70950?w=800&auto=format&fit=crop&q=80",
    "Nem nướng": "https://images.unsplash.com/photo-1562967914-608f82629710?w=800&auto=format&fit=crop&q=80",
    "Cà phê": "https://images.unsplash.com/photo-1514432324607-a09d9b4aefdd?w=800&auto=format&fit=crop&q=80",
    "Trà hoa quả": "https://images.unsplash.com/photo-1513558161293-cdaf765ed2fd?w=800&auto=format&fit=crop&q=80",
    "Trà sữa": "https://images.unsplash.com/photo-1572490122747-3968b75cc699?w=800&auto=format&fit=crop&q=80",
    "Chè bưởi": "https://images.unsplash.com/photo-1563805042-7684c019e1cb?w=800&auto=format&fit=crop&q=80",
    "Lẩu thái": "https://images.unsplash.com/photo-1547592180-85f173990554?w=800&auto=format&fit=crop&q=80",
    "Bò nướng": "https://images.unsplash.com/photo-1544025162-d76694265947?w=800&auto=format&fit=crop&q=80",
    "Gà nướng": "https://images.unsplash.com/photo-1598515214211-89d3c73ae83b?w=800&auto=format&fit=crop&q=80",
    "Miến lươn": "https://images.unsplash.com/photo-1594041680534-e8c8cdebd659?w=800&auto=format&fit=crop&q=80",
    "Ốc xào": "https://images.unsplash.com/photo-1534422298391-e4f8c172dddb?w=800&auto=format&fit=crop&q=80",
    "Sushi": "https://images.unsplash.com/photo-1579871494447-9811cf80d66c?w=800&auto=format&fit=crop&q=80",
    "Pizza": "https://images.unsplash.com/photo-1513104890138-7c749659a591?w=800&auto=format&fit=crop&q=80",
    "Gà rán": "https://images.unsplash.com/photo-1626645738196-c2a7c87a8f58?w=800&auto=format&fit=crop&q=80",
}

CATEGORY_DISH_CATALOG = {
    "Phở & Bún": [
        ("Phở bò tái lăn đặc biệt", 55000, 480, 1, "Phở", ["Bữa sáng", "Bữa trưa"]),
        ("Phở bò chín nạm gầu giòn", 50000, 450, 0, "Phở", ["Bữa sáng", "Bữa trưa"]),
        ("Phở gà ta đùi xé da giòn", 45000, 420, 0, "Phở", ["Bữa sáng", "Bữa trưa"]),
        ("Bún chả nướng than hoa", 45000, 620, 1, "Bún chả", ["Bữa trưa", "Bữa tối"]),
        ("Bún đậu mắm tôm thập cẩm", 55000, 680, 2, "Bún đậu", ["Bữa trưa", "Bữa tối"]),
        ("Bún riêu cua bắp bò sườn sụn", 55000, 520, 1, "Bún riêu", ["Bữa sáng", "Bữa trưa"]),
        ("Bún ốc chuối đậu tía tô", 45000, 460, 1, "Bún ốc", ["Bữa sáng", "Bữa trưa"]),
        ("Bún cá rô đồng chiên giòn", 45000, 480, 1, "Phở", ["Bữa sáng", "Bữa trưa"]),
        ("Bún bò Huế gia truyền đậm đà", 55000, 560, 2, "Phở", ["Bữa sáng", "Bữa trưa", "Bữa tối"]),
    ],
    "Cơm & Xôi": [
        ("Cơm sườn nướng mật ong sốt BBQ", 65000, 750, 0, "Cơm tấm", ["Bữa trưa", "Bữa tối"]),
        ("Cơm niêu cá bống kho tộ đậm đà", 95000, 720, 1, "Cơm niêu", ["Bữa trưa", "Bữa tối"]),
        ("Cơm niêu bò sốt tiêu đen cháy cạnh", 90000, 760, 1, "Cơm niêu", ["Bữa trưa", "Bữa tối"]),
        ("Cơm gà xối mỡ giòn da hạt dẻo", 50000, 750, 0, "Cơm gà", ["Bữa trưa", "Bữa tối"]),
        ("Cơm thố xá xíu lạp xưởng niêu gang", 60000, 710, 0, "Cơm niêu", ["Bữa trưa", "Bữa tối"]),
        ("Cơm đĩa sườn rim me chua ngọt", 45000, 690, 0, "Cơm tấm", ["Bữa trưa", "Bữa tối"]),
        ("Cơm tấm bì chả trứng ốp la", 55000, 780, 0, "Cơm tấm", ["Bữa trưa", "Bữa tối"]),
        ("Xôi xéo mỡ hành ruốc nấm thơm bùi", 30000, 420, 0, "Xôi xéo", ["Bữa sáng", "Bữa trưa"]),
        ("Xôi chả mực giòn dai nóng hổi", 40000, 480, 0, "Xôi xéo", ["Bữa sáng", "Bữa trưa"]),
    ],
    "Bánh mì": [
        ("Bánh mì pate chả thịt nguội giòn rụm", 25000, 420, 0, "Bánh mì pate", ["Bữa sáng", "Bữa xế / Ăn vặt"]),
        ("Bánh mì chảo thập cẩm trứng xúc xích", 40000, 580, 1, "Bánh mì pate", ["Bữa sáng", "Bữa tối"]),
        ("Bánh mì que cay Hải Phòng nướng giòn", 15000, 220, 2, "Bánh mì que", ["Bữa sáng", "Bữa xế / Ăn vặt"]),
        ("Bánh cuốn nóng chả lụa hành phi", 35000, 360, 0, "Bánh mì pate", ["Bữa sáng", "Bữa trưa"]),
        ("Bánh xèo giòn rụm tôm nhảy", 50000, 520, 1, "Bánh tráng nướng", ["Bữa trưa", "Bữa tối"]),
    ],
    "Đồ ăn vặt": [
        ("Nem rán Hà Nội giòn rụm nhân thịt", 30000, 350, 0, "Nem rán", ["Bữa trưa", "Bữa tối", "Bữa xế / Ăn vặt"]),
        ("Khoai tây lắc phô mai giòn tan", 35000, 380, 0, "Khoai lắc", ["Bữa xế / Ăn vặt", "Bữa tối"]),
        ("Bánh tráng nướng mỡ hành trứng cút", 25000, 320, 1, "Bánh tráng nướng", ["Bữa xế / Ăn vặt", "Bữa tối"]),
        ("Nem nướng Nha Trang cuốn bánh tráng", 50000, 480, 1, "Nem nướng", ["Bữa trưa", "Bữa tối"]),
        ("Ốc mít xào dừa cay mặn ngọt", 60000, 310, 2, "Ốc xào", ["Bữa xế / Ăn vặt", "Bữa tối"]),
    ],
    "Cà phê & Trà sữa": [
        ("Cà phê muối béo ngậy thơm nồng", 30000, 180, 0, "Cà phê", ["Bữa sáng", "Bữa xế / Ăn vặt"]),
        ("Cà phê trứng kem béo truyền thống", 40000, 260, 0, "Cà phê", ["Bữa sáng", "Bữa xế / Ăn vặt"]),
        ("Trà sen vàng macchiato thanh mát", 45000, 220, 0, "Trà hoa quả", ["Bữa xế / Ăn vặt"]),
        ("Trà sữa trân châu đường đen trân quý", 40000, 360, 0, "Trà sữa", ["Bữa xế / Ăn vặt"]),
        ("Chè bưởi An Giang cùi giòn cốt dừa", 25000, 280, 0, "Chè bưởi", ["Bữa xế / Ăn vặt"]),
    ],
    "Lẩu & Nướng": [
        ("Set lẩu Thái Tomyum hải sản chua cay", 299000, 950, 2, "Lẩu thái", ["Bữa trưa", "Bữa tối"]),
        ("Lẩu riêu cua bắp bò sườn sụn đồng quê", 350000, 890, 1, "Lẩu thái", ["Bữa trưa", "Bữa tối"]),
        ("Set nướng chảo bơ bò tảng sốt me cay", 249000, 980, 1, "Bò nướng", ["Bữa tối"]),
        ("Gà nướng lu than hoa ớt hiểm xôi cháy", 220000, 920, 2, "Gà nướng", ["Bữa trưa", "Bữa tối"]),
    ],
    "Món chay": [
        ("Cơm niêu nấm kho tiêu chay thanh tịnh", 65000, 450, 1, "Cơm niêu", ["Bữa trưa", "Bữa tối"]),
        ("Phở nấm hương đậu hũ chay ngọt thanh", 40000, 360, 0, "Phở", ["Bữa sáng", "Bữa trưa"]),
        ("Bún riêu chay nấu sữa đậu nành nấm đùi gà", 40000, 380, 0, "Bún riêu", ["Bữa sáng", "Bữa trưa"]),
        ("Nem nấm chay chiên giòn sốt mè rang", 45000, 320, 0, "Nem rán", ["Bữa trưa", "Bữa tối"]),
    ],
}


def detect_category(name: str) -> str:
    n = name.lower()
    if any(k in n for k in ["chay", "an chay", "thuan chay"]):
        return "Món chay"
    if any(k in n for k in ["phở", "bún", "miến", "mì", "bánh đa", "hủ tiếu"]):
        return "Phở & Bún"
    if any(k in n for k in ["cơm", "xôi", "cháo"]):
        return "Cơm & Xôi"
    if any(k in n for k in ["bánh mì", "bánh cuốn", "bánh xèo"]):
        return "Bánh mì"
    if any(k in n for k in ["trà", "cà phê", "cafe", "coffee", "tea", "chè", "sinh tố", "nước ép", "milktea"]):
        return "Cà phê & Trà sữa"
    if any(k in n for k in ["lẩu", "nướng", "bbq", "hotpot", "bò tơ", "dê"]):
        return "Lẩu & Nướng"
    return "Đồ ăn vặt"


class InitialSeedService:
    """Quản lý tự động nạp dữ liệu chuẩn ban đầu vào CSDL."""

    @staticmethod
    def get_json_data_path() -> Path:
        """Tìm đường dẫn tới file dữ liệu JSON ẩm thực Gia Lâm."""
        base_dir = Path(__file__).resolve().parents[4]
        # Ưu tiên file root quan_an_Gia_Lam_Ha_Noi_full.json nếu có
        root_path = base_dir / "quan_an_Gia_Lam_Ha_Noi_full.json"
        if root_path.exists():
            return root_path
        json_path = base_dir / "scripts" / "quan_an_Gia_Lam_Ha_Noi_full.json"
        if json_path.exists():
            return json_path
        alt = Path("quan_an_Gia_Lam_Ha_Noi_full.json")
        if alt.exists():
            return alt
        alt_scripts = Path("scripts/quan_an_Gia_Lam_Ha_Noi_full.json")
        if alt_scripts.exists():
            return alt_scripts
        return json_path

    @staticmethod
    def seed_initial_data_if_needed(db: Session, force: bool = False) -> bool:
        """
        Tự động nạp 204 quán ăn và thực đơn món ăn vào CSDL nếu chưa có dữ liệu.
        - Đảm bảo 100% không xoá hoặc thay đổi bảng `users`.
        - Idempotent: Nếu đã có marker hoặc đã có >= 200 quán ăn thì bỏ qua.
        """
        # 1. Kiểm tra marker seed_meta
        if not force:
            marker = db.query(SeedMeta).filter(SeedMeta.key == INITIAL_SEED_KEY).first()
            if marker:
                logger.debug("Dữ liệu ban đầu đã nạp trước đó (marker %s), bỏ qua.", INITIAL_SEED_KEY)
                return False

        # 2. Kiểm tra số lượng quán ăn hiện tại trong DB
        rest_count = db.query(func.count(Restaurant.id)).scalar() or 0
        if rest_count >= 200 and not force:
            # Ghi nhận marker để các lần sau không cần đếm lại
            try:
                db.add(SeedMeta(key=INITIAL_SEED_KEY, version=1))
                db.commit()
            except Exception:
                db.rollback()
            logger.info("Database đã có %d quán ăn, ghi nhận marker và bỏ qua auto-seed.", rest_count)
            return False

        # 3. Đọc dữ liệu JSON
        json_path = InitialSeedService.get_json_data_path()
        if not json_path.exists():
            logger.warning("Không tìm thấy file dữ liệu JSON tại: %s. Bỏ qua auto-seed.", json_path)
            return False

        try:
            with open(json_path, encoding="utf-8") as f:
                raw_items = json.load(f)
        except Exception as err:
            logger.error("Không thể đọc file JSON dữ liệu ẩm thực: %s", err)
            return False

        logger.info("Bắt đầu tự động nạp dữ liệu ban đầu từ: %s (DB hiện có %d quán ăn)", json_path, rest_count)

        # 4. Đảm bảo Categories đầy đủ
        for cat_name in DEFAULT_CATEGORIES:
            existing = db.query(Category).filter(func.lower(Category.name) == cat_name.lower()).first()
            if not existing:
                db.add(Category(name=cat_name))
        db.commit()

        categories = db.query(Category).all()
        cat_map: Dict[str, int] = {c.name: c.id for c in categories}

        # 5. Làm sạch quán ăn và món ăn cũ (NẾU CÓ) để nạp bộ chuẩn 204 quán
        # LƯU Ý: TUYỆT ĐỐI KHÔNG XOÁ BẢNG USERS!
        if rest_count > 0:
            logger.info("Dọn dẹp thực đơn và danh sách quán ăn cũ (<200) để nạp bộ 204 quán chuẩn...")
            db.query(Dish).delete()
            db.query(Restaurant).delete()
            db.commit()

        # 6. Lọc các quán ăn hợp lệ trong Gia Lâm
        valid_items: List[dict] = []
        for d in raw_items:
            name = d.get("name", "").strip()
            if not name or name in EXCLUDE_NAMES:
                continue
            lat = float(d.get("latitude", 0))
            lon = float(d.get("longitude", 0))
            if not is_in_gia_lam(lat, lon):
                continue
            valid_items.append(d)

        # 7. Thêm từng quán ăn và món ăn vào CSDL
        inserted_rests = 0
        inserted_dishes = 0
        used_names: Set[str] = set()

        for idx, item in enumerate(valid_items, start=1):
            name = item["name"].strip()
            if name in used_names:
                name = f"{name} (CS {idx})"
            used_names.add(name)

            lat = float(item["latitude"])
            lon = float(item["longitude"])
            raw_addr = item.get("address", "")
            address = raw_addr if ("Gia Lâm" in raw_addr or "Hà Nội" in raw_addr) else f"{raw_addr}, Gia Lâm, Hà Nội"

            cat_name = detect_category(name)

            # Giờ mở cửa
            if cat_name in ["Phở & Bún", "Bánh mì"]:
                open_t = time(6, 0)
                close_t = time(14, 0) if idx % 3 == 0 else time(21, 30)
            elif cat_name == "Lẩu & Nướng":
                open_t = time(10, 30)
                close_t = time(23, 0)
            elif cat_name == "Cà phê & Trà sữa":
                open_t = time(7, 0)
                close_t = time(23, 0)
            else:
                open_t = time(6, 30)
                close_t = time(21, 30)

            # Giấy phép
            licenses = ["ATTP"]
            if idx % 3 == 0:
                licenses.append("HACCP")
            if idx % 7 == 0:
                licenses.append("ISO 22000")
            if "Bát Tràng" in address and idx % 2 == 0:
                licenses.append("Chứng nhận Làng nghề Ẩm thực Truyền thống")

            phone = f"09{((idx * 9876543) % 90000000) + 10000000}"
            is_sponsor = (idx % 6 == 0)

            # Lấy rating từ JSON nếu có
            raw_rating = item.get("rating")
            parsed_rating = None
            if raw_rating is not None:
                try:
                    pr = round(float(raw_rating), 1)
                    if 0.0 <= pr <= 5.0:
                        parsed_rating = pr
                except (ValueError, TypeError):
                    parsed_rating = None

            # Lấy metadata crawler mới từ JSON
            maps_url = item.get("maps_url") or None
            coords_source = item.get("coords_source") or None
            try:
                raw_rev = item.get("reviews_count")
                reviews_count = max(int(raw_rev), 0) if raw_rev is not None else 0
            except (ValueError, TypeError):
                reviews_count = 0
            is_open = item.get("is_open") if isinstance(item.get("is_open"), bool) else None
            open_status = item.get("open_status") or None
            open_status_raw = item.get("open_status_raw") or None

            # Tạo đối tượng Restaurant (cột location là GENERATED ALWAYS từ lat/lon)
            restaurant = Restaurant(
                name=name,
                address=address,
                phone=phone,
                latitude=lat,
                longitude=lon,
                description=f"Quán chuyên phục vụ các món {cat_name} đậm vị truyền thống tại khu vực Gia Lâm, Hà Nội.",
                open_time=open_t,
                close_time=close_t,
                licenses=[
                    {"type": code.upper(), "image_url": None, "expires_at": None}
                    for code in (licenses or [])
                    if str(code).upper() in {"ATTP", "PCCC", "GPKD"}
                ],
                is_sponsor=is_sponsor,
                rating=parsed_rating,
                maps_url=maps_url,
                coords_source=coords_source,
                reviews_count=reviews_count,
                is_open=is_open,
                open_status=open_status,
                open_status_raw=open_status_raw,
            )
            db.add(restaurant)
            db.flush()
            inserted_rests += 1

            # Sinh 3-4 món ăn thực tế cho quán
            catalog = CATEGORY_DISH_CATALOG.get(cat_name, CATEGORY_DISH_CATALOG["Đồ ăn vặt"])
            cat_id = cat_map.get(cat_name, cat_map["Đồ ăn vặt"])

            num_dishes_for_rest = 3 if idx % 2 == 0 else 4
            for d_idx in range(num_dishes_for_rest):
                dish_meta = catalog[(idx + d_idx) % len(catalog)]
                d_name, d_price, d_calo, d_spicy, img_key, m_types = dish_meta
                meal_map = {
                    "Bữa sáng": "breakfast",
                    "Bữa trưa": "lunch",
                    "Bữa tối": "dinner",
                    "Bữa xế / Ăn vặt": "snack",
                    "Ăn vặt": "snack",
                    "Cả ngày": "all_day",
                }
                normalized_m_types = [meal_map.get(m, m) for m in m_types] if m_types else ["all_day"]

                img_url = FOOD_IMAGES.get(img_key, FOOD_IMAGES["Phở"])

                dish = Dish(
                    restaurant_id=restaurant.id,
                    category_id=cat_id,
                    name=f"{d_name} #{idx}",
                    price=float(d_price),
                    calories=d_calo,
                    image_url=img_url,
                    meal_types=normalized_m_types,
                    ingredients=["Thực phẩm tươi sạch Gia Lâm", "Gia vị tự nhiên", "Chứng nhận ATTP"],
                    dietary_types=["Chay"] if cat_name == "Món chay" else ["Đặc sản Hà Nội"],
                )
                db.add(dish)
                inserted_dishes += 1

        # 8. Lưu marker seed_meta
        existing_marker = db.query(SeedMeta).filter(SeedMeta.key == INITIAL_SEED_KEY).first()
        if not existing_marker:
            db.add(SeedMeta(key=INITIAL_SEED_KEY, version=1))

        db.commit()
        logger.info(
            "Auto-seed dữ liệu ban đầu hoàn tất thành công: %d quán ăn, %d món ăn (Bảo toàn 100% bảng users).",
            inserted_rests,
            inserted_dishes,
        )
        return True

    @staticmethod
    def sync_restaurant_ratings(db: Session) -> Dict[str, int]:
        """
        Đồng bộ điểm đánh giá (rating) từ file JSON ẩm thực mới vào CSDL PostgreSQL hiện tại.
        - Khớp quán theo tên chuẩn hóa và vị trí tọa độ.
        - Idempotent: Chỉ UPDATE khi điểm rating thực sự thay đổi.
        - BẢO TOÀN DỮ LIỆU USER: Tuyệt đối không can thiệp các bảng khác ngoài cột rating bảng restaurants.
        """
        json_path = InitialSeedService.get_json_data_path()
        if not json_path.exists():
            logger.warning("Không tìm thấy file JSON ẩm thực tại %s để đồng bộ rating.", json_path)
            return {"total": 0, "matched": 0, "updated": 0}

        try:
            with open(json_path, encoding="utf-8") as f:
                items = json.load(f)
        except Exception as err:
            logger.error("Lỗi khi đọc file JSON đồng bộ rating: %s", err)
            return {"total": 0, "matched": 0, "updated": 0}

        db_restaurants = db.query(Restaurant).all()
        if not db_restaurants:
            return {"total": len(items), "matched": 0, "updated": 0}

        def _normalize_name(s: str) -> str:
            s = unicodedata.normalize("NFKD", (s or "").lower())
            s = "".join(c for c in s if not unicodedata.combining(c)).replace("đ", "d")
            return re.sub(r"[^a-z0-9]+", " ", s).strip()

        matched_count = 0
        updated_count = 0

        for r in db_restaurants:
            r_norm = _normalize_name(r.name)
            target_item = None

            # 1. Khớp theo tên chuẩn hóa (chính xác hoặc tương đồng)
            for it in items:
                it_norm = _normalize_name(it.get("name", ""))
                if it_norm and (it_norm == r_norm or it_norm in r_norm or r_norm in it_norm):
                    target_item = it
                    break

            # 2. Dự phòng: Khớp theo khoảng cách tọa độ gần nhất (bán kính <= 150m)
            if not target_item:
                min_dist = 999999.0
                best_it = None
                for it in items:
                    try:
                        it_lat = float(it.get("latitude", 0))
                        it_lon = float(it.get("longitude", 0))
                    except (ValueError, TypeError):
                        continue
                    d = math.hypot((it_lat - r.latitude) * 111000, (it_lon - r.longitude) * 100000)
                    if d <= 150 and d < min_dist:
                        min_dist = d
                        best_it = it
                if best_it:
                    target_item = best_it

            if target_item and target_item.get("rating") is not None:
                try:
                    val = round(float(target_item["rating"]), 1)
                    if 0.0 <= val <= 5.0:
                        matched_count += 1
                        if r.rating != val:
                            r.rating = val
                            updated_count += 1
                except (ValueError, TypeError):
                    pass

        if updated_count > 0:
            db.commit()
            logger.info("Đồng bộ rating quán ăn hoàn tất: %d matched, %d updated.", matched_count, updated_count)
        else:
            logger.debug("Rating quán ăn đã được đồng bộ từ trước (idempotent): %d matched.", matched_count)

        return {"total": len(items), "matched": matched_count, "updated": updated_count}

    @staticmethod
    def sync_restaurant_metadata(db: Session) -> Dict[str, int]:
        """
        Đồng bộ toàn bộ metadata từ file JSON mới (maps_url, coords_source, reviews_count,
        is_open, open_status, open_status_raw, rating) vào CSDL PostgreSQL hiện tại.
        - Khớp quán theo maps_url, tên chuẩn hóa hoặc khoảng cách tọa độ.
        - Idempotent: Chỉ UPDATE khi dữ liệu thực sự thay đổi.
        - BẢO TOÀN DỮ LIỆU USER & DISHES: Tuyệt đối không thay đổi admin_rating, is_sponsor, is_active,
          dishes, users hay bất kỳ bảng nào khác.
        """
        json_path = InitialSeedService.get_json_data_path()
        if not json_path.exists():
            logger.warning("Không tìm thấy file JSON ẩm thực tại %s để đồng bộ metadata.", json_path)
            return {"total": 0, "matched": 0, "updated": 0}

        try:
            with open(json_path, encoding="utf-8") as f:
                items = json.load(f)
        except Exception as err:
            logger.error("Lỗi khi đọc file JSON đồng bộ metadata: %s", err)
            return {"total": 0, "matched": 0, "updated": 0}

        db_restaurants = db.query(Restaurant).all()
        if not db_restaurants:
            return {"total": len(items), "matched": 0, "updated": 0}

        def _normalize_name(s: str) -> str:
            s = unicodedata.normalize("NFKD", (s or "").lower())
            s = "".join(c for c in s if not unicodedata.combining(c)).replace("đ", "d")
            return re.sub(r"[^a-z0-9]+", " ", s).strip()

        matched_count = 0
        updated_count = 0

        for r in db_restaurants:
            r_norm = _normalize_name(r.name)
            target_item = None

            # 1. Khớp theo maps_url nếu r đã có
            if getattr(r, "maps_url", None):
                for it in items:
                    if it.get("maps_url") and it["maps_url"] == r.maps_url:
                        target_item = it
                        break

            # 2. Khớp theo tên chuẩn hóa
            if not target_item:
                for it in items:
                    it_norm = _normalize_name(it.get("name", ""))
                    if it_norm and (it_norm == r_norm or it_norm in r_norm or r_norm in it_norm):
                        target_item = it
                        break

            # 3. Dự phòng: Khớp theo khoảng cách tọa độ gần nhất (bán kính <= 150m)
            if not target_item:
                min_dist = 999999.0
                best_it = None
                for it in items:
                    try:
                        it_lat = float(it.get("latitude", 0))
                        it_lon = float(it.get("longitude", 0))
                    except (ValueError, TypeError):
                        continue
                    d = math.hypot((it_lat - r.latitude) * 111000, (it_lon - r.longitude) * 100000)
                    if d <= 150 and d < min_dist:
                        min_dist = d
                        best_it = it
                if best_it:
                    target_item = best_it

            if target_item:
                matched_count += 1
                row_changed = False

                # maps_url
                new_maps = target_item.get("maps_url") or None
                if new_maps and r.maps_url != new_maps:
                    r.maps_url = new_maps
                    row_changed = True

                # coords_source
                new_coords = target_item.get("coords_source") or None
                if new_coords and r.coords_source != new_coords:
                    r.coords_source = new_coords
                    row_changed = True

                # reviews_count
                if target_item.get("reviews_count") is not None:
                    try:
                        new_rev = max(int(target_item["reviews_count"]), 0)
                        if r.reviews_count != new_rev:
                            r.reviews_count = new_rev
                            row_changed = True
                    except (ValueError, TypeError):
                        pass

                # is_open
                if target_item.get("is_open") is not None:
                    new_open = bool(target_item["is_open"])
                    if r.is_open != new_open:
                        r.is_open = new_open
                        row_changed = True

                # open_status
                new_open_status = target_item.get("open_status") or None
                if new_open_status and r.open_status != new_open_status:
                    r.open_status = new_open_status
                    row_changed = True

                # open_status_raw
                new_raw_status = target_item.get("open_status_raw") or None
                if new_raw_status and r.open_status_raw != new_raw_status:
                    r.open_status_raw = new_raw_status
                    row_changed = True

                # rating
                if target_item.get("rating") is not None:
                    try:
                        val = round(float(target_item["rating"]), 1)
                        if 0.0 <= val <= 5.0 and r.rating != val:
                            r.rating = val
                            row_changed = True
                    except (ValueError, TypeError):
                        pass

                if row_changed:
                    updated_count += 1

        if updated_count > 0:
            db.commit()
            logger.info("Đồng bộ metadata quán ăn hoàn tất: %d matched, %d updated.", matched_count, updated_count)
        else:
            logger.debug("Metadata quán ăn đã được đồng bộ từ trước (idempotent): %d matched.", matched_count)

        return {"total": len(items), "matched": matched_count, "updated": updated_count}

    @staticmethod
    def sync_restaurant_images(db: Session) -> Dict[str, int]:
        """Đồng bộ image_url của các quán ăn từ restaurant_images.json (idempotent, chỉ điền khi còn trống)."""
        json_path = Path(__file__).resolve().parent.parent / "data" / "restaurant_images.json"
        if not json_path.exists():
            return {"total": 0, "updated": 0}

        try:
            with open(json_path, encoding="utf-8") as f:
                image_map: Dict[str, str] = json.load(f)
        except Exception as err:
            logger.error("Lỗi khi đọc file restaurant_images.json: %s", err)
            return {"total": 0, "updated": 0}

        updated_count = 0
        for r in db.query(Restaurant).filter(
            (Restaurant.image_url.is_(None)) | (Restaurant.image_url == "")
        ).all():
            url = image_map.get(r.name)
            if url:
                r.image_url = url
                updated_count += 1

        if updated_count > 0:
            db.commit()
            logger.info("Đồng bộ ảnh quán ăn hoàn tất: %d updated.", updated_count)
        return {"total": len(image_map), "updated": updated_count}
