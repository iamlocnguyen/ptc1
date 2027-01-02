"""Pydantic DTOs for `weather_records` and current weather telemetry."""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from server.app.dtos.category import CategoryResponse


class WeatherRecordResponse(BaseModel):
    """Cached OpenWeatherMap record from `weather_records`."""

    id: int
    location_key: str
    forecast_for: datetime
    fetched_at: datetime
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    precipitation: Optional[float] = None
    weather_code: Optional[int] = None
    condition: Optional[str] = None
    icon: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class CurrentWeatherResponse(BaseModel):
    """Current weather telemetry returned by `GET /api/v1/weather/current`."""

    temperature: float = Field(...)
    feels_like: Optional[float] = Field(None)
    humidity: Optional[int] = Field(None)
    precipitation: Optional[float] = Field(None)
    condition: str = Field(...)
    description: str = Field(...)
    icon: Optional[str] = Field(None)
    icon_url: Optional[str] = Field(None)
    latitude: float = Field(...)
    longitude: float = Field(...)
    location_name: Optional[str] = Field(None)
    db_condition: Optional[str] = Field(None)
    recommended_categories: List[CategoryResponse] = Field(default_factory=list)
    is_live: bool = Field(True)
    provider: str = Field("openweathermap")
