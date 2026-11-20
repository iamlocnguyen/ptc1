"""Bộ kiểm thử đơn vị cho thuật toán chọn món đặc trưng và đồng bộ ảnh quán ăn (REQ-031).
Quét đầy đủ các trường hợp Happy Path và Danh mục case SAI (S1, S2, S6, S7).
"""

import pytest
from server.app.models.restaurant import Restaurant
from server.app.models.dish import Dish
from server.app.services.restaurant_signature_service import (
    pick_signature_dish,
    normalize_vietnamese_text,
    extract_tokens,
    is_valid_image_url,
    sync_all_restaurant_signature_images,
)


def test_normalize_vietnamese_text():
    assert normalize_vietnamese_text("BÚN ĐẬU KIỀU GIA") == "bun dau kieu gia"
    assert normalize_vietnamese_text("Phở Bò Tái Lăn ĐẶC BIỆT!") == "pho bo tai lan dac biet"
    assert normalize_vietnamese_text("") == ""
    assert normalize_vietnamese_text(None) == ""


def test_extract_tokens():
    tokens = extract_tokens("Quán Bún Đậu Kiều Gia Hà Nội Cơ Sở 1")
    # Stop words như 'quán', 'hà', 'nội', 'cơ', 'sở', '1' bị loại bỏ
    assert "bun" in tokens
    assert "dau" in tokens
    assert "kieu" in tokens
    assert "gia" in tokens
    assert "quan" not in tokens
    assert "ha" not in tokens


def test_is_valid_image_url():
    assert is_valid_image_url("https://images.unsplash.com/photo-123") is True
    assert is_valid_image_url("http://example.com/pic.jpg") is True
    assert is_valid_image_url("   https://example.com/pic.jpg   ") is True
    # Case SAI (S2): Sai định dạng / không có scheme http
    assert is_valid_image_url(None) is False
    assert is_valid_image_url("") is False
    assert is_valid_image_url("   ") is False
    assert is_valid_image_url("ftp://example.com/pic.jpg") is False
    assert is_valid_image_url("file:///local/path.jpg") is False


# ============================================================================
# NHÓM HAPPY PATH: So khớp đúng món đặc trưng theo tên quán
# ============================================================================

def test_pick_signature_dish_bun_dau():
    r = Restaurant(id=1, name="BÚN ĐẬU KIỀU GIA", address="Số 65 Trường Chinh", latitude=21.0, longitude=105.0)
    d1 = Dish(id=10, restaurant_id=1, name="Chả cốm Hà Nội chiên giòn", price=30000, category="Đồ ăn vặt", image_url="https://img.com/chacom.jpg")
    d2 = Dish(id=11, restaurant_id=1, name="Mẹt bún đậu mắm tôm thập cẩm đặc biệt", price=55000, category="Phở & Bún", image_url="https://img.com/bundau.jpg")
    d3 = Dish(id=12, restaurant_id=1, name="Trà đá giải nhiệt", price=5000, category="Đồ uống", image_url="https://img.com/trada.jpg")

    best = pick_signature_dish(r, [d1, d2, d3])
    assert best is not None
    assert best.id == 11
    assert "Mẹt bún đậu" in best.name


def test_pick_signature_dish_lau_nuong():
    r = Restaurant(id=2, name="Lẩu Nướng 3S", address="Số 182 Trường Chinh", latitude=21.0, longitude=105.0)
    d1 = Dish(id=20, restaurant_id=2, name="Nấm kim châm gọi thêm", price=15000, category="Món ăn kèm", image_url="https://img.com/nam.jpg")
    d2 = Dish(id=21, restaurant_id=2, name="Set lẩu Thái Tomyum hải sản chua cay", price=199000, category="Lẩu & Nướng", image_url="https://img.com/lauthai.jpg")
    d3 = Dish(id=22, restaurant_id=2, name="Coca Cola lon", price=15000, category="Đồ uống", image_url="https://img.com/coca.jpg")

    best = pick_signature_dish(r, [d1, d2, d3])
    assert best is not None
    assert best.id == 21
    assert "lẩu Thái" in best.name


def test_pick_signature_dish_pho():
    r = Restaurant(id=3, name="Tiệm Ăn Phở Cồ Gia Truyền", address="Gia Lâm", latitude=21.0, longitude=105.0)
    d1 = Dish(id=30, restaurant_id=3, name="Quẩy giòn ăn kèm", price=10000, category="Đồ ăn vặt", image_url="https://img.com/quay.jpg")
    d2 = Dish(id=31, restaurant_id=3, name="Phở bò tái lăn đặc biệt", price=50000, category="Phở & Bún", image_url="https://img.com/phobo.jpg")

    best = pick_signature_dish(r, [d1, d2])
    assert best is not None
    assert best.id == 31
    assert "Phở bò" in best.name


