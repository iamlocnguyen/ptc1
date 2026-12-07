"""Pure weather mapping, timezone, season, and data-file resolution functions (SRP)."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional, Tuple

from server.app.services.weather.contracts import WeatherReading

VN_TZ = timezone(timedelta(hours=7))

SEASON_NAME_TO_ID: dict[str, int] = {
    "spring": 1,
    "summer": 2,
    "autumn": 3,
    "winter": 4,
    "all_year": 5,
}


def to_vn_datetime(now: Optional[datetime] = None) -> datetime:
    """Convert any datetime (or current time) into Vietnam timezone (UTC+7)."""
    if now is None:
        return datetime.now(VN_TZ)
    if now.tzinfo is None:
        return now.replace(tzinfo=VN_TZ)
    return now.astimezone(VN_TZ)


def resolve_fallback_icon(now: Optional[datetime] = None) -> str:
    """Return day/night fallback OpenWeather icon code based on Vietnam local time."""
    local = to_vn_datetime(now)
    return "02n" if (local.hour >= 18 or local.hour < 6) else "02d"


def resolve_season_for_weather(month: int, temp: float) -> Tuple[str, int]:
    """Resolve target season name and DB season_id from month and temperature."""
    if not (1 <= month <= 12):
        raise ValueError(f"Month must be between 1 and 12, got {month}")

    if month in (2, 3, 4):
        current_season = "spring"
    elif month in (5, 6, 7):
        current_season = "summer"
    elif month in (8, 9, 10):
        current_season = "autumn"
    else:
        current_season = "winter"

    if temp >= 30.0:
        target_season = "summer"
    elif temp <= 18.0:
        target_season = "winter"
    else:
        target_season = current_season

    return target_season, SEASON_NAME_TO_ID.get(target_season, 1)


def map_condition_to_code(
    temp: float,
    condition_main: Optional[str] = None,
    description: Optional[str] = None,
    weather_id: Optional[int] = None,
) -> str:
    """Map real weather metrics to one of 4 system codes: rainy, cold, hot, mild."""
    cond_lower = (condition_main or "").lower()
    desc_lower = (description or "").lower()

    if (
        (weather_id is not None and 200 <= weather_id < 600)
        or cond_lower in ("rain", "drizzle", "thunderstorm")
        or "mưa" in desc_lower
    ):
        return "rainy"

    if temp <= 18.0 or (weather_id is not None and 600 <= weather_id < 700):
        return "cold"

    if temp >= 30.0:
        return "hot"

    return "mild"


def parse_openweather_payload(
    data: Optional[dict[str, Any]],
    *,
    now: Optional[datetime] = None,
    default_location_name: str = "Gia Lâm, Hà Nội",
    is_live: bool = False,
) -> WeatherReading:
    """Parse an OpenWeatherMap payload into a normalized WeatherReading with safe fallback."""
    if isinstance(data, dict) and isinstance(data.get("main"), dict) and "temp" in data["main"]:
        main = data["main"]
        temp = float(main["temp"])
        feels_like = float(main.get("feels_like", temp))
        humidity = int(main.get("humidity", 65))
        rain_obj = data.get("rain") or {}
        if not isinstance(rain_obj, dict):
            rain_obj = {}
        precipitation = float(rain_obj.get("1h", rain_obj.get("3h", 0.0)) or 0.0)
        weather_list = data.get("weather")
        w0 = weather_list[0] if isinstance(weather_list, list) and weather_list and isinstance(weather_list[0], dict) else {}
        w_id = int(w0.get("id", 800))
        condition = str(w0.get("main", "Clear"))
        desc = str(w0.get("description", "Trời quang mát mẻ"))
        icon_code = str(w0.get("icon", "01d"))
        raw_name = str(data.get("name") or "").strip()
        if raw_name.lower() in ("xom pho", "xóm phố"):
            location_name = "Gia Lâm, Hà Nội"
        else:
            location_name = raw_name or default_location_name
        return WeatherReading(
            temperature=temp,
            feels_like=feels_like,
            humidity=humidity,
            precipitation=precipitation,
            weather_id=w_id,
            condition=condition,
            description=desc,
            icon_code=icon_code,
            location_name=location_name,
            is_live=is_live,
        )

    return WeatherReading(
        temperature=26.0,
        feels_like=26.5,
        humidity=65,
        precipitation=0.0,
        weather_id=800,
        condition="Clear",
        description="Thời tiết mát mẻ",
        icon_code=resolve_fallback_icon(now),
        location_name=default_location_name,
        is_live=False,
    )


def find_weather_data_file(*filenames: str, anchor: Optional[Path] = None) -> Optional[Path]:
    """Locate weather seed data files across ancestor directories from the repo root."""
    start = (anchor or Path(__file__)).resolve()
    for filename in filenames:
        if not filename:
            continue
        for base in start.parents:
            for candidate in (
                base / "scripts" / "data" / "weather" / filename,
                base / "scripts" / filename,
                base / filename,
            ):
                if candidate.is_file():
                    return candidate
    return None
