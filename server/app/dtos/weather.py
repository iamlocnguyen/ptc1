"""Pydantic DTOs for `weather_labels`, `weather_records`, and current weather (Tables 3.41 & 3.43)."""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field
from server.app.dtos.category import CategoryResponse


class WeatherLabelResponse(BaseModel):
    """Normalized weather label from `weather_labels` (Table 3.41)."""

    id: int
    code: str
    name: str
    description: Optional[str] = None
    min_temp: Optional[float] = None
    max_temp: Optional[float] = None
    min_humidity: Optional[float] = None
    weather_codes: Optional[List[int]] = None
    priority: int = 0
    is_active: bool = True
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WeatherRecordResponse(BaseModel):
    """Cached OpenWeatherMap record from `weather_records` (Table 3.43)."""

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
    weather_label_id: Optional[int] = None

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
    weather_label: Optional[int] = Field(None, ge=0)
    weather_label_name: Optional[str] = Field(None)
    recommended_categories: List[CategoryResponse] = Field(default_factory=list)
    is_live: bool = Field(True)
    provider: str = Field("openweathermap")


class WeatherLabelSummary(BaseModel):
    """Summary of one of the 15 default weather labels (Table 3.42)."""

    label: int = Field(..., ge=0)
    code: str = Field(...)
    name_vi: str = Field(...)
    criteria: str = Field(...)
    sample_count: int = Field(0, ge=0)
    recommended_category_ids: List[int] = Field(default_factory=list)
