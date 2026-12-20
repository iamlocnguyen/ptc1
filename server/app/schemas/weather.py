from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field, field_validator, computed_field
from server.app.schemas.category import CategoryResponse


class HourlyWeatherItem(BaseModel):
    hour: int = Field(..., ge=0, le=23)
    temperature: float = Field(...)
    humidity: float = Field(...)
    precipitation: float = Field(0.0)
    weather_code: int = Field(0)
    condition: str = Field(...)
    icon: str = Field(...)

    @computed_field
    @property
    def hour_display(self) -> str:
        """Định dạng khung giờ 12-hour AM/PM (vd: 7:00 AM)."""
        from server.app.core.time_utils import format_hour_12h
        return format_hour_12h(self.hour) or ""


class WeatherBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=60)
    pattern_code: Optional[str] = Field(None, max_length=50)
    hour: Optional[int] = Field(None, ge=0, le=23)
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=5000)
    temperature: Optional[float] = Field(None, ge=-50.0, le=60.0)
    humidity: Optional[float] = Field(None, ge=0.0, le=100.0)
    precipitation: Optional[float] = Field(0.0)
    weather_code: Optional[int] = Field(0)
    condition: Optional[str] = Field(None, max_length=100)
    icon: Optional[str] = Field(None, max_length=100)
    season_id: Optional[int] = Field(None, ge=1, le=5)
    season: Optional[str] = Field(None, max_length=50)
    label: Optional[int] = Field(None, ge=0, le=14)
    sort_order: int = Field(0, ge=0)
    is_active: bool = Field(True)

    @field_validator("code")
    @classmethod
    def validate_code(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Mã thời tiết không được để trống.")
        return v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Tên thời tiết không được để trống.")
        return v


class WeatherCreate(WeatherBase):
    pass


class WeatherUpdate(BaseModel):
    pattern_code: Optional[str] = Field(None, max_length=50)
    hour: Optional[int] = Field(None, ge=0, le=23)
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=5000)
    temperature: Optional[float] = Field(None, ge=-50.0, le=60.0)
    humidity: Optional[float] = Field(None, ge=0.0, le=100.0)
    precipitation: Optional[float] = None
    weather_code: Optional[int] = None
    condition: Optional[str] = Field(None, max_length=100)
    icon: Optional[str] = Field(None, max_length=100)
    season_id: Optional[int] = Field(None, ge=1, le=5)
    season: Optional[str] = Field(None, max_length=50)
    sort_order: Optional[int] = Field(None, ge=0)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Tên thời tiết không được để trống.")
            return v
        return None


class WeatherResponse(WeatherBase):
    id: int
    created_at: datetime

    @computed_field
    @property
    def hour_display(self) -> Optional[str]:
        """Khung giờ định dạng trực quan 12-hour AM/PM (vd: 7:00 AM, 12:00 PM)."""
        from server.app.core.time_utils import format_hour_12h
        return format_hour_12h(self.hour)

    @computed_field
    @property
    def season_name(self) -> Optional[str]:
        """Tên tiếng Việt của mùa (Xuân, Hạ, Thu, Đông, Quanh năm)."""
        mapping = {1: "Xuân", 2: "Hạ", 3: "Thu", 4: "Đông", 5: "Quanh năm"}
        if self.season_id in mapping:
            return mapping[self.season_id]
        if self.season:
            code_mapping = {"spring": "Xuân", "summer": "Hạ", "autumn": "Thu", "winter": "Đông", "all_year": "Quanh năm"}
            return code_mapping.get(self.season.lower())
        return None

    model_config = ConfigDict(from_attributes=True)


class HourlyWeatherPointSchema(BaseModel):
    """Một mốc dự báo thời tiết theo giờ (tiếng Việt)."""

    time: str = Field(...)
    temperature: float = Field(...)
    precipitation_probability: Optional[int] = Field(None)
    precipitation: float = Field(0.0)
    weather_code: int = Field(0)
    description: str = Field("")
    icon_url: Optional[str] = Field(None)
    uv_index: Optional[float] = Field(None)


class CurrentWeatherResponse(BaseModel):
    temperature: float = Field(...)
    feels_like: Optional[float] = Field(None)
    humidity: Optional[int] = Field(None)
    precipitation: Optional[float] = Field(None)
    precipitation_probability: Optional[int] = Field(None)
    wind_speed_kmh: Optional[float] = Field(None)
    uv_index: Optional[float] = Field(None)
    cloud_cover: Optional[int] = Field(None)
    condition: str = Field(...)
    description: str = Field(...)
    icon: Optional[str] = Field(None)
    icon_url: Optional[str] = Field(None)
    latitude: float = Field(...)
    longitude: float = Field(...)
    location_name: Optional[str] = Field(None)
    db_condition: Optional[str] = Field(None)
    weather_label: Optional[int] = Field(None, ge=0, le=14)
    weather_label_name: Optional[str] = Field(None)
    matched_weather: Optional[WeatherResponse] = Field(None)
    recommended_categories: List[CategoryResponse] = Field(
        default_factory=list,
    )
    is_live: bool = Field(True)
    provider: str = Field("fallback")
    hourly_forecast: List[HourlyWeatherPointSchema] = Field(
        default_factory=list,
    )


class WeatherLabelSummary(BaseModel):
    """Tóm tắt 1 trong 15 nhãn ngữ cảnh thời tiết (0..14) cho Web Admin."""

    label: int = Field(..., ge=0, le=14)
    code: str = Field(...)
    name_vi: str = Field(...)
    criteria: str = Field(...)
    sample_count: int = Field(0, ge=0)
    recommended_category_ids: List[int] = Field(
        default_factory=list,
    )


class WeatherPagedResponse(BaseModel):
    """Kết quả phân trang từ server cho danh sách bản ghi thời tiết."""

    items: List[WeatherResponse] = Field(default_factory=list)
    total: int = Field(0, ge=0)
    limit: int = Field(20, ge=1)
    offset: int = Field(0, ge=0)
