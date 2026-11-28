from unittest.mock import AsyncMock, MagicMock, patch
import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from server.app.core.config import settings
from server.app.services.weather_service import WeatherService


@pytest.mark.anyio
async def test_weather_cache_hits_on_rounded_coordinates(db_session: Session):
    """Hai tọa độ cùng cụm ~1km (làm tròn 2 chữ số thập phân) chỉ gọi OpenWeatherMap 1 lần."""
    WeatherService._weather_cache.clear()
    mock_payload = {
        "coord": {"lat": 21.004, "lon": 105.934},
        "weather": [{"id": 800, "main": "Clear", "description": "trời quang", "icon": "01d"}],
        "main": {"temp": 33.0, "feels_like": 35.0, "humidity": 60},
        "name": "Gia Lâm",
    }
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = mock_payload

    mock_client = AsyncMock(spec=httpx.AsyncClient)
    mock_client.get.return_value = mock_resp

    with patch.object(settings, "OPENWEATHERMAP_API_KEY", "mock-cache-key"):
        res1 = await WeatherService.fetch_current_weather(
            db=db_session, lat=21.001, lon=105.931, client=mock_client, use_cache=True
        )
        res2 = await WeatherService.fetch_current_weather(
            db=db_session, lat=21.004, lon=105.934, client=mock_client, use_cache=True
        )

    assert res1.is_live is True
    assert res2.is_live is True
    assert res2.temperature == 33.0
    assert mock_client.get.await_count == 1


def test_context_rules_crud_endpoints(client: TestClient):
    """Kiểm tra CRUD đầy đủ cho /api/v1/context-rules."""
    create_payload = {
        "rule_code": "TEST_RULE_SUMMER",
        "rule_name": "Trưa nắng nóng test",
        "weather_condition": "SUNNY",
        "min_temp": 32.0,
        "max_temp": 40.0,
        "suggested_tags": ["đồ uống", "thanh mát", "nước ép"],
        "is_active": True,
    }
    res_create = client.post("/api/v1/context-rules", json=create_payload)
    assert res_create.status_code == 201
    created = res_create.json()
    rule_id = created["id"]
    assert created["rule_code"] == "TEST_RULE_SUMMER"
    assert created["suggested_tags"] == ["đồ uống", "thanh mát", "nước ép"]

    res_list = client.get("/api/v1/context-rules")
    assert res_list.status_code == 200
    assert any(r["id"] == rule_id for r in res_list.json())

    res_update = client.put(
        f"/api/v1/context-rules/{rule_id}",
        json={"min_temp": 30.0, "is_active": False},
    )
    assert res_update.status_code == 200
    assert res_update.json()["min_temp"] == 30.0
    assert res_update.json()["is_active"] is False

    res_delete = client.delete(f"/api/v1/context-rules/{rule_id}")
    assert res_delete.status_code == 200
    assert not any(r["id"] == rule_id for r in client.get("/api/v1/context-rules").json())


def test_contextual_recommendations_includes_active_context_tags(client: TestClient):
    """API gợi ý trả về trường active_context_tags trong context."""
    res = client.get(
        "/api/v1/recommendations/contextual?lat=21.0062&lon=105.9341&temp=34.0&weather_code=hot"
    )
    assert res.status_code == 200
    ctx = res.json()["context"]
    assert "active_context_tags" in ctx
    assert isinstance(ctx["active_context_tags"], list)
