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
        hub_name="Giảng đường Nguyễn Đăng",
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
    assert preset.hub_name == "Giảng đường Nguyễn Đăng"
    assert preset.walking_distance_m == 350.0
    assert preset.restaurant_id == r_hvnn.id


def test_hub_precompute_service_sync_and_purge(db_session: Session, sample_hub_restaurants, monkeypatch: pytest.MonkeyPatch):
    """Kiểm thử cơ chế sync_hub_presets chỉ tính cho HVNN và tự động purge các hub mồ côi (OCEAN_PARK_1)."""
    r_hvnn, r_ocp = sample_hub_restaurants

    # Thêm một bản ghi mồ côi OCEAN_PARK_1 trước để kiểm tra purge tự động
    stale_preset = PrecomputedHubRestaurant(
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
    db_session.add(stale_preset)
    db_session.commit()

    # Mock OSRM table chunk trả về cự ly đi bộ
    def mock_fetch_osrm(hub_lat, hub_lon, destinations, timeout=6.0):
        return [(dest[0], 400.0, 320.0, False) for dest in destinations]

    monkeypatch.setattr(HubPrecomputeService, "_fetch_osrm_table_chunk", mock_fetch_osrm)

    # Chạy sync với bán kính mở rộng 5000m (5km)
    counts = HubPrecomputeService.sync_hub_presets(db_session, force=True, max_walking_distance_m=5000.0)
    assert "HVNN" in counts
    assert "OCEAN_PARK_1" not in counts
    assert counts["HVNN"] >= 1

    # Kiểm tra bản ghi OCEAN_PARK_1 đã bị purge hoàn toàn khỏi database
    stale_count = (
        db_session.query(PrecomputedHubRestaurant)
        .filter(PrecomputedHubRestaurant.hub_code == "OCEAN_PARK_1")
        .count()
    )
    assert stale_count == 0


def test_get_preset_restaurants_api_and_filters(client: TestClient, db_session: Session, sample_hub_restaurants):
    """Kiểm thử endpoint GET /api/v1/restaurants/presets cho hub Giảng đường Nguyễn Đăng và xử lý an toàn hub cũ."""
    r_hvnn, _ = sample_hub_restaurants

    # Dọn dẹp trước khi nạp
    db_session.query(PrecomputedHubRestaurant).delete()
    db_session.commit()

    # Tạo sẵn preset HVNN (Giảng đường Nguyễn Đăng)
    p1 = PrecomputedHubRestaurant(
        hub_code="HVNN",
        hub_name="Giảng đường Nguyễn Đăng",
        hub_lat=21.006256,
        hub_lon=105.932365,
        restaurant_id=r_hvnn.id,
        walking_distance_m=450.0,
        walking_duration_s=360.0,
        straight_distance_m=400.0,
        rank_order=1,
        is_fallback=False,
    )
    db_session.add(p1)
    db_session.commit()

    # 1. Gọi API lấy toàn bộ mặc định
    resp = client.get("/api/v1/restaurants/presets")
    assert resp.status_code == 200
    all_items = resp.json()
    assert len(all_items) >= 1
    for item in all_items:
        assert item["distance_meters"] <= 5000.0
        assert item["distance_km"] <= 5.0
        assert item["hub_code"] == "HVNN"
        assert item["hub_name"] == "Giảng đường Nguyễn Đăng"

    # 2. Gọi API lọc theo HVNN
    resp_hvnn = client.get("/api/v1/restaurants/presets?hub=HVNN")
    assert resp_hvnn.status_code == 200
    hvnn_items = resp_hvnn.json()
    assert len(hvnn_items) >= 1
    assert all(i["hub_code"] == "HVNN" for i in hvnn_items)

    # 3. Gọi API lọc theo OCEAN_PARK_1 (hub cũ đã xoá) -> trả về 200 [] an toàn, không crash
    resp_ocp = client.get("/api/v1/restaurants/presets?hub=OCEAN_PARK_1")
    assert resp_ocp.status_code == 200
    assert resp_ocp.json() == []

    # 4. Gọi API lọc theo hub không tồn tại -> trả về 200 [] an toàn
    resp_unknown = client.get("/api/v1/restaurants/presets?hub=KHONG_TON_TAI")
    assert resp_unknown.status_code == 200
    assert resp_unknown.json() == []
