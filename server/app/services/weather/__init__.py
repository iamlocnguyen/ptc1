"""Weather SOLID subpackage (contracts, pure mappers, external provider)."""
from server.app.services.weather.contracts import (
    Clock,
    HourlyWeatherPoint,
    WeatherCacheProtocol,
    WeatherProvider,
    WeatherReading,
)
from server.app.services.weather.mapper import (
    SEASON_NAME_TO_ID,
    VN_TZ,
    WMO_WEATHER_MAP,
    find_weather_data_file,
    map_condition_to_code,
    map_wmo_to_descriptor,
    parse_openmeteo_payload,
    parse_openweather_payload,
    parse_weather_payload,
    resolve_fallback_icon,
    resolve_season_for_weather,
    to_vn_datetime,
)
from server.app.services.weather.open_meteo_provider import (
    CompositeWeatherProvider,
    OpenMeteoProvider,
)
from server.app.services.weather.provider import OpenWeatherMapProvider

__all__ = [
    "Clock",
    "CompositeWeatherProvider",
    "HourlyWeatherPoint",
    "OpenMeteoProvider",
    "OpenWeatherMapProvider",
    "SEASON_NAME_TO_ID",
    "VN_TZ",
    "WMO_WEATHER_MAP",
    "WeatherCacheProtocol",
    "WeatherProvider",
    "WeatherReading",
    "find_weather_data_file",
    "map_condition_to_code",
    "map_wmo_to_descriptor",
    "parse_openmeteo_payload",
    "parse_openweather_payload",
    "parse_weather_payload",
    "resolve_fallback_icon",
    "resolve_season_for_weather",
    "to_vn_datetime",
]
