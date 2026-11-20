"""Test suite kiá»ƒm thá»­ cÆ¡ cháº¿ xÃ³a triá»‡t Ä‘á»ƒ áº£nh trÃ¹ng láº·p (Zero-Duplicate Image Policy).
Bao phá»§ Ä‘áº§y Ä‘á»§ cÃ¡c nhÃ³m ca kiá»ƒm thá»­ S1â€“S11:
- S1: TÃ­nh toÃ n váº¹n thuá»™c tÃ­nh mÃ³n Äƒn vÃ  quÃ¡n Äƒn sau deduplication.
- S2: Tuyá»‡t Ä‘á»‘i khÃ´ng cÃ²n báº¥t ká»³ URL áº£nh trÃ¹ng nÃ o trÃªn báº£ng dishes (0 duplicates).
- S3: Tuyá»‡t Ä‘á»‘i khÃ´ng cÃ²n báº¥t ká»³ URL áº£nh trÃ¹ng nÃ o trÃªn báº£ng restaurants (0 duplicates).
- S4: KhÃ´ng cÃ³ 2 quÃ¡n nÃ o dÃ¹ cÃ¹ng bÃ¡n 1 mÃ³n láº¡i dÃ¹ng chung 1 áº£nh (Cross-restaurant dish uniqueness).
- S5: KhÃ´ng cÃ³ 2 mÃ³n nÃ o trong cÃ¹ng 1 quÃ¡n dÃ¹ng chung 1 áº£nh (Intra-restaurant dish uniqueness).
- S6: TÃ­nh táº¥t Ä‘á»‹nh (Idempotency): Cháº¡y láº¡i deduplicate nhiá» u láº§n khÃ´ng lÃ m thay Ä‘á»•i dá»¯ liá»‡u.
- S7: MÃ´ phá» ng thÃªm áº£nh trÃ¹ng vÃ  xÃ¡c minh service xÃ³a báº£n sao, giá»¯ báº£n gá»‘c duy nháº¥t.
- S8: sync_all_restaurant_signature_images luÃ´n Ä‘áº£m báº£o tÃ­nh Ä‘á»™c báº£n (ensure_unique=True).
- S9: Serialization Pydantic schema (DishResponse) hoáº¡t Ä‘á»™ng chuáº©n khi image_url lÃ  None.
- S10: Serialization Pydantic schema (RestaurantResponse) hoáº¡t Ä‘á»™ng chuáº©n khi image_url lÃ  None.
- S11: An toÃ n giao dá»‹ch CSDL (Database transaction safety).
"""

import pytest
from sqlalchemy import func
from sqlalchemy.orm import Session

from server.app.db.session import SessionLocal
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.schemas.dish import DishResponse
from server.app.schemas.restaurant import RestaurantResponse
from server.app.services.image_deduplication_service import (
    ImageDeduplicationService,
    run_image_deduplication,
)
from server.app.services.restaurant_signature_service import (
    sync_all_restaurant_signature_images,
)


