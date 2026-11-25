import pytest
from sqlalchemy import text

from server.app.db.init_db import backfill_dish_best_sellers
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.models.user import User
from server.app.services.recommendation_service import RecommendationService


def _create_restaurant(db_session, name: str = "Quán Test BestSeller", lat: float = 21.0062, lon: float = 105.9325) -> Restaurant:
    r = Restaurant(
        name=name,
        address="Gia Lâm, Hà Nội",
        latitude=lat,
        longitude=lon,
        is_active=True,
    )
    db_session.add(r)
    db_session.flush()
    return r


def test_dish_crud_best_seller_happy_path_and_sorting(client, db_session):
    """Happy path: tạo/sửa/lọc/sắp xếp món best_seller qua REST API."""
    r = _create_restaurant(db_session, "Phở Gia Lâm")
    db_session.commit()

    # Tạo món mặc định (không truyền best_seller -> False)
    res1 = client.post(
        f"/api/v1/restaurants/{r.id}/dishes",
        json={"name": "Phở Tái", "price": 45000, "category": "Món chính"},
    )
    assert res1.status_code == 201
    d1 = res1.json()
    assert d1["best_seller"] is False

    # Tạo món có best_seller = True
    res2 = client.post(
        f"/api/v1/restaurants/{r.id}/dishes",
        json={"name": "Phở Đặc Biệt", "price": 65000, "category": "Món chính", "best_seller": True},
    )
    assert res2.status_code == 201
    d2 = res2.json()
    assert d2["best_seller"] is True

    # GET thực đơn quán: món best_seller = True phải được đẩy lên đầu
    list_res = client.get(f"/api/v1/restaurants/{r.id}/dishes")
    assert list_res.status_code == 200
    items = list_res.json()
    assert len(items) == 2
    assert items[0]["id"] == d2["id"]
    assert items[0]["best_seller"] is True

    # Lọc best_seller_only=true và best_seller_only=false
    only_bs = client.get(f"/api/v1/restaurants/{r.id}/dishes?best_seller_only=true")
    assert only_bs.status_code == 200
    assert [x["id"] for x in only_bs.json()] == [d2["id"]]

    non_bs = client.get(f"/api/v1/restaurants/{r.id}/dishes?best_seller_only=false")
    assert non_bs.status_code == 200
    assert [x["id"] for x in non_bs.json()] == [d1["id"]]

    # Partial update không gửi best_seller -> giữ nguyên giá trị cũ
    upd_keep = client.put(f"/api/v1/dishes/{d2['id']}", json={"price": 70000})
    assert upd_keep.status_code == 200
    assert upd_keep.json()["best_seller"] is True

    # Tắt best_seller trên d2, bật best_seller trên d1
    upd_off = client.put(f"/api/v1/dishes/{d2['id']}", json={"best_seller": False})
    assert upd_off.status_code == 200
    assert upd_off.json()["best_seller"] is False

    upd_on = client.put(f"/api/v1/dishes/{d1['id']}", json={"best_seller": True})
    assert upd_on.status_code == 200
    assert upd_on.json()["best_seller"] is True


@pytest.mark.parametrize("bad_value", ["not_a_bool", None, [], {}])
def test_dish_best_seller_invalid_input_returns_422_without_side_effects(client, db_session, bad_value):
    """S1: Truyền sai kiểu hoặc null cho best_seller -> 422 và không ghi DB."""
    r = _create_restaurant(db_session, "Quán Validate")
    existing = Dish(restaurant_id=r.id, name="Bún Bò", price=50000, best_seller=True)
    db_session.add(existing)
    db_session.commit()

    count_before = db_session.query(Dish).filter(Dish.restaurant_id == r.id).count()

    # POST sai kiểu
    res_post = client.post(
        f"/api/v1/restaurants/{r.id}/dishes",
        json={"name": "Món Lỗi", "price": 30000, "best_seller": bad_value},
    )
    assert res_post.status_code == 422
    assert db_session.query(Dish).filter(Dish.restaurant_id == r.id).count() == count_before

    # PUT sai kiểu hoặc null
    res_put = client.put(
        f"/api/v1/dishes/{existing.id}",
        json={"best_seller": bad_value},
    )
    assert res_put.status_code == 422
    db_session.refresh(existing)
    assert existing.best_seller is True


