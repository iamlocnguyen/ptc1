"""Weather SOLID subpackage (contracts, pure mappers, external provider)."""
from server.app.services.weather.contracts import (
    Clock,
    WeatherCacheProtocol,
    WeatherProvider,
    WeatherReading,
)
from server.app.services.weather.mapper import (
    SEASON_NAME_TO_ID,
    VN_TZ,
    find_weather_data_file,
    map_condition_to_code,
    parse_openweather_payload,
    resolve_fallback_icon,
    resolve_season_for_weather,
    to_vn_datetime,
)
from server.app.services.weather.provider import OpenWeatherMapProvider

__all__ = [
    "Clock",
    "OpenWeatherMapProvider",
    "SEASON_NAME_TO_ID",
    "VN_TZ",
    "WeatherCacheProtocol",
    "WeatherProvider",
    "WeatherReading",
    "find_weather_data_file",
    "map_condition_to_code",
    "parse_openweather_payload",
    "resolve_fallback_icon",
    "resolve_season_for_weather",
    "to_vn_datetime",
]