@pytest.fixture(scope="function")
def db_session():
    """Tạo DB session riêng biệt cho từng test case và tự động đóng/rollback."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def test_s1_dish_attributes_integrity_after_dedup(db_session: Session):
    """S1: Đảm bảo các thuộc tính món ăn (tên, giá, restaurant_id) nguyên vẹn."""
    dishes = db_session.query(Dish).filter(Dish.image_url.is_not(None)).all()
    assert len(dishes) > 0, "Phải có ít nhất 1 món ăn giữ lại ảnh độc bản"
    for d in dishes:
        assert d.name and len(d.name.strip()) > 0
        assert d.price is not None and d.price >= 0
        assert d.restaurant_id is not None


def test_s2_zero_duplicate_images_in_dishes(db_session: Session):
    """S2: Tuyệt đối không còn bất kỳ URL ảnh trùng nào trên bảng dishes."""
    dups = (
        db_session.query(Dish.image_url, func.count(Dish.id))
        .filter(Dish.image_url.is_not(None), Dish.image_url != "")
        .group_by(Dish.image_url)
        .having(func.count(Dish.id) > 1)
        .all()
    )
    assert len(dups) == 0, f"Vẫn còn {len(dups)} nhóm ảnh bị trùng trên bảng dishes: {dups}"


def test_s3_zero_duplicate_images_in_restaurants(db_session: Session):
    """S3: Tuyệt đối không còn bất kỳ URL ảnh trùng nào trên bảng restaurants."""
    dups = (
        db_session.query(Restaurant.image_url, func.count(Restaurant.id))
        .filter(Restaurant.image_url.is_not(None), Restaurant.image_url != "")
        .group_by(Restaurant.image_url)
        .having(func.count(Restaurant.id) > 1)
        .all()
    )
    assert len(dups) == 0, f"Vẫn còn {len(dups)} nhóm ảnh bị trùng trên bảng restaurants: {dups}"


def test_s4_cross_restaurant_dish_image_uniqueness(db_session: Session):
    """S4: Hai quán khác nhau không bao giờ dùng chung 1 ảnh món ăn."""
    dishes_with_img = (
        db_session.query(Dish.restaurant_id, Dish.image_url)
        .filter(Dish.image_url.is_not(None), Dish.image_url != "")
        .all()
    )
    seen_urls = {}
    for rest_id, url in dishes_with_img:
        if url in seen_urls:
            assert seen_urls[url] == rest_id, (
                f"Ảnh {url} bị dùng chung giữa 2 quán: {seen_urls[url]} và {rest_id}"
            )
        seen_urls[url] = rest_id


def test_s5_intra_restaurant_dish_image_uniqueness(db_session: Session):
    """S5: Trong cùng 1 quán, không có 2 món ăn nào dùng chung cùng 1 ảnh."""
    dishes_by_rest = (
        db_session.query(Dish.restaurant_id, Dish.image_url, func.count(Dish.id))
        .filter(Dish.image_url.is_not(None), Dish.image_url != "")
        .group_by(Dish.restaurant_id, Dish.image_url)
        .having(func.count(Dish.id) > 1)
        .all()
    )
    assert len(dishes_by_rest) == 0, "Phát hiện món trùng ảnh trong cùng 1 quán!"


def test_s6_idempotency_deduplication(db_session: Session):
    """S6: Tính tất định: Chạy lại deduplication lần nữa thì 0 bản ghi bị xóa thêm."""
    res = ImageDeduplicationService.deduplicate_all(db_session)
    assert res["dishes"]["duplicate_groups"] == 0
    assert res["dishes"]["dishes_cleared"] == 0
    assert res["restaurants"]["duplicate_groups"] == 0
    assert res["restaurants"]["restaurants_cleared"] == 0


def test_s7_simulated_duplicate_clearing(db_session: Session):
    """S7: Mô phỏng thêm dữ liệu trùng lặp và xác minh service xóa đúng các bản sao."""
    first_rest = db_session.query(Restaurant).first()
    assert first_rest is not None, "Cần có ít nhất 1 quán để test"

    test_url = "https://example.com/unique_test_food_image_123.jpg"
    d1 = Dish(
        restaurant_id=first_rest.id,
        name="Test Mon 1",
        price=30000,
        image_url=test_url,
    )
    d2 = Dish(
        restaurant_id=first_rest.id,
        name="Test Mon 2",
        price=35000,
        image_url=test_url,
    )
    db_session.add(d1)
    db_session.add(d2)
    db_session.commit()

    try:
        # Chạy deduplicate
        res = ImageDeduplicationService.deduplicate_dish_images(db_session)
        assert res["dishes_cleared"] >= 1

        db_session.refresh(d1)
        db_session.refresh(d2)

        # d1 (tạo trước với id nhỏ hơn) giữ ảnh, d2 bị xóa về None
        assert d1.image_url == test_url
        assert d2.image_url is None
    finally:
        # Dọn dẹp bản ghi test
        db_session.delete(d1)
        db_session.delete(d2)
        db_session.commit()


def test_s8_signature_sync_ensure_unique(db_session: Session):
    """S8: sync_all_restaurant_signature_images với ensure_unique=True không bao giờ tạo ảnh trùng."""
    stats = sync_all_restaurant_signature_images(
        db_session, force_overwrite=True, ensure_unique=True
    )
    assert stats["total_restaurants"] > 0

    # Kiểm tra lại DB sau khi sync
    dups = (
        db_session.query(Restaurant.image_url, func.count(Restaurant.id))
        .filter(Restaurant.image_url.is_not(None), Restaurant.image_url != "")
        .group_by(Restaurant.image_url)
        .having(func.count(Restaurant.id) > 1)
        .all()
    )
    assert len(dups) == 0, f"Phát hiện ảnh đại diện trùng sau khi sync: {dups}"


def test_s9_pydantic_schema_serialization_with_none_image(db_session: Session):
    """S9: Schema DishResponse serialize trơn tru khi image_url là None."""
    dish_null = db_session.query(Dish).filter(Dish.image_url.is_(None)).first()
    if dish_null is None:
        # Nếu 100% món đã có ảnh thực tế trên Cloudinary, kiểm thử serialize trên thực thể có image_url=None
        first_dish = db_session.query(Dish).first()
        dish_null = Dish(
            id=999999,
            name="Món Thử Nghiệm Fallback",
            price=50000.0,
            restaurant_id=first_dish.restaurant_id if first_dish else 1,
            image_url=None,
        )

    schema = DishResponse.model_validate(dish_null)
    assert schema.image_url is None
    assert schema.id == dish_null.id
    assert schema.name == dish_null.name


def test_s10_restaurant_schema_serialization_with_none_image(db_session: Session):
    """S10: Schema RestaurantResponse serialize trơn tru khi image_url là None."""
    rest_null = db_session.query(Restaurant).filter(Restaurant.image_url.is_(None)).first()
    if rest_null is None:
        # Nếu 100% quán đã có ảnh thực tế trên Cloudinary, kiểm thử serialize trên thực thể có image_url=None
        rest_null = Restaurant(
            id=999999,
            name="Quán Thử Nghiệm Fallback",
            address="Gia Lâm, Hà Nội",
            latitude=21.0,
            longitude=105.9,
            image_url=None,
        )

    schema = RestaurantResponse.model_validate(rest_null)
    assert schema.image_url is None
    assert schema.id == rest_null.id
    assert schema.name == rest_null.name


def test_s11_transaction_rollback_safety(db_session: Session):
    """S11: Giao dịch an toàn có rollback khi gặp exception."""
    first_rest = db_session.query(Restaurant).first()
    assert first_rest is not None

    try:
        with db_session.begin_nested():
            dish = Dish(
                restaurant_id=first_rest.id,
                name="Rollback Test Dish",
                price=50000,
                image_url="https://example.com/rollback.jpg",
            )
            db_session.add(dish)
            raise ValueError("Cố tình raise lỗi để test rollback")
    except ValueError:
        pass

    # Bản ghi rollback test không được tồn tại
    found = db_session.query(Dish).filter(Dish.name == "Rollback Test Dish").first()
    assert found is None, "Dữ liệu chưa được rollback an toàn!"
