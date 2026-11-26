"""Kiểm thử ánh xạ 15 mã nhãn số `weather.label` (0..14) vào `categories.weather_labels` (Hướng 1)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.app.core.weather_encoder import WEATHER_LABELS
from server.app.core.weather_food_rules import (
    ALL_CATEGORY_IDS,
    CATEGORY_WEATHER_LABELS,
    get_category_ids_for_weather_label,
)
from server.app.models.category import Category


def test_all_15_weather_labels_mapped_reasonably_happy_path():
    """Happy path: Mỗi mã nhãn số (0..14) đều map sang >= 3 thể loại món ăn hợp lệ."""
    assert set(CATEGORY_WEATHER_LABELS.keys()) == set(ALL_CATEGORY_IDS)

    for label_id in WEATHER_LABELS:
        cat_ids = get_category_ids_for_weather_label(label_id)
        assert len(cat_ids) >= 3, f"Nhãn {label_id} có quá ít thể loại món ăn: {cat_ids}"
        assert all(cid in ALL_CATEGORY_IDS for cid in cat_ids)

    assert 6 in get_category_ids_for_weather_label(5)   # 5: freezing_cold -> Lẩu & Nướng
    assert 1 in get_category_ids_for_weather_label(1)   # 1: cold_rainy -> Phở, Bún & Món nước
    assert 5 in get_category_ids_for_weather_label(14)  # 14: extreme_heat -> Cà phê & Giải khát
    assert 9 in get_category_ids_for_weather_label(14)  # 14: extreme_heat -> Chè & Tráng miệng
    assert 6 not in get_category_ids_for_weather_label(14)


def test_s1_s4_invalid_or_unknown_weather_label_returns_empty():
    """S1 & S4: Nhãn None, bool, chuỗi sai hoặc số ngoài miền trả về [] an toàn."""
    assert get_category_ids_for_weather_label(None) == []
    assert get_category_ids_for_weather_label(True) == []
    assert get_category_ids_for_weather_label("abc") == []
    assert get_category_ids_for_weather_label(999) == []
    assert get_category_ids_for_weather_label(-1) == []


def test_s8_category_weather_labels_gin_query_in_db(db_session: Session):
    """S8 (DB Query): Truy vấn Category theo weather_label qua bảng trung gian category_weather_labels (3NF)."""
    from server.app.models.weather_label import CategoryWeatherLabel

    cat = Category(
        name="Test Lẩu Nướng Mùa Đông",
        display_order=1,
        is_active=True,
    )
    db_session.add(cat)
    db_session.flush()
    for wl_id in CATEGORY_WEATHER_LABELS[6]:
        db_session.add(CategoryWeatherLabel(category_id=cat.id, weather_label_id=wl_id))
    db_session.flush()

    matched = db_session.scalars(
        select(Category)
        .join(CategoryWeatherLabel, CategoryWeatherLabel.category_id == Category.id)
        .where(CategoryWeatherLabel.weather_label_id == 5)
    ).all()
    assert any(c.id == cat.id for c in matched)

    not_matched = db_session.scalars(
        select(Category)
        .join(CategoryWeatherLabel, CategoryWeatherLabel.category_id == Category.id)
        .where(CategoryWeatherLabel.weather_label_id == 14)
    ).all()
    assert all(c.id != cat.id for c in not_matched)


def test_contextual_recommendations_uses_weather_label_from_db(client, db_session: Session):
    """Happy path & S2 (label=0): Gợi ý món ăn theo `weather_label` (0..14) khớp `category_weather_labels`."""
    from server.app.models.dish import Dish
    from server.app.models.restaurant import Restaurant
    from server.app.models.weather_label import CategoryWeatherLabel

    cat_hotpot = Category(
        name="Test Lẩu Nướng Nhãn 0",
        display_order=1,
        is_active=True,
    )
    cat_dessert = Category(
        name="Test Chè Nhãn 14",
        display_order=2,
        is_active=True,
    )
    rest = Restaurant(
        name="Quán Test Weather Label",
        address="Trâu Quỳ, Gia Lâm, Hà Nội",
        latitude=21.0062,
        longitude=105.9341,
        is_active=True,
        is_sponsor=True,
    )
    db_session.add_all([cat_hotpot, cat_dessert, rest])
    db_session.flush()
    for wl_id in [0, 5]:
        db_session.add(CategoryWeatherLabel(category_id=cat_hotpot.id, weather_label_id=wl_id))
    db_session.add(CategoryWeatherLabel(category_id=cat_dessert.id, weather_label_id=14))
    db_session.flush()

    dish_hotpot = Dish(
        restaurant_id=rest.id,
        category_id=cat_hotpot.id,
        name="Lẩu Thái Chua Cay",
        price=150000,
        calories=400,
        is_available=True,
    )
    dish_dessert = Dish(
        restaurant_id=rest.id,
        category_id=cat_dessert.id,
        name="Chè Khúc Bạch Mát Lạnh",
        price=35000,
        calories=400,
        is_available=True,
    )
    db_session.add_all([dish_hotpot, dish_dessert])
    db_session.commit()

    # Trường hợp weather_label=0 (không bị Python coi là falsy)
    res0 = client.get("/api/v1/recommendations/contextual?lat=21.0062&lon=105.9341&weather_label=0")
    assert res0.status_code == 200
    body0 = res0.json()
    assert body0["context"]["weather_label"] == 0
    assert body0["context"]["weather_label_name"] == "heavy_rain_storm"

    # Trường hợp weather_label=14 (extreme_heat) -> ưu tiên món thuộc cat_dessert
    res14 = client.get("/api/v1/recommendations/contextual?lat=21.0062&lon=105.9341&weather_label=14")
    assert res14.status_code == 200
    body14 = res14.json()
    assert body14["context"]["weather_label"] == 14
    assert body14["context"]["weather_label_name"] == "extreme_heat"
    all_recs = ([body14["hero_restaurant"]] if body14["hero_restaurant"] else []) + body14["recommended_restaurants"]
    assert len(all_recs) >= 1
    featured_names = [r["recommendation"]["featured_dish"]["name"] for r in all_recs]
    assert "Chè Khúc Bạch Mát Lạnh" in featured_names
