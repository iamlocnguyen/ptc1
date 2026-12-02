from fastapi.testclient import TestClient


def test_admin_stats(client: TestClient) -> None:
    # First register a user to ensure stats > 0
    client.post(
        "/api/v1/auth/user/register",
        json={"email": "admin_test_user@example.com", "password": "pass123"},
    )
    client.post(
        "/api/v1/restaurants",
        json={
            "name": "Quán Mẫu Cho Stats",
            "address": "123 Đường Mẫu, Hà Nội",
            "latitude": 21.0285,
            "longitude": 105.8542,
        },
    )

    resp = client.get("/api/v1/admin/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_restaurants" in data
    assert "active_restaurants" in data
    assert "total_users" in data
    assert "pending_reports_count" in data
    assert "flagged_restaurants_count" in data
    assert "total_ingredients" in data
    assert "total_notifications" in data
    assert "total_sellers" not in data
    assert data["total_users"] >= 1
    assert data["total_restaurants"] >= 1


def test_admin_users_list_and_sellers_removed(client: TestClient) -> None:
    # sellers endpoint was removed -> 404
    resp_sellers = client.get("/api/v1/admin/sellers")
    assert resp_sellers.status_code == 404

    # Tạo user có profile
    reg = client.post(
        "/api/v1/auth/user/register",
        json={"email": "rich_profile_user@example.com", "password": "pass123rich"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["id"]

    client.put(
        f"/api/v1/users/{user_id}/profile",
        json={
            "target_goal": "lose_weight",
            "dietary_preferences": ["clean_eating"],
            "allergies": ["peanut"],
            "complete_onboarding": True,
        },
    )

    resp_users = client.get("/api/v1/admin/users")
    assert resp_users.status_code == 200
    users = resp_users.json()
    assert isinstance(users, list)
    target = next((u for u in users if u["id"] == user_id), None)
    assert target is not None
    assert target["target_goal"] == "lose_weight"
    assert "clean_eating" in target["dietary_preferences"]
    assert "peanut" in target["allergies"]
    assert target["is_onboarded"] is True


def test_admin_restaurant_management(client: TestClient) -> None:
    # 1. Admin creates restaurant
    rest_resp = client.post(
        "/api/v1/admin/restaurants",
        json={
            "name": "Quán Quản Trị Test",
            "address": "123 Đường Quản Trị, Hà Nội",
            "latitude": 21.0285,
            "longitude": 105.8542,
            "phone": "0987654321",
            "is_sponsor": True,
        },
    )
    assert rest_resp.status_code == 201
    rest_id = rest_resp.json()["id"]
    assert rest_resp.json()["is_active"] is True
    assert rest_resp.json()["is_sponsor"] is True
    assert "dish_count" in rest_resp.json()

    # Thêm 1 món vào quán để kiểm tra dish_count ở GET /admin/restaurants
    dish_resp = client.post(
        f"/api/v1/restaurants/{rest_id}/dishes",
        json={
            "name": "Món Thử Nghiệm Dish Count",
            "price": 45000,
        },
    )
    assert dish_resp.status_code == 201

    admin_rests = client.get("/api/v1/admin/restaurants")
    assert admin_rests.status_code == 200
    matched_rest = next((r for r in admin_rests.json() if r["id"] == rest_id), None)
    assert matched_rest is not None
    assert matched_rest["dish_count"] == 1

    # 2. Admin toggle status
    patch_resp = client.patch(
        f"/api/v1/admin/restaurants/{rest_id}/status",
        json={"is_active": False},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_active"] is False

    # 3. Admin update restaurant details
    put_resp = client.put(
        f"/api/v1/admin/restaurants/{rest_id}",
        json={"name": "Quán Quản Trị Đã Cập Nhật", "is_active": True, "is_sponsor": False},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["name"] == "Quán Quản Trị Đã Cập Nhật"
    assert put_resp.json()["is_active"] is True
    assert put_resp.json()["is_sponsor"] is False

    # 4. Admin delete restaurant
    del_resp = client.delete(f"/api/v1/admin/restaurants/{rest_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["restaurant_id"] == rest_id

    # 5. Verify deleted
    get_resp = client.get(f"/api/v1/restaurants/{rest_id}")
    assert get_resp.status_code == 404

def test_admin_delete_user(client: TestClient) -> None:
    # 1. Tạo user mới để test xoá
    reg_resp = client.post(
        "/api/v1/auth/user/register",
        json={"email": "user_to_delete@example.com", "password": "pass123delete", "full_name": "Delete Me"},
    )
    assert reg_resp.status_code == 201
    user_id = reg_resp.json()["id"]

    # 2. Xoá user qua admin API
    del_resp = client.delete(f"/api/v1/admin/users/{user_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["user_id"] == user_id

    # 3. Xoá lại lần nữa -> 404
    del_resp_again = client.delete(f"/api/v1/admin/users/{user_id}")
    assert del_resp_again.status_code == 404


def test_admin_statistics_overview_and_behavior(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/user/register",
        json={"email": "stats_behavior@example.com", "password": "pass123stats"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["id"]

    r1 = client.post(
        "/api/v1/restaurants",
        json={
            "name": "Quán Thống Kê A",
            "address": "10 Đường A, Hà Nội",
            "latitude": 21.0285,
            "longitude": 105.8542,
        },
    ).json()["id"]
    r2 = client.post(
        "/api/v1/restaurants",
        json={
            "name": "Quán Thống Kê B",
            "address": "20 Đường B, Hà Nội",
            "latitude": 21.0295,
            "longitude": 105.8552,
        },
    ).json()["id"]

    # Record view & click_route with weather_label
    assert client.post(
        "/api/v1/history",
        json={"user_id": user_id, "restaurant_id": r1, "action_type": "click_route", "weather_label": "Mưa rào"},
    ).status_code == 201
    assert client.post(
        "/api/v1/history",
        json={"user_id": user_id, "restaurant_id": r2, "action_type": "view", "weather_label": "Nắng nóng"},
    ).status_code == 201

    ov = client.get("/api/v1/admin/statistics/overview")
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["total_route_clicks"] >= 1
    assert "total_reviews" in ov_data
    assert "average_rating" in ov_data

    bh = client.get("/api/v1/admin/statistics/behavior")
    assert bh.status_code == 200
    bh_data = bh.json()
    assert any(item["restaurant_id"] == r1 for item in bh_data["top_route_restaurants"])
    assert any(item["restaurant_id"] == r2 for item in bh_data["top_viewed_restaurants"])
    assert len(bh_data["by_time_slot"]) == 4
    assert any(item["label"] == "Mưa rào" for item in bh_data["by_weather"])
