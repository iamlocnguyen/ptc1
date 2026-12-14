"""SOLID contracts (ISP/DIP) for the weather domain."""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Protocol, Tuple, runtime_checkable

from server.app.typedefs.weather import WeatherRawPayload


@dataclass(frozen=True)
class HourlyWeatherPoint:
    """Một điểm dự báo thời tiết theo giờ (UTC+7)."""

    time: str
    temperature: float
    precipitation_probability: Optional[int] = None
    precipitation: float = 0.0
    weather_code: int = 0
    description: str = ""
    icon_code: str = "01d"
    uv_index: Optional[float] = None


@dataclass(frozen=True)
class WeatherReading:
    """Normalized weather reading produced from either a live provider or fallback."""

    temperature: float
    feels_like: float
    humidity: int
    precipitation: float
    weather_id: int
    condition: str
    description: str
    icon_code: str
    location_name: str
    is_live: bool
    wind_speed_kmh: Optional[float] = None
    uv_index: Optional[float] = None
    precipitation_probability: Optional[int] = None
    cloud_cover: Optional[int] = None
    provider: str = "fallback"
    hourly_forecast: Tuple[HourlyWeatherPoint, ...] = ()

    @property
    def icon_url(self) -> Optional[str]:
        if not self.icon_code:
            return None
        return f"https://openweathermap.org/img/wn/{self.icon_code}@2x.png"


@runtime_checkable
class WeatherProvider(Protocol):
    """Port for fetching raw external weather payloads (DIP)."""

    async def fetch_raw(self, lat: float, lon: float) -> Optional[WeatherRawPayload]:
        """Fetch raw weather payload for coordinates, returning None on failure."""
        ...


@runtime_checkable
class WeatherCacheProtocol(Protocol):
    """Narrow cache port for weather coordinate lookups (ISP)."""

    def get(self, key: Tuple[float, float]) -> Optional[WeatherRawPayload]:
        ...

    def set(self, key: Tuple[float, float], value: WeatherRawPayload, /) -> None:
        ...


@runtime_checkable
class Clock(Protocol):
    """Clock port for deterministic time-based weather/season logic (DIP)."""

    def now(self) -> datetime:
        ...
