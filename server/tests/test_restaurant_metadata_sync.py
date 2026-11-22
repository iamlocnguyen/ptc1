import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from pydantic import ValidationError

from server.app.models.restaurant import Restaurant
from server.app.schemas.restaurant import RestaurantBase, RestaurantCreate, RestaurantUpdate, RestaurantResponse
from server.app.services.initial_seed_service import InitialSeedService


def test_restaurant_model_fields_and_defaults(db_session: Session):
    """Kiểm tra Model Restaurant có đầy đủ 6 trường metadata mới và giá trị mặc định chuẩn xác."""
    rest = Restaurant(
        name="Quán Test Metadata 1",
        address="123 Trâu Quỳ, Gia Lâm, Hà Nội",
        latitude=21.015,
        longitude=105.937,
        maps_url="https://maps.google.com/?cid=123",
        coords_source="place",
        reviews_count=45,
        is_open=True,
        open_status="open",
        open_status_raw="Đang mở cửa · Đóng cửa vào 22:00",
    )
    db_session.add(rest)
    db_session.commit()
    db_session.refresh(rest)

    assert rest.id is not None
    assert rest.maps_url == "https://maps.google.com/?cid=123"
    assert rest.coords_source == "place"
    assert rest.reviews_count == 45
    assert rest.is_open is True
    assert rest.open_status == "open"
    assert rest.open_status_raw == "Đang mở cửa · Đóng cửa vào 22:00"

    # Dọn dẹp
    db_session.delete(rest)
    db_session.commit()


def test_restaurant_schemas_validation():
    """Kiểm tra Pydantic schemas serialize, deserialize và validate đúng các trường mới."""
    # 1. Hợp lệ
    valid_data = {
        "name": "Bún chả Hà Nội",
        "address": "456 Cổ Bi, Gia Lâm",
        "latitude": 21.02,
        "longitude": 105.94,
        "maps_url": "https://maps.google.com/test",
        "coords_source": "place",
        "reviews_count": 100,
        "is_open": False,
        "open_status": "closed",
        "open_status_raw": "Đã đóng cửa",
    }
    base = RestaurantBase(**valid_data)
    assert base.reviews_count == 100
    assert base.is_open is False
    assert base.open_status == "closed"

    # 2. reviews_count âm -> phải raise ValidationError
    invalid_data = valid_data.copy()
    invalid_data["reviews_count"] = -5
    with pytest.raises(ValidationError):
        RestaurantBase(**invalid_data)

    # 3. RestaurantUpdate cho phép cập nhật từng phần
    update_data = RestaurantUpdate(
        reviews_count=200,
        is_open=True,
        open_status="open",
    )
    assert update_data.reviews_count == 200
    assert update_data.is_open is True
    assert update_data.maps_url is None


def test_sync_restaurant_metadata_idempotent(db_session: Session, tmp_path, monkeypatch):
    """Kiểm tra hàm InitialSeedService.sync_restaurant_metadata chạy chuẩn xác và idempotent."""
    import json

    sample_json = tmp_path / "metadata_sample.json"
    sample_json.write_text(
        json.dumps([
            {
                "name": "Ốc Béo - Gia Lâm",
                "address": "Gia Lâm, Hà Nội",
                "latitude": 21.0151156,
                "longitude": 105.9372734,
                "rating": 4.4,
                "reviews_count": 162,
                "is_open": True,
                "open_status": "Đang mở cửa",
                "open_status_raw": "Mở cửa",
                "maps_url": "https://maps.google.com/?q=oc-beo-gia-lam",
                "coords_source": "google_maps",
            }
        ], ensure_ascii=False),
        encoding="utf-8",
    )
    monkeypatch.setattr(InitialSeedService, "get_json_data_path", staticmethod(lambda: sample_json))

    # Tạo 1 quán ăn mẫu khớp với file JSON (Ốc Béo - Gia Lâm)
    sample_rest = Restaurant(
        name="Ốc Béo - Gia Lâm",
        address="Gia Lâm, Hà Nội",
        latitude=21.0151156,
        longitude=105.9372734,
        description="Quán ốc ngon",
    )
    db_session.add(sample_rest)
    db_session.commit()
    db_session.refresh(sample_rest)

    res1 = InitialSeedService.sync_restaurant_metadata(db_session)
    assert res1["total"] > 0
    assert res1["matched"] >= 1
    assert res1["updated"] >= 1

    # Kiểm tra sau khi sync, quán đã có metadata
    db_session.refresh(sample_rest)
    assert sample_rest.maps_url is not None
    assert sample_rest.reviews_count == 162
    assert sample_rest.is_open is True

    # Lần 2 chạy lại: số update phải bằng 0 do dữ liệu đã khớp (idempotent)
    res2 = InitialSeedService.sync_restaurant_metadata(db_session)
    assert res2["updated"] == 0

    # Dọn dẹp
    db_session.delete(sample_rest)
    db_session.commit()


def test_api_get_restaurant_detail_includes_metadata(client: TestClient, db_session: Session):
    """Kiểm tra API GET /api/v1/restaurants/{id} trả về đầy đủ 6 trường metadata."""
    rest = Restaurant(
        name="Quán API Test Detail",
        address="Đường 179, Gia Lâm, Hà Nội",
        latitude=21.01,
        longitude=105.93,
        maps_url="https://maps.google.com/test-detail",
        coords_source="place",
        reviews_count=88,
        is_open=True,
        open_status="open",
        open_status_raw="Đang mở cửa",
    )
    db_session.add(rest)
    db_session.commit()
    db_session.refresh(rest)

    resp = client.get(f"/api/v1/restaurants/{rest.id}")
    assert resp.status_code == 200
    data = resp.json()

    assert data["maps_url"] == "https://maps.google.com/test-detail"
    assert data["coords_source"] == "place"
    assert data["reviews_count"] == 88
    assert data["is_open"] is True
    assert data["open_status"] == "open"
    assert data["open_status_raw"] == "Đang mở cửa"

    # Dọn dẹp
    db_session.delete(rest)
    db_session.commit()
