"""SOLID contracts (ISP/DIP) for the weather domain."""
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional, Protocol, Tuple, runtime_checkable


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

    @property
    def icon_url(self) -> Optional[str]:
        if not self.icon_code:
            return None
        return f"https://openweathermap.org/img/wn/{self.icon_code}@2x.png"


@runtime_checkable
class WeatherProvider(Protocol):
    """Port for fetching raw external weather payloads (DIP)."""

    async def fetch_raw(self, lat: float, lon: float) -> Optional[dict[str, Any]]:
        """Fetch raw weather payload for coordinates, returning None on failure."""
        ...


@runtime_checkable
class WeatherCacheProtocol(Protocol):
    """Narrow cache port for weather coordinate lookups (ISP)."""

    def get(self, key: Tuple[float, float]) -> Optional[dict[str, Any]]:
        ...

    def set(self, key: Tuple[float, float], value: dict[str, Any]) -> None:
        ...


@runtime_checkable
class Clock(Protocol):
    """Clock port for deterministic time-based weather/season logic (DIP)."""

    def now(self) -> datetime:
        ...