def test_dish_best_seller_invalid_query_and_not_found(client, db_session):
    """S1 + S4: Query best_seller_only sai kiểu -> 422; ID không tồn tại -> 404."""
    r = _create_restaurant(db_session, "Quán 404")
    db_session.commit()

    bad_q = client.get(f"/api/v1/restaurants/{r.id}/dishes?best_seller_only=invalid_bool")
    assert bad_q.status_code == 422

    res_404_post = client.post(
        "/api/v1/restaurants/999999/dishes",
        json={"name": "Món Ảo", "price": 10000, "best_seller": True},
    )
    assert res_404_post.status_code == 404

    res_404_put = client.put("/api/v1/dishes/999999", json={"best_seller": True})
    assert res_404_put.status_code == 404


def test_backfill_dish_best_sellers_idempotent_and_edge_cases(db_session):
    """S2 + S5: Backfill chọn đúng 1 món/quán, xử lý quán 0 món / hết hàng, không ghi đè lựa chọn Admin."""
    r_empty = _create_restaurant(db_session, "Quán 0 Món")
    r_normal = _create_restaurant(db_session, "Quán Bình Thường")
    r_manual = _create_restaurant(db_session, "Quán Admin Đã Chọn")
    r_unavail = _create_restaurant(db_session, "Quán Tạm Hết Món")

    # Quán bình thường: món 1 không ảnh, món 2 có ảnh + calo -> ưu tiên chọn món 2
    d_n1 = Dish(restaurant_id=r_normal.id, name="Món 1", price=30000, is_available=True, image_url=None, calories=None)
    d_n2 = Dish(restaurant_id=r_normal.id, name="Món 2", price=45000, is_available=True, image_url="https://cdn.example/m2.jpg", calories=500)

    # Quán Admin đã chọn thủ công món 2 làm best_seller
    d_m1 = Dish(restaurant_id=r_manual.id, name="Món A", price=30000, is_available=True, image_url="https://cdn.example/a.jpg", calories=400, best_seller=False)
    d_m2 = Dish(restaurant_id=r_manual.id, name="Món B (Admin Chọn)", price=35000, is_available=True, image_url=None, calories=None, best_seller=True)

    # Quán toàn bộ is_available=False -> vẫn fallback chọn 1 món an toàn
    d_u1 = Dish(restaurant_id=r_unavail.id, name="Món Hết", price=25000, is_available=False, image_url=None, calories=None)

    db_session.add_all([d_n1, d_n2, d_m1, d_m2, d_u1])
    db_session.flush()

    updated_first = backfill_dish_best_sellers(db_session.connection())
    assert updated_first == 2  # r_normal + r_unavail (r_manual giữ nguyên, r_empty bỏ qua)

    for obj in (d_n1, d_n2, d_m1, d_m2, d_u1):
        db_session.refresh(obj)

    assert d_n1.best_seller is False
    assert d_n2.best_seller is True
    assert d_m1.best_seller is False
    assert d_m2.best_seller is True
    assert d_u1.best_seller is True
    assert db_session.query(Dish).filter(Dish.restaurant_id == r_empty.id).count() == 0

    # Chạy lại lần 2 -> idempotent tuyệt đối (0 dòng đổi)
    updated_second = backfill_dish_best_sellers(db_session.connection())
    assert updated_second == 0


def test_cars_best_seller_bonus_wins_tie_and_populates_badge(db_session):
    """S3 Happy: Hai món ngang ngữ cảnh -> món best_seller thắng, có badge và explanation."""
    r = _create_restaurant(db_session, "Quán CARS Tie", lat=10.0062, lon=106.9325)
    r.is_sponsor = True
    db_session.flush()
    d_regular = Dish(
        restaurant_id=r.id,
        name="Phở Bò Thường",
        price=45000,
        calories=500,
        category_id=1,
        meal_types=["breakfast", "lunch", "dinner", "snack", "all_day"],
        is_available=True,
        best_seller=False,
    )
    d_best = Dish(
        restaurant_id=r.id,
        name="Phở Bò Đặc Biệt",
        price=45000,
        calories=500,
        category_id=1,
        meal_types=["breakfast", "lunch", "dinner", "snack", "all_day"],
        is_available=True,
        best_seller=True,
    )
    db_session.add_all([d_regular, d_best])
    db_session.flush()

    rec = RecommendationService.get_contextual_recommendations(
        db=db_session, lat=10.0062, lon=106.9325, temp=24.0, seed=1
    )
    all_recs = ([rec.hero_restaurant] if rec.hero_restaurant else []) + rec.recommended_restaurants
    target = next((x for x in all_recs if x.id == r.id), None)
    assert target is not None
    assert target.recommendation.featured_dish.id == d_best.id
    assert target.recommendation.featured_dish.best_seller is True
    assert "🔥 Bán chạy" in target.recommendation.badges
    assert "bán chạy" in (target.recommendation.explanation or "").lower()
    assert 0.0 <= target.recommendation.score <= 100.0


