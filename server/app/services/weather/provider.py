"""Concrete OpenWeatherMap provider implementing WeatherProvider (DIP/LSP)."""
import logging
from typing import Callable, Dict, Optional, Union

import httpx

from server.app.typedefs.weather import WeatherRawPayload

logger = logging.getLogger(__name__)


class OpenWeatherMapProvider:
    """Fetches current weather payloads from OpenWeatherMap REST API."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        client_factory: Callable[[], httpx.AsyncClient],
        timeout: float = 5.0,
    ) -> None:
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")
        self._client_factory = client_factory
        self._timeout = timeout

    async def fetch_raw(self, lat: float, lon: float) -> Optional[WeatherRawPayload]:
        if not self._api_key:
            return None
        if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
            raise ValueError(f"Coordinates out of range: lat={lat}, lon={lon}")

        url = f"{self._base_url}/weather"
        params: Dict[str, Union[str, float]] = {
            "lat": lat,
            "lon": lon,
            "appid": self._api_key,
            "units": "metric",
            "lang": "vi",
        }
        try:
            http_client = self._client_factory()
            response = await http_client.get(url, params=params, timeout=self._timeout)
            if response.status_code == 200:
                payload = response.json()
                return payload if isinstance(payload, dict) else None
            logger.warning(
                "OpenWeatherMap trả về mã lỗi %s, dùng fallback mặc định.",
                response.status_code,
            )
        except Exception as exc:
            logger.warning(
                "Không thể kết nối tới OpenWeatherMap (%s), kích hoạt fallback dự phòng.",
                exc,
            )
        return None
