"""Bộ test kiểm chứng 6 lỗi luồng Admin & các trường hợp biên/sai (REQ-105)."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from server.app.core.security import hash_password
from server.app.models.admin import Admin
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.models.weather import Weather


def test_admin_login_blocks_inactive_without_leaking_status(
    client: TestClient, db_session: Session
) -> None:
    """S1/S4: Admin is_active=True đăng nhập 200; is_active=False bị chặn 401 giống hệt sai mật khẩu."""
    inactive_email = "locked_admin@example.com"
    inactive_admin = Admin(
        email=inactive_email,
        hashed_password=hash_password("Secret123!"),
        full_name="Locked Admin",
        is_active=False,
    )
    db_session.add(inactive_admin)
    db_session.flush()

    # Happy path: admin mặc định đang active
    ok_resp = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "admin@example.com", "password": "admin123"},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["role"] == "admin"

    # Case sai S4: is_active=False nhưng đúng mật khẩu -> 401
    locked_correct_pwd = client.post(
        "/api/v1/auth/admin/login",
        json={"email": inactive_email, "password": "Secret123!"},
    )
    assert locked_correct_pwd.status_code == 401

    # Case sai S4: is_active=False và sai mật khẩu -> cùng mã 401 và cùng message
    locked_wrong_pwd = client.post(
        "/api/v1/auth/admin/login",
        json={"email": inactive_email, "password": "WrongPassword999"},
    )
    assert locked_wrong_pwd.status_code == 401
    assert locked_correct_pwd.json()["detail"] == locked_wrong_pwd.json()["detail"]

    # Case sai S1/S2: thiếu trường / email sai định dạng / mật khẩu ngắn -> 422
    bad_email = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "not-an-email", "password": "Secret123!"},
    )
    assert bad_email.status_code == 422
    short_pwd = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "admin@example.com", "password": "123"},
    )
    assert short_pwd.status_code == 422


def test_dish_update_clear_nullable_fields_and_available_only_filter(
    client: TestClient, db_session: Session
) -> None:
    """S1/S2/S9: Xóa trắng description/calories/image_url/category_id thành NULL, giữ calories=0, và available_only=false hiện món tắt."""
    rest = client.post(
        "/api/v1/admin/restaurants",
        json={
            "name": "Quán Test Món Admin",
            "address": "10 Trâu Quỳ, Gia Lâm",
            "latitude": 21.005,
            "longitude": 105.933,
        },
    ).json()
    rest_id = rest["id"]

    cats = client.get("/api/v1/categories").json()
    cat_id = cats[0]["id"]

    created = client.post(
        f"/api/v1/restaurants/{rest_id}/dishes",
        json={
            "name": "Phở Bò Đặc Biệt",
            "price": 50000,
            "calories": 550,
            "description": "Nước dùng ninh xương 12h",
            "image_url": "https://example.com/pho-unique-admin-test.jpg",
            "category_id": cat_id,
            "is_available": True,
        },
    )
    assert created.status_code == 201
    dish_id = created.json()["id"]

    # Xóa trắng các trường nullable + tắt món (is_available=False)
    cleared = client.put(
        f"/api/v1/dishes/{dish_id}",
        json={
            "description": None,
            "calories": None,
            "image_url": None,
            "category_id": None,
            "is_available": False,
        },
    )
    assert cleared.status_code == 200
    body = cleared.json()
    assert body["description"] is None
    assert body["calories"] is None
    assert body["image_url"] is None
    assert body["category_id"] is None
    assert body["is_available"] is False

    # Biên S2: calories = 0 không bị nuốt thành None
    zero_cal = client.put(
        f"/api/v1/dishes/{dish_id}",
        json={"calories": 0},
    )
    assert zero_cal.status_code == 200
    assert zero_cal.json()["calories"] == 0

    # Case sai S2: calories âm -> 422 và không ghi đè DB
    neg_cal = client.put(
        f"/api/v1/dishes/{dish_id}",
        json={"calories": -1},
    )
    assert neg_cal.status_code == 422
    dish_in_db = db_session.get(Dish, dish_id)
    assert dish_in_db is not None
    assert dish_in_db.calories == 0

    # S9: Mặc định (Mobile) ẩn món tắt; Admin truyền available_only=false vẫn thấy
    mobile_list = client.get(f"/api/v1/restaurants/{rest_id}/dishes")
    assert mobile_list.status_code == 200
    assert all(d["id"] != dish_id for d in mobile_list.json())

    admin_list = client.get(
        f"/api/v1/restaurants/{rest_id}/dishes?available_only=false"
    )
    assert admin_list.status_code == 200
    assert any(d["id"] == dish_id and d["is_available"] is False for d in admin_list.json())


def test_weather_update_valid_seasons_and_rejects_invalid_season(
    client: TestClient, db_session: Session
) -> None:
    """S1/S2: PUT /weather/{id} hỗ trợ đủ 5 mùa 1..5 (gồm all_year) và từ chối season sai bằng 422."""
    sample = db_session.query(Weather).first()
    assert sample is not None
    wid = sample.id
    original_season_id = sample.season_id

    for season_code, expected_id in [
        ("spring", 1),
        ("summer", 2),
        ("autumn", 3),
        ("winter", 4),
        ("all_year", 5),
    ]:
        resp = client.put(f"/api/v1/weather/{wid}", json={"season": season_code})
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["season_id"] == expected_id
        assert data["season"] == season_code

    # Case sai S2: rainy / dry / all không nằm trong season_map -> 422, không đổi DB
    for invalid_season in ("rainy", "dry", "all", "invalid_xyz"):
        bad_resp = client.put(f"/api/v1/weather/{wid}", json={"season": invalid_season})
        assert bad_resp.status_code == 422

    db_session.refresh(sample)
    assert sample.season_id == 5

    # Case sai biên S2: nhiệt độ / độ ẩm ngoài miền -> 422 từ Pydantic hoặc 400 từ service, không đổi DB
    bad_temp = client.put(f"/api/v1/weather/{wid}", json={"temperature": 61.0})
    assert bad_temp.status_code in (400, 422)
    bad_hum = client.put(f"/api/v1/weather/{wid}", json={"humidity": 101.0})
    assert bad_hum.status_code in (400, 422)

    # Khôi phục season ban đầu trong transaction
    sample.season_id = original_season_id
    db_session.flush()


def test_admin_delete_restaurant_endpoint_and_404_repeat(
    client: TestClient, db_session: Session
) -> None:
    """S1/S6/S10: DELETE /api/v1/admin/restaurants/{id} xóa quán kèm món; xóa lại trả 404."""
    rest = client.post(
        "/api/v1/admin/restaurants",
        json={
            "name": "Quán Sắp Xóa Admin",
            "address": "22 Ngô Xuân Quảng, Gia Lâm",
            "latitude": 21.006,
            "longitude": 105.934,
        },
    ).json()
    rest_id = rest["id"]

    dish = client.post(
        f"/api/v1/restaurants/{rest_id}/dishes",
        json={"name": "Cơm Tấm", "price": 40000},
    )
    assert dish.status_code == 201
    dish_id = dish.json()["id"]

    del_resp = client.delete(f"/api/v1/admin/restaurants/{rest_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["restaurant_id"] == rest_id

    db_session.expire_all()
    assert db_session.get(Restaurant, rest_id) is None
    assert db_session.get(Dish, dish_id) is None

    # S6: gọi xóa lặp lại -> 404 Not Found
    repeat_resp = client.delete(f"/api/v1/admin/restaurants/{rest_id}")
    assert repeat_resp.status_code == 404