def test_pick_signature_dish_dessert():
    r = Restaurant(id=4, name="Soymel Dessert Trâu Quỳ", address="Gia Lâm", latitude=21.0, longitude=105.0)
    d1 = Dish(id=40, restaurant_id=4, name="Chè bưởi An Giang cùi giòn cốt dừa", price=25000, category="Đồ uống", image_url="https://img.com/che.jpg")
    d2 = Dish(id=41, restaurant_id=4, name="Sữa chua mít nếp cẩm", price=28000, category="Đồ uống", image_url="https://img.com/suachua.jpg")

    best = pick_signature_dish(r, [d1, d2])
    assert best is not None
    # Đối với quán chè/dessert, đồ ngọt không bị phạt điểm và chọn món giá/điểm cao
    assert best.id in [40, 41]


# ============================================================================
# NHÓM CASE SAI: Quét S1, S2, S6, S7
# ============================================================================

def test_s1_empty_dishes():
    """S1 — Input thiếu/rỗng: Quán không có món ăn nào."""
    r = Restaurant(id=5, name="Quán Không Món", address="Gia Lâm", latitude=21.0, longitude=105.0)
    assert pick_signature_dish(r, []) is None


def test_s1_s2_dishes_without_valid_image():
    """S1/S2 — Món ăn có image_url là None, rỗng hoặc scheme lạ."""
    r = Restaurant(id=6, name="Quán Ảnh Lỗi", address="Gia Lâm", latitude=21.0, longitude=105.0)
    d1 = Dish(id=60, restaurant_id=6, name="Phở bò", price=50000, image_url=None)
    d2 = Dish(id=61, restaurant_id=6, name="Bún chả", price=45000, image_url="")
    d3 = Dish(id=62, restaurant_id=6, name="Cơm sườn", price=40000, image_url="file:///local.jpg")
    d4 = Dish(id=63, restaurant_id=6, name="Trà chanh", price=15000, image_url="https://img.com/tra.jpg")

    best = pick_signature_dish(r, [d1, d2, d3, d4])
    # d1, d2, d3 không có ảnh hợp lệ nên d4 là món duy nhất hợp lệ
    assert best is not None
    assert best.id == 63


def test_s6_side_dish_penalization():
    """S6 — Nghiệp vụ: Đảm bảo không bốc nhầm món phụ/đồ uống cho quán ăn chính."""
    r = Restaurant(id=7, name="Cơm Tấm Sài Gòn", address="Gia Lâm", latitude=21.0, longitude=105.0)
    # Trà đá có ID nhỏ hơn và xuất hiện trước
    d1 = Dish(id=70, restaurant_id=7, name="Trà đá Hà Nội", price=5000, category="Đồ uống", image_url="https://img.com/trada.jpg")
    d2 = Dish(id=71, restaurant_id=7, name="Cơm thêm bát", price=10000, category="Món ăn kèm", image_url="https://img.com/comthem.jpg")
    d3 = Dish(id=72, restaurant_id=7, name="Sườn nướng mật ong suất đặc biệt", price=55000, category="Cơm", image_url="https://img.com/suon.jpg")

    best = pick_signature_dish(r, [d1, d2, d3])
    assert best is not None
    assert best.id == 72
    assert "Sườn nướng" in best.name


def test_s7_sync_idempotency(db_session):
    """S7 — Đồng thời & Thứ tự: Chạy sync lần 2 với force_overwrite=False không ghi đè."""
    # Tạo quán test
    r = Restaurant(name="Quán Test Idempotency", address="Gia Lâm", latitude=21.0, longitude=105.0)
    db_session.add(r)
    db_session.flush()

    d = Dish(restaurant_id=r.id, name="Bún chả đặc biệt", price=40000, image_url="https://img.com/buncha.jpg")
    db_session.add(d)
    db_session.commit()

    # Lần 1: Cập nhật
    stats1 = sync_all_restaurant_signature_images(db_session, force_overwrite=False)
    assert stats1["updated"] >= 1
    db_session.refresh(r)
    assert r.image_url == "https://img.com/buncha.jpg"

    # Lần 2: Chạy lại, quán đã có ảnh nên bị skipped
    stats2 = sync_all_restaurant_signature_images(db_session, force_overwrite=False)
    assert stats2["updated"] == 0
    assert stats2["skipped"] >= 1
    db_session.refresh(r)
    assert r.image_url == "https://img.com/buncha.jpg"
