import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from server.app.models.hub_preset import PrecomputedHubRestaurant
from server.app.models.restaurant import Restaurant
from server.app.services.hub_precompute_service import HubPrecomputeService, DEFAULT_HUBS


@pytest.fixture
def sample_hub_restaurants(db_session: Session):
    """Tạo 2 quán mẫu nằm gần HVNN và Ocean Park 1 để phục vụ kiểm thử."""
    r_hvnn = Restaurant(
        name="Quán Cơm Nông Nghiệp Test",
        address="Khu Giảng đường Nguyễn Đăng, Trâu Quỳ, Gia Lâm, Hà Nội",
        latitude=21.006500,
        longitude=105.932500,
        is_active=True,
    )
    r_ocp = Restaurant(
        name="Quán Nướng Ocean Park Test",
        address="Vincom Mega Mall Ocean Park 1, Đa Tốn, Gia Lâm, Hà Nội",
        latitude=20.993200,
        longitude=105.950200,
        is_active=True,
    )
    db_session.add(r_hvnn)
    db_session.add(r_ocp)
    db_session.commit()
    db_session.refresh(r_hvnn)
    db_session.refresh(r_ocp)
    return r_hvnn, r_ocp


def test_hub_preset_table_and_model(db_session: Session, sample_hub_restaurants):
    """Kiểm thử tính toàn vẹn của Model PrecomputedHubRestaurant và ràng buộc DB."""
    r_hvnn, _ = sample_hub_restaurants

    # Thêm bản ghi mẫu
    preset = PrecomputedHubRestaurant(
        hub_code="HVNN",
        hub_name="Học viện Nông nghiệp Việt Nam",
        hub_lat=21.006256,
        hub_lon=105.932365,
        restaurant_id=r_hvnn.id,
        walking_distance_m=350.0,
        walking_duration_s=280.0,
        straight_distance_m=320.0,
        rank_order=1,
        is_fallback=False,
    )
    db_session.add(preset)
    db_session.commit()
    db_session.refresh(preset)

    assert preset.id is not None
    assert preset.hub_code == "HVNN"
    assert preset.walking_distance_m == 350.0
    assert preset.restaurant_id == r_hvnn.id


def test_hub_precompute_service_sync(db_session: Session, sample_hub_restaurants, monkeypatch: pytest.MonkeyPatch):
    """Kiểm thử cơ chế sync_hub_presets và fallback khi OSRM phản hồi."""
    r_hvnn, r_ocp = sample_hub_restaurants

    # Mock OSRM table chunk trả về cự ly đi bộ
    def mock_fetch_osrm(hub_lat, hub_lon, destinations, timeout=6.0):
        # Trả về cự ly đi bộ 400m cho mỗi điểm
        return [(dest[0], 400.0, 320.0, False) for dest in destinations]

    monkeypatch.setattr(HubPrecomputeService, "_fetch_osrm_table_chunk", mock_fetch_osrm)

    counts = HubPrecomputeService.sync_hub_presets(db_session, force=True, max_walking_distance_m=2000.0)
    assert "HVNN" in counts
    assert "OCEAN_PARK_1" in counts
    assert counts["HVNN"] >= 1
    assert counts["OCEAN_PARK_1"] >= 1


def test_get_preset_restaurants_api_and_filters(client: TestClient, db_session: Session, sample_hub_restaurants):
    """Kiểm thử endpoint GET /api/v1/restaurants/presets với bộ lọc hub."""
    r_hvnn, r_ocp = sample_hub_restaurants

    # Tạo sẵn 2 preset trong db
    p1 = PrecomputedHubRestaurant(
        hub_code="HVNN",
        hub_name="Học viện Nông nghiệp Việt Nam",
        hub_lat=21.006256,
        hub_lon=105.932365,
        restaurant_id=r_hvnn.id,
        walking_distance_m=450.0,
        walking_duration_s=360.0,
        straight_distance_m=400.0,
        rank_order=1,
        is_fallback=False,
    )
    p2 = PrecomputedHubRestaurant(
        hub_code="OCEAN_PARK_1",
        hub_name="Vinhomes Ocean Park 1",
        hub_lat=20.993000,
        hub_lon=105.950000,
        restaurant_id=r_ocp.id,
        walking_distance_m=650.0,
        walking_duration_s=520.0,
        straight_distance_m=580.0,
        rank_order=1,
        is_fallback=False,
    )
    db_session.add(p1)
    db_session.add(p2)
    db_session.commit()

    # 1. Gọi API lấy toàn bộ
    resp = client.get("/api/v1/restaurants/presets")
    assert resp.status_code == 200
    all_items = resp.json()
    assert len(all_items) >= 2
    for item in all_items:
        assert item["distance_meters"] <= 2000.0
        assert item["distance_km"] <= 2.0
        assert item["hub_code"] in ["HVNN", "OCEAN_PARK_1"]

    # 2. Gọi API lọc theo HVNN
    resp_hvnn = client.get("/api/v1/restaurants/presets?hub=HVNN")
    assert resp_hvnn.status_code == 200
    hvnn_items = resp_hvnn.json()
    assert len(hvnn_items) >= 1
    assert all(i["hub_code"] == "HVNN" for i in hvnn_items)

    # 3. Gọi API lọc theo OCEAN_PARK_1
    resp_ocp = client.get("/api/v1/restaurants/presets?hub=OCEAN_PARK_1")
    assert resp_ocp.status_code == 200
    ocp_items = resp_ocp.json()
    assert len(ocp_items) >= 1
    assert all(i["hub_code"] == "OCEAN_PARK_1" for i in ocp_items)
