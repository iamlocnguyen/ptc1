"""Application settings loaded from `.env` (OpenWeatherMap, Nominatim, OSRM, local uploads)."""
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "PTC1 FastAPI Server"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: List[str] = ["*"]

    DATABASE_URL: str = "postgresql+psycopg://postgres:2005@127.0.0.1:54314/ptc1_db"
    TEST_DATABASE_URL: Optional[str] = "postgresql+psycopg://postgres:2005@127.0.0.1:54314/ptc1_test_db"
    DB_ECHO: bool = False
    AUTO_SEED_INITIAL_DATA: bool = True

    # OpenStreetMap Nominatim
    NOMINATIM_BASE_URL: str = "https://nominatim.openstreetmap.org"
    NOMINATIM_USER_AGENT: str = "PTC1-FastAPI-Server/1.0.0 (contact@example.com)"
    NOMINATIM_TIMEOUT_SECONDS: float = 8.0

    # OSRM routing endpoints per transport mode (FOOT, MOTORBIKE, CAR)
    OSRM_FOOT_URL: str = "https://routing.openstreetmap.de/routed-foot/route/v1/driving"
    OSRM_MOTORBIKE_URL: str = "https://routing.openstreetmap.de/routed-bike/route/v1/driving"
    OSRM_CAR_URL: str = "https://routing.openstreetmap.de/routed-car/route/v1/driving"
    OSRM_TIMEOUT_SECONDS: float = 5.0

    # OpenWeatherMap (primary & sole weather provider per Word specification)
    OPENWEATHERMAP_API_KEY: str = ""
    OPENWEATHERMAP_BASE_URL: str = "https://api.openweathermap.org/data/2.5"
    OPENWEATHERMAP_TIMEOUT_SECONDS: float = 6.0

    # Default reference coordinates: Giảng đường Nguyễn Đăng, HVNN
    DEFAULT_WEATHER_LAT: float = 21.0046
    DEFAULT_WEATHER_LON: float = 105.9387
    DEFAULT_WEATHER_LOCATION_NAME: str = "Giảng đường Nguyễn Đăng, Học viện Nông nghiệp Việt Nam"

    # Local image storage on Backend server (JPG/PNG <= 2 MB)
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_IMAGE_BYTES: int = 2 * 1024 * 1024


settings = Settings()
