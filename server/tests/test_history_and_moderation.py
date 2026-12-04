"""Kiểm thử cho User History, Admin Reviews List, và Khóa/Mở khóa User (active/banned)."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from server.app.main import app
from server.app.db.session import SessionLocal
from server.app.models.user import User
from server.app.models.restaurant import Restaurant
from server.app.models.review import Review
from server.app.models.user_history import UserHistory
from server.app.core.security import hash_password

client = TestClient(app)


@pytest.fixture
def test_user_and_restaurant():
    db = SessionLocal()
    try:
        user = User(
            email="test_moderation_user@example.com",
            hashed_password=hash_password("Secret123"),
            full_name="Test Moderation User",
            status="active",
        )
        existing = db.scalars(select(User).where(User.email == user.email)).first()
        if existing:
            db.delete(existing)
            db.commit()
        db.add(user)
        db.commit()
        db.refresh(user)

        restaurant = db.scalars(select(Restaurant).order_by(Restaurant.id.asc()).limit(1)).first()
        assert restaurant is not None
        uid, rid = user.id, restaurant.id
        orig = (restaurant.rating, restaurant.reviews_count, restaurant.seed_rating, restaurant.seed_reviews_count)
    finally:
        db.close()

    yield {"user_id": uid, "email": "test_moderation_user@example.com", "restaurant_id": rid}

    cleanup = SessionLocal()
    try:
        cleanup.query(UserHistory).filter(UserHistory.user_id == uid).delete(synchronize_session=False)
        cleanup.query(Review).filter(Review.user_id == uid).delete(synchronize_session=False)
        u = cleanup.get(User, uid)
        if u:
            cleanup.delete(u)
        r = cleanup.get(Restaurant, rid)
        if r:
            r.rating, r.reviews_count, r.seed_rating, r.seed_reviews_count = orig
        cleanup.commit()
    finally:
        cleanup.close()


def test_user_history_record_and_list(test_user_and_restaurant):
    uid = test_user_and_restaurant["user_id"]
    rid = test_user_and_restaurant["restaurant_id"]

    res1 = client.post(
        "/api/v1/history",
        json={"user_id": uid, "restaurant_id": rid, "action_type": "click_route"},
    )
    assert res1.status_code == 201
    body1 = res1.json()
    assert body1["user_id"] == uid
    assert body1["restaurant_id"] == rid
    assert body1["action_type"] == "click_route"

    res2 = client.post(
        "/api/v1/history",
        json={"user_id": uid, "restaurant_id": rid, "action_type": "view"},
    )
    assert res2.status_code == 201

    list_res = client.get("/api/v1/users/me/history", params={"user_id": uid})
    assert list_res.status_code == 200
    data = list_res.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2

    filtered = client.get(
        "/api/v1/users/me/history",
        params={"user_id": uid, "action_type": "click_route"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["action_type"] == "click_route"


def test_admin_list_and_delete_reviews(test_user_and_restaurant):
    uid = test_user_and_restaurant["user_id"]
    rid = test_user_and_restaurant["restaurant_id"]

    create_res = client.post(
        f"/api/v1/restaurants/{rid}/reviews",
        json={"user_id": uid, "rating": 2, "comment": "Bình luận spam kiểm thử"},
    )
    assert create_res.status_code == 201
    review_id = create_res.json()["review"]["id"]

    list_res = client.get("/api/v1/admin/reviews", params={"search": "spam kiểm thử"})
    assert list_res.status_code == 200
    data = list_res.json()
    assert data["total"] >= 1
    assert any(item["id"] == review_id for item in data["reviews"])

    del_res = client.delete(f"/api/v1/admin/reviews/{review_id}")
    assert del_res.status_code == 200


def test_admin_ban_and_unban_user_blocks_login(test_user_and_restaurant):
    uid = test_user_and_restaurant["user_id"]
    email = test_user_and_restaurant["email"]

    # Active user can log in
    ok_login = client.post(
        "/api/v1/auth/user/login",
        json={"email": email, "password": "Secret123"},
    )
    assert ok_login.status_code == 200

    # Ban user
    ban_res = client.patch(f"/api/v1/admin/users/{uid}/status", json={"status": "banned"})
    assert ban_res.status_code == 200
    assert ban_res.json()["status"] == "banned"

    # Banned user cannot log in
    blocked_login = client.post(
        "/api/v1/auth/user/login",
        json={"email": email, "password": "Secret123"},
    )
    assert blocked_login.status_code == 403

    # Unban user
    unban_res = client.patch(f"/api/v1/admin/users/{uid}/status", json={"status": "active"})
    assert unban_res.status_code == 200
    assert unban_res.json()["status"] == "active"


def test_user_history_demo_iso_clock_and_invalid_inputs_s1_s2_s7_s10(
    test_user_and_restaurant,
    monkeypatch: pytest.MonkeyPatch,
):
    """Kiểm tra `PTC1_DEMO_ISO_NOW` đồng bộ mốc thời gian lịch sử, chống trùng lặp 60s (S7),
    fallback an toàn khi biến môi trường sai định dạng (S2/S10), và từ chối ID không tồn tại (S1)."""
    uid = test_user_and_restaurant["user_id"]
    rid = test_user_and_restaurant["restaurant_id"]

    # 1. Happy path + S7 (gọi lặp tại cùng mốc giờ demo không sinh 2 dòng trùng)
    from datetime import datetime
    monkeypatch.setenv("PTC1_DEMO_ISO_NOW", "2026-11-28T19:30:00+07:00")
    r1 = client.post(
        "/api/v1/history",
        json={"user_id": uid, "restaurant_id": rid, "action_type": "view"},
    )
    assert r1.status_code == 201
    assert datetime.fromisoformat(r1.json()["created_at"]) == datetime.fromisoformat(
        "2026-11-28T19:30:00+07:00"
    )

    r2 = client.post(
        "/api/v1/history",
        json={"user_id": uid, "restaurant_id": rid, "action_type": "view"},
    )
    assert r2.status_code == 201
    assert r2.json()["id"] == r1.json()["id"]

    # 2. Case SAI S2/S10: chuỗi ISO hỏng hoặc rỗng không làm crash endpoint
    monkeypatch.setenv("PTC1_DEMO_ISO_NOW", "not-a-valid-iso-timestamp")
    r3 = client.post(
        "/api/v1/history",
        json={"user_id": uid, "restaurant_id": rid, "action_type": "check_in"},
    )
    assert r3.status_code == 201

    # 3. Case SAI S1: user_id hoặc restaurant_id không tồn tại -> 404 và không ghi thêm bản ghi
    before_total = client.get("/api/v1/users/me/history", params={"user_id": uid}).json()["total"]
    miss_user = client.post(
        "/api/v1/history",
        json={"user_id": 99999999, "restaurant_id": rid, "action_type": "view"},
    )
    assert miss_user.status_code == 404
    miss_rest = client.post(
        "/api/v1/history",
        json={"user_id": uid, "restaurant_id": 99999999, "action_type": "view"},
    )
    assert miss_rest.status_code == 404
    after_total = client.get("/api/v1/users/me/history", params={"user_id": uid}).json()["total"]
    assert after_total == before_total

