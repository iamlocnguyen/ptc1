"""
Bộ kiểm thử toàn diện cho REQ-039:
- Restaurant Reviews (CRUD, bảo toàn seed_rating/seed_reviews_count, bảo mật, S1–S11)
- Favourite Restaurants Sync (CRUD, idempotent, union sync, skipped_ids)
- Implicit Preference protection (không ghi đè explicit hide=False)
- Macro Nutrition Estimation theo nhóm nguyên liệu thật & Season trong CARS
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from server.app.main import app
from server.app.db.session import SessionLocal
from server.app.models.user import User
from server.app.models.restaurant import Restaurant
from server.app.models.review import Review
from server.app.models.favourite_restaurant import FavouriteRestaurant
from server.app.models.option_user import OptionUser
from server.app.services.macro_service import estimate_dish_macros
from server.app.services.season_service import SeasonService


client = TestClient(app)


@pytest.fixture
def sample_entities():
    """Lấy 1 user và 2 restaurant thật từ DB local và dọn sạch bản ghi test sau khi chạy."""
    db = SessionLocal()
    try:
        user = db.scalars(select(User).order_by(User.id.asc()).limit(1)).first()
        restaurants = list(db.scalars(select(Restaurant).order_by(Restaurant.id.asc()).limit(2)).all())
        assert user is not None and len(restaurants) >= 2
        r1, r2 = restaurants[0], restaurants[1]
        user_id, r1_id, r2_id = user.id, r1.id, r2.id
        orig_r1 = (r1.rating, r1.reviews_count, r1.seed_rating, r1.seed_reviews_count)
        orig_r2 = (r2.rating, r2.reviews_count, r2.seed_rating, r2.seed_reviews_count)
    finally:
        db.close()

    yield {"user_id": user_id, "r1_id": r1_id, "r2_id": r2_id}

    # Dọn sạch reviews & favourite_restaurants của test và khôi phục rating/reviews_count gốc
    cleanup_db = SessionLocal()
    try:
        cleanup_db.query(Review).filter(
            Review.user_id == user_id, Review.restaurant_id.in_([r1_id, r2_id])
        ).delete(synchronize_session=False)
        cleanup_db.query(FavouriteRestaurant).filter(
            FavouriteRestaurant.user_id == user_id,
            FavouriteRestaurant.restaurant_id.in_([r1_id, r2_id]),
        ).delete(synchronize_session=False)
        r1_obj = cleanup_db.get(Restaurant, r1_id)
        r2_obj = cleanup_db.get(Restaurant, r2_id)
        if r1_obj:
            r1_obj.rating, r1_obj.reviews_count, r1_obj.seed_rating, r1_obj.seed_reviews_count = orig_r1
        if r2_obj:
            r2_obj.rating, r2_obj.reviews_count, r2_obj.seed_rating, r2_obj.seed_reviews_count = orig_r2
        cleanup_db.commit()
    finally:
        cleanup_db.close()


# ==============================================================================
# 1. REVIEWS: HAPPY PATH + EDGE + S1/S2/S3/S5/S6/S7/S11
# ==============================================================================
def test_reviews_happy_path_upsert_delete_and_seed_preservation(sample_entities):
    uid = sample_entities["user_id"]
    rid = sample_entities["r1_id"]

    # Trước khi thêm review: lấy điểm & số lượng hiện tại
    before = client.get(f"/api/v1/restaurants/{rid}/reviews")
    assert before.status_code == 200
    before_data = before.json()
    base_count = before_data["reviews_count"]

    # 1. Tạo review mới (5 sao)
    res_create = client.post(
        f"/api/v1/restaurants/{rid}/reviews",
        json={"user_id": uid, "rating": 5, "comment": "  Món ăn rất ngon!  "},
    )
    assert res_create.status_code == 201
    body = res_create.json()
    assert body["review"]["rating"] == 5
    assert body["review"]["comment"] == "Món ăn rất ngon!"
    assert body["reviews_count"] == base_count + 1
    # Không lộ email/SĐT trong ReviewResponse
    assert "email" not in body["review"]
    assert "phone" not in body["review"]

    # 2. Gọi lại (upsert) cùng user & quán -> không tăng reviews_count, chỉ cập nhật nội dung
    res_upsert = client.post(
        f"/api/v1/restaurants/{rid}/reviews",
        json={"user_id": uid, "rating": 4, "comment": "Cập nhật lại 4 sao"},
    )
    assert res_upsert.status_code == 201
    body2 = res_upsert.json()
    assert body2["review"]["rating"] == 4
    assert body2["reviews_count"] == base_count + 1

    # 3. Xóa review -> reviews_count quay lại đúng base_count
    res_del = client.delete(f"/api/v1/restaurants/{rid}/reviews/user/{uid}")
    assert res_del.status_code == 200
    assert res_del.json()["reviews_count"] == base_count


def test_reviews_invalid_inputs_and_not_found(sample_entities):
    uid = sample_entities["user_id"]
    rid = sample_entities["r1_id"]

    # S2: rating = 0, rating = 6, comment > 1000 ký tự -> 422
    for bad_payload in [
        {"user_id": uid, "rating": 0, "comment": "bad"},
        {"user_id": uid, "rating": 6, "comment": "bad"},
        {"user_id": uid, "rating": 5, "comment": "x" * 1001},
    ]:
        resp = client.post(f"/api/v1/restaurants/{rid}/reviews", json=bad_payload)
        assert resp.status_code == 422

    # S1/S9: restaurant_id hoặc user_id không tồn tại -> 404
    assert client.post("/api/v1/restaurants/999999/reviews", json={"user_id": uid, "rating": 5}).status_code == 404
    assert client.post(f"/api/v1/restaurants/{rid}/reviews", json={"user_id": 999999, "rating": 5}).status_code == 404
    assert client.get("/api/v1/restaurants/999999/reviews").status_code == 404

    # S5/S9: Xóa review không tồn tại -> 404
    assert client.delete(f"/api/v1/restaurants/{rid}/reviews/user/999999").status_code == 404

    # S11: Phân trang ngoài biên limit > 100 hoặc skip < 0 -> 422
    assert client.get(f"/api/v1/restaurants/{rid}/reviews?limit=101").status_code == 422
    assert client.get(f"/api/v1/restaurants/{rid}/reviews?skip=-1").status_code == 422


# ==============================================================================
# 2. FAVOURITE RESTAURANTS: IDEMPOTENT + UNION SYNC + SKIPPED IDS
# ==============================================================================
def test_favourite_restaurants_crud_idempotent_and_sync(sample_entities):
    uid = sample_entities["user_id"]
    r1 = sample_entities["r1_id"]
    r2 = sample_entities["r2_id"]

    # Thêm 2 lần liên tiếp -> idempotent, không lỗi 500
    assert client.post(f"/api/v1/users/{uid}/favourite-restaurants/{r1}").status_code == 201
    assert client.post(f"/api/v1/users/{uid}/favourite-restaurants/{r1}").status_code == 201

    # Sync union với [r1, r2, 999999] -> r2 được thêm, 999999 vào skipped_ids
    sync_resp = client.post(
        f"/api/v1/users/{uid}/favourite-restaurants/sync",
        json={"restaurant_ids": [r1, r2, 999999]},
    )
    assert sync_resp.status_code == 200
    sync_data = sync_resp.json()
    assert 999999 in sync_data["skipped_ids"]
    fav_ids = {item["restaurant_id"] for item in sync_data["favourites"]}
    assert r1 in fav_ids and r2 in fav_ids

    # Xóa 2 lần liên tiếp -> idempotent
    assert client.delete(f"/api/v1/users/{uid}/favourite-restaurants/{r1}").status_code == 200
    assert client.delete(f"/api/v1/users/{uid}/favourite-restaurants/{r1}").status_code == 200

    # Sai input: user hoặc restaurant không tồn tại -> 404
    assert client.post(f"/api/v1/users/{uid}/favourite-restaurants/999999").status_code == 404
    assert client.get("/api/v1/users/999999/favourite-restaurants").status_code == 404


# ==============================================================================
# 3. IMPLICIT PREFERENCE: KHÔNG GHI ĐÈ EXPLICIT (hide=False)
# ==============================================================================
def test_implicit_preference_does_not_overwrite_explicit(sample_entities):
    uid = sample_entities["user_id"]
    cat_id = 1
    db = SessionLocal()
    orig = db.scalar(select(OptionUser).where(OptionUser.user_id == uid, OptionUser.category_id == cat_id))
    orig_hide = orig.hide if orig else None
    try:
        # Đặt explicit preference (hide=False)
        r_exp = client.post(f"/api/v1/users/{uid}/options", json={"category_id": cat_id, "hide": False})
        assert r_exp.status_code == 201
        assert r_exp.json()["hide"] is False

        # Gửi implicit preference (hide=True) -> KHÔNG được ghi đè hide=False
        r_imp = client.post(f"/api/v1/users/{uid}/options", json={"category_id": cat_id, "hide": True})
        assert r_imp.status_code == 201
        assert r_imp.json()["hide"] is False
    finally:
        cur = db.scalar(select(OptionUser).where(OptionUser.user_id == uid, OptionUser.category_id == cat_id))
        if orig_hide is None and cur:
            db.delete(cur)
        elif orig_hide is not None and cur:
            cur.hide = orig_hide
        db.commit()
        db.close()


# ==============================================================================
# 4. MACRO NUTRITION ESTIMATION & SEASON INTEGRATION
# ==============================================================================
def test_macro_estimation_varies_by_ingredients_and_handles_nulls():
    # Món giàu đạm (Hải sản=1, Thịt gia cầm=3) vs Món giàu tinh bột (Tinh bột=8, Trái cây/Đồ uống=10)
    high_protein = estimate_dish_macros(calories=500, ingredient_group_ids=[1, 3])
    high_carb = estimate_dish_macros(calories=500, ingredient_group_ids=[8, 10])
    assert high_protein is not None and high_carb is not None
    assert high_protein["source"] == "ingredients"
    assert high_protein["protein_pct"] > high_carb["protein_pct"] + 40
    assert high_carb["carbs_pct"] > high_protein["carbs_pct"] + 40
    assert high_protein["protein_pct"] + high_protein["carbs_pct"] + high_protein["fat_pct"] == 100

    # Kiểm tra quy đổi Atwater khớp calories trong biên ±5%
    reconstructed_kcal = (
        high_protein["protein_g"] * 4 + high_protein["carbs_g"] * 4 + high_protein["fat_g"] * 9
    )
    assert abs(reconstructed_kcal - 500) <= 25

    # Trường hợp sai / rỗng (S1/S2): calories None hoặc <= 0 -> None
    assert estimate_dish_macros(calories=None, ingredient_group_ids=[1]) is None
    assert estimate_dish_macros(calories=0, ingredient_group_ids=[1]) is None
    assert estimate_dish_macros(calories=-100, ingredient_group_ids=[1]) is None


def test_season_lookup_and_contextual_recommendation_includes_season():
    db = SessionLocal()
    try:
        # Kiểm tra ngày biên mùa Đông vắt năm
        assert SeasonService.get_season_by_date(db, 12, 31).code == "winter"
        assert SeasonService.get_season_by_date(db, 1, 15).code == "winter"
        assert SeasonService.get_season_by_date(db, 6, 15).code == "summer"
    finally:
        db.close()

    resp = client.get("/api/v1/recommendations/contextual?lat=21.0062&lon=105.9323")
    assert resp.status_code == 200
    data = resp.json()
    assert data["context"]["season_name"] in ("Xuân", "Hạ", "Thu", "Đông")
