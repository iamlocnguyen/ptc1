from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "PTC1 FastAPI Server"
    APP_VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: List[str] = ["*"]

    DATABASE_URL: str = "postgresql+psycopg://postgres:2005@localhost:5432/ptc1_db"
    TEST_DATABASE_URL: Optional[str] = "postgresql+psycopg://postgres:2005@localhost:5432/ptc1_test_db"
    DB_ECHO: bool = False
    AUTO_SEED_INITIAL_DATA: bool = True

    # OpenStreetMap (Nominatim) Settings
    NOMINATIM_BASE_URL: str = "https://nominatim.openstreetmap.org"
    NOMINATIM_USER_AGENT: str = "PTC1-FastAPI-Server/0.1.0 (contact@example.com)"
    NOMINATIM_TIMEOUT_SECONDS: float = 8.0

    # OpenWeatherMap Settings
    OPENWEATHERMAP_API_KEY: str = ""
    OPENWEATHERMAP_BASE_URL: str = "https://api.openweathermap.org/data/2.5"
    OPENWEATHERMAP_TIMEOUT_SECONDS: float = 6.0

    # Open-Meteo Settings (mặc định bật — không cần API key, hỗ trợ dự báo theo giờ)
    WEATHER_USE_OPEN_METEO: bool = True
    OPENMETEO_BASE_URL: str = "https://api.open-meteo.com/v1/forecast"
    OPENMETEO_TIMEOUT_SECONDS: float = 6.0
    # Toạ độ mặc định: Học viện Nông nghiệp Việt Nam (HVNN Gia Lâm, Hà Nội)
    DEFAULT_WEATHER_LAT: float = 21.0046
    DEFAULT_WEATHER_LON: float = 105.9387
    DEFAULT_WEATHER_LOCATION_NAME: str = "Học viện Nông nghiệp Việt Nam (HVNN Gia Lâm, Hà Nội)"

    # Cloudinary & Upload Settings
    CLOUDINARY_CLOUD_NAME: Optional[str] = "xorb9yvs"
    CLOUDINARY_API_KEY: Optional[str] = "398559215524827"
    CLOUDINARY_API_SECRET: Optional[str] = "49JfkaFm8T0MCOxVthNweFn2l64"
    UPLOAD_DIR: str = "uploads"


settings = Settings()
