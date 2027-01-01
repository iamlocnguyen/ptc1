"""Weather subpackage using OpenWeatherMap + 30-min DB caching (`weather_records`)."""
from server.app.services.weather.contracts import (
    Clock,
    HourlyWeatherPoint,
    WeatherCacheProtocol,
    WeatherProvider,
    WeatherReading,
)
from server.app.services.weather.provider import OpenWeatherMapProvider
from server.app.services.weather.service import WeatherService

__all__ = [
    "Clock",
    "HourlyWeatherPoint",
    "OpenWeatherMapProvider",
    "WeatherCacheProtocol",
    "WeatherProvider",
    "WeatherReading",
    "WeatherService",
]
