import pytest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import select, text

from server.app.models.restaurant import Restaurant


def test_postgis_location_column_automatically_populated(db_session: Session):
    """Kiểm tra cột PostGIS 'location' được PostgreSQL tự động sinh từ lat/lon (Generated Column)."""
    restaurant = Restaurant(
        name="Phở Bát Đàn",
        address="49 Bát Đàn, Hà Nội",
        latitude=21.0335,
        longitude=105.8471,
    )
    db_session.add(restaurant)
    db_session.commit()
    db_session.refresh(restaurant)

    # Truy vấn PostGIS kiểm tra toạ độ geometry qua ST_AsText
    stmt = text("SELECT ST_AsText(location) FROM restaurants WHERE id = :id")
    point_text = db_session.execute(stmt, {"id": restaurant.id}).scalar()
    assert point_text is not None
    assert point_text.startswith("POINT(105.8471 21.0335)")


def test_find_nearby_restaurants_within_radius(client: TestClient):
    """
    Kiểm tra tìm kiếm quán ăn xung quanh vị trí khách hàng:
    - Vị trí khách: Hồ Hoàn Kiếm (lat: 21.0287, lon: 105.8523)
    - Quán 1: Phở Bát Đàn (cách ~760m)
    - Quán 2: Bún Chả Lê Văn Hưu (cách ~1.6km)
    - Quán 3: Bánh Đa Cua Hải Phòng (cách ~90km)
    Khi tìm bán kính 3km -> Chỉ ra Quán 1 & Quán 2, sắp xếp từ gần đến xa.
    """
    # Tạo 3 quán
    client.post(
        "/api/v1/restaurants",
        json={
            "name": "Phở Bát Đàn",
            "address": "49 Bát Đàn, Hoàn Kiếm, Hà Nội",
            "latitude": 21.0335,
            "longitude": 105.8471,
        },
    )
    client.post(
        "/api/v1/restaurants",
        json={
            "name": "Bún Chả Hương Liên",
            "address": "24 Lê Văn Hưu, Hai Bà Trưng, Hà Nội",
            "latitude": 21.0145,
            "longitude": 105.8525,
        },
    )
    client.post(
        "/api/v1/restaurants",
        json={
            "name": "Bánh Đa Cua Bể Hải Phòng",
            "address": "Trần Phú, Ngô Quyền, Hải Phòng",
            "latitude": 20.8449,
            "longitude": 106.6881,
        },
    )

    # Khách đứng ở Hồ Hoàn Kiếm, tìm quán trong bán kính 3000 mét (hoặc 3.0 km)
    response = client.get(
        "/api/v1/restaurants/nearby",
        params={
            "lat": 21.0287,
            "lon": 105.8523,
            "radius": 3000,
        },
    )
    assert response.status_code == status.HTTP_200_OK
    items = response.json()

    # Thử gọi bằng đơn vị km (radius=3.0) -> kết quả cũng phải tương đương
    response_km = client.get(
        "/api/v1/restaurants/nearby",
        params={
            "lat": 21.0287,
            "lon": 105.8523,
            "radius": 3.0,
        },
    )
    assert response_km.status_code == status.HTTP_200_OK
    assert len(response_km.json()) == 2

    # Chỉ có 2 quán tại Hà Nội nằm trong bán kính 3km
    assert len(items) == 2

    # Quán gần hơn phải đứng trước
    assert items[0]["name"] == "Phở Bát Đàn"
    assert items[0]["distance_km"] < 1.0
    assert items[0]["distance_meters"] < 1000

    assert items[1]["name"] == "Bún Chả Hương Liên"
    assert items[1]["distance_km"] > items[0]["distance_km"]