def test_cars_best_seller_never_bypasses_allergy_or_unavailable_hard_filter(db_session):
    """S3 Case sai: Món best_seller chứa dị ứng hoặc is_available=False phải bị loại ở Tầng 1."""
    r = _create_restaurant(db_session, "Quán Lọc Dị Ứng", lat=21.0062, lon=105.9325)
    user = User(
        email="allergy_bs@ptc1.vn",
        hashed_password="hash",
        full_name="Test Allergy",
        allergies=["Hải sản"],
    )
    db_session.add(user)
    db_session.flush()

    d_unsafe_bs = Dish(
        restaurant_id=r.id,
        name="Bún Tôm Hải Sản",
        price=50000,
        calories=500,
        category_id=1,
        meal_types=["all_day"],
        allergens=["Hải sản"],
        is_available=True,
        best_seller=True,
    )
    d_unavail_bs = Dish(
        restaurant_id=r.id,
        name="Phở Gà Tạm Hết",
        price=45000,
        calories=480,
        category_id=1,
        meal_types=["all_day"],
        allergens=[],
        is_available=False,
        best_seller=True,
    )
    d_safe = Dish(
        restaurant_id=r.id,
        name="Cơm Gà An Toàn",
        price=45000,
        calories=500,
        category_id=2,
        meal_types=["all_day"],
        allergens=[],
        is_available=True,
        best_seller=False,
    )
    db_session.add_all([d_unsafe_bs, d_unavail_bs, d_safe])
    db_session.flush()

    rec = RecommendationService.get_contextual_recommendations(
        db=db_session, lat=21.0062, lon=105.9325, user_id=user.id, temp=25.0, seed=1
    )
    all_recs = ([rec.hero_restaurant] if rec.hero_restaurant else []) + rec.recommended_restaurants
    target = next((x for x in all_recs if x.id == r.id), None)
    assert target is not None
    assert target.recommendation.featured_dish.id == d_safe.id
    assert target.recommendation.featured_dish.best_seller is False


def test_cars_best_seller_bonus_does_not_override_severe_context_mismatch(db_session):
    """S3 Case sai: Món best_seller lệch nặng bối cảnh (sai bữa + sai thời tiết + quá calo) phải thua món khớp hoàn hảo."""
    r = _create_restaurant(db_session, "Quán So Sánh Bối Cảnh", lat=21.0062, lon=105.9325)
    user = User(
        email="lose_weight_bs@ptc1.vn",
        hashed_password="hash",
        full_name="User Giảm Cân",
        height_cm=165.0,
        weight_kg=75.0,
        gender="female",
        birth_year=1998,
        activity_level="light",
        target_goal="lose_weight",
        budget_range="budget",
    )
    db_session.add(user)
    db_session.flush()

    # Món best_seller lệch nặng bối cảnh: quá đắt, quá nhiều calo, sai bữa (không all_day)
    d_mismatch_bs = Dish(
        restaurant_id=r.id,
        name="Lẩu Nướng Thập Cẩm Khổng Lồ",
        price=250000,
        calories=1800,
        category_id=5,
        meal_types=["never_matches_any_period"],
        is_available=True,
        best_seller=True,
    )
    # Món thường khớp tốt: giá bình dân, calo hợp lý, phục vụ mọi bữa
    d_match_regular = Dish(
        restaurant_id=r.id,
        name="Salad Ức Gà Thanh Đạm",
        price=40000,
        calories=420,
        category_id=10,
        meal_types=["breakfast", "lunch", "dinner", "snack", "all_day"],
        is_available=True,
        best_seller=False,
    )
    db_session.add_all([d_mismatch_bs, d_match_regular])
    db_session.flush()

    rec = RecommendationService.get_contextual_recommendations(
        db=db_session, lat=21.0062, lon=105.9325, user_id=user.id, temp=36.0, seed=1
    )
    all_recs = ([rec.hero_restaurant] if rec.hero_restaurant else []) + rec.recommended_restaurants
    target = next((x for x in all_recs if x.id == r.id), None)
    assert target is not None
    assert target.recommendation.featured_dish.id == d_match_regular.id
    assert target.recommendation.featured_dish.best_seller is False
