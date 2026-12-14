"""Open-Meteo provider and composite fallback provider implementing WeatherProvider (DIP/LSP)."""
import logging
import math
from typing import Callable, Dict, Optional, Sequence, Union

import httpx

from server.app.services.weather.contracts import WeatherProvider
from server.app.typedefs.weather import WeatherRawPayload

logger = logging.getLogger(__name__)


class OpenMeteoProvider:
    """Lấy thời tiết hiện tại và dự báo theo giờ từ Open-Meteo API (miễn phí, không cần API key).

    Tham số:
        base_url: URL endpoint `/v1/forecast` của Open-Meteo.
        client_factory: Factory trả về `httpx.AsyncClient` dùng chung để tái sử dụng kết nối.
        timeout: Thời gian chờ tối đa (giây) cho mỗi yêu cầu HTTP.
        forecast_hours: Số giờ dự báo tương lai cần lấy (mặc định 12 giờ).
    """

    def __init__(
        self,
        *,
        base_url: str = "https://api.open-meteo.com/v1/forecast",
        client_factory: Callable[[], httpx.AsyncClient],
        timeout: float = 6.0,
        forecast_hours: int = 12,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client_factory = client_factory
        self._timeout = timeout
        self._forecast_hours = max(1, min(24, int(forecast_hours)))

    async def fetch_raw(self, lat: float, lon: float) -> Optional[WeatherRawPayload]:
        """Truy vấn dữ liệu thời tiết hiện tại + theo giờ từ Open-Meteo.

        Ném `ValueError` nếu toạ độ không hợp lệ hoặc ngoài miền [-90, 90] / [-180, 180].
        Trả về `None` nếu API lỗi HTTP hoặc mất kết nối để lớp gọi kích hoạt fallback.
        """
        if (
            not math.isfinite(lat)
            or not math.isfinite(lon)
            or not (-90.0 <= lat <= 90.0)
            or not (-180.0 <= lon <= 180.0)
        ):
            raise ValueError(f"Coordinates out of range: lat={lat}, lon={lon}")

        params: Dict[str, Union[str, float, int]] = {
            "latitude": lat,
            "longitude": lon,
            "current": (
                "temperature_2m,apparent_temperature,relative_humidity_2m,"
                "precipitation,rain,weather_code,cloud_cover,wind_speed_10m,uv_index,is_day"
            ),
            "hourly": (
                "temperature_2m,precipitation_probability,precipitation,"
                "weather_code,uv_index"
            ),
            "forecast_hours": self._forecast_hours,
            "timezone": "Asia/Bangkok",
        }
        try:
            http_client = self._client_factory()
            response = await http_client.get(self._base_url, params=params, timeout=self._timeout)
            if response.status_code == 200:
                payload = response.json()
                if isinstance(payload, dict) and isinstance(payload.get("current"), dict):
                    return payload
                logger.warning("Open-Meteo trả về JSON thiếu khối current hợp lệ.")
                return None
            logger.warning(
                "Open-Meteo trả về mã lỗi %s, kích hoạt fallback dự phòng.",
                response.status_code,
            )
        except Exception as exc:
            logger.warning(
                "Không thể kết nối tới Open-Meteo (%s), kích hoạt fallback dự phòng.",
                exc,
            )
        return None


class CompositeWeatherProvider:
    """Provider tổng hợp theo chuỗi ưu tiên (ví dụ: Open-Meteo -> OpenWeatherMap).

    Đảm bảo không trộn trường giữa hai nguồn trong cùng một lần đọc; chỉ chuyển sang
    provider kế tiếp khi provider trước trả `None` hoặc phát sinh lỗi kết nối/HTTP.
    """

    def __init__(self, providers: Sequence[WeatherProvider]) -> None:
        if not providers:
            raise ValueError("CompositeWeatherProvider requires at least one provider")
        self._providers = list(providers)

    async def fetch_raw(self, lat: float, lon: float) -> Optional[WeatherRawPayload]:
        """Thử lần lượt các provider theo thứ tự ưu tiên; giữ nguyên ValueError toạ độ."""
        for provider in self._providers:
            try:
                payload = await provider.fetch_raw(lat, lon)
            except ValueError:
                raise
            except Exception as exc:
                logger.warning("Weather provider %s lỗi (%s), thử nguồn tiếp theo.", type(provider).__name__, exc)
                payload = None
            if isinstance(payload, dict):
                return payload
        return None