def test_find_nearby_restaurants_empty_when_out_of_range(client: TestClient):
    """Kiểm tra khi không có quán nào trong bán kính tìm kiếm -> trả về danh sách rỗng."""
    response = client.get(
        "/api/v1/restaurants/nearby",
        params={
            "lat": 8.6000,
            "lon": 104.7000,
            "radius": 5000,
        },
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


def test_calculate_distance_to_specific_restaurant(client: TestClient):
    """Kiểm tra tính khoảng cách từ toạ độ người dùng đến một quán ăn cụ thể."""
    res_create = client.post(
        "/api/v1/restaurants",
        json={
            "name": "Phở Bát Đàn",
            "address": "49 Bát Đàn, Hoàn Kiếm, Hà Nội",
            "latitude": 21.0335,
            "longitude": 105.8471,
        },
    )
    res_id = res_create.json()["id"]

    # Người dùng từ Hồ Gươm tính khoảng cách tới quán
    response = client.get(
        f"/api/v1/restaurants/{res_id}/distance",
        params={
            "lat": 21.0287,
            "lon": 105.8523,
        },
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["restaurant_id"] == res_id
    assert data["restaurant_name"] == "Phở Bát Đàn"
    # Khoảng cách khoảng 758 mét (~0.76 km)
    assert 700 <= data["distance_meters"] <= 800
    assert 0.70 <= data["distance_km"] <= 0.85


def test_nearby_restaurants_include_hours(client: TestClient):
    """Kiểm tra API tìm quán gần đây trả về chính xác trường open_time và close_time."""
    client.post(
        "/api/v1/restaurants",
        json={
            "name": "Bún Ốc Phố Cổ",
            "address": "11 Hàng Bạc, Hà Nội",
            "latitude": 21.0340,
            "longitude": 105.8510,
            "open_time": "06:00",
            "close_time": "14:00",
        },
    )

    response = client.get(
        "/api/v1/restaurants/nearby",
        params={
            "lat": 21.0340,
            "lon": 105.8510,
            "radius": 1000,
        },
    )
    assert response.status_code == status.HTTP_200_OK
    items = response.json()
    assert len(items) >= 1
    found = next((i for i in items if i["name"] == "Bún Ốc Phố Cổ"), None)
    assert found is not None
    assert found["open_time"] == "06:00"
    assert found["close_time"] == "14:00"


def test_nearby_restaurants_default_radius_2km(client: TestClient):
    """Kiểm tra khi không truyền tham số radius, API mặc định áp dụng bán kính 2.0 km."""
    # Quán cách toạ độ test ~1.2 km (nằm trong 2km)
    client.post(
        "/api/v1/restaurants",
        json={
            "name": "Bún Riêu Cua Trâu Quỳ",
            "address": "Số 68 Trâu Quỳ, Gia Lâm, Hà Nội",
            "latitude": 21.0040,
            "longitude": 105.9320,
        },
    )

    response = client.get(
        "/api/v1/restaurants/nearby",
        params={
            "lat": 21.0046,
            "lon": 105.9387,
            # Không truyền radius -> mặc định 2.0 km
        },
    )
    assert response.status_code == status.HTTP_200_OK
    items = response.json()
    assert len(items) >= 1
    found = next((r for r in items if r["name"] == "Bún Riêu Cua Trâu Quỳ"), None)
    assert found is not None
    assert found["distance_km"] <= 2.0
    assert found["applied_radius_km"] == 2.0
    assert found["is_fallback"] is False


def test_nearby_restaurants_hybrid_auto_fallback_when_sparse(client: TestClient):
    """
    Kiểm tra cơ chế Hybrid Search Auto-Fallback:
    - Khi người dùng ở toạ độ thưa quán (ví dụ vùng ven Kiêu Kỵ).
    - Quán ở khoảng cách ~3.2km (vượt quá 2km nhưng nằm trong 5km).
    - Với auto_expand=True (mặc định): Backend tự động mở rộng bán kính lên 5km để hiển thị quán.
    - Với auto_expand=False: Trả về danh sách rỗng đúng theo bán kính nghiêm ngặt 2km.
    """
    client.post(
        "/api/v1/restaurants",
        json={
            "name": "Lẩu Dê Kiêu Kỵ",
            "address": "Kiêu Kỵ, Gia Lâm, Hà Nội",
            "latitude": 20.9800,
            "longitude": 105.9650,
        },
    )

    # Toạ độ khách cách quán ~3.5km
    guest_lat = 21.0046
    guest_lon = 105.9387

    # 1. Gọi với auto_expand=True -> Tự động fallback lên 5km
    res_fallback = client.get(
        "/api/v1/restaurants/nearby",
        params={
            "lat": guest_lat,
            "lon": guest_lon,
            "radius": 2.0,
            "auto_expand": True,
        },
    )
    assert res_fallback.status_code == status.HTTP_200_OK
    items_fallback = res_fallback.json()
    found_fallback = next((r for r in items_fallback if r["name"] == "Lẩu Dê Kiêu Kỵ"), None)
    assert found_fallback is not None
    assert 2.0 < found_fallback["distance_km"] <= 5.0
    assert found_fallback["is_fallback"] is True
    assert found_fallback["applied_radius_km"] == 5.0
    assert res_fallback.headers.get("x-is-fallback") == "true"
    assert res_fallback.headers.get("x-applied-radius-km") == "5.0"

    # 2. Gọi với auto_expand=False -> Chế độ nghiêm ngặt, không trả quán nằm ngoài 2km
    res_strict = client.get(
        "/api/v1/restaurants/nearby",
        params={
            "lat": guest_lat,
            "lon": guest_lon,
            "radius": 2.0,
            "auto_expand": False,
        },
    )
    assert res_strict.status_code == status.HTTP_200_OK
    items_strict = res_strict.json()
    found_strict = next((r for r in items_strict if r["name"] == "Lẩu Dê Kiêu Kỵ"), None)
    assert found_strict is None


def test_nearby_restaurants_include_image_url_happy_and_null_s1(client: TestClient):
    """Kiểm tra /nearby trả đủ image_url (cả quán có ảnh lẫn quán NULL + nhánh fallback 5km)."""
    sample_url = "https://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1/dishes/r338_mi_sushi/d1226.jpg"
    client.post(
        "/api/v1/restaurants",
        json={
            "name": "Sushi Trâu Quỳ",
            "address": "91 Ngô Xuân Quảng, Gia Lâm, Hà Nội",
            "latitude": 21.0055,
            "longitude": 105.9365,
            "image_url": sample_url,
        },
    )
    client.post(
        "/api/v1/restaurants",
        json={
            "name": "Quán Không Ảnh Vùng Ven",
            "address": "Kiêu Kỵ, Gia Lâm, Hà Nội",
            "latitude": 20.9800,
            "longitude": 105.9650,
            "image_url": None,
        },
    )

    res_near = client.get(
        "/api/v1/restaurants/nearby",
        params={"lat": 21.0046, "lon": 105.9387, "radius": 2.0, "auto_expand": False},
    )
    assert res_near.status_code == status.HTTP_200_OK
    sushi = next((r for r in res_near.json() if r["name"] == "Sushi Trâu Quỳ"), None)
    assert sushi is not None
    assert sushi["image_url"] == sample_url

    # Nhánh auto_expand=True khi đứng gần quán vùng ven không có ảnh (S1 null image_url)
    res_fb = client.get(
        "/api/v1/restaurants/nearby",
        params={"lat": 20.9801, "lon": 105.9651, "radius": 2.0, "auto_expand": True},
    )
    assert res_fb.status_code == status.HTTP_200_OK
    no_img = next((r for r in res_fb.json() if r["name"] == "Quán Không Ảnh Vùng Ven"), None)
    assert no_img is not None
    assert "image_url" in no_img
    assert no_img["image_url"] is None
