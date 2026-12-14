"""Pure weather mapping, timezone, season, and data-file resolution functions (SRP)."""
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Tuple

from server.app.services.weather.contracts import HourlyWeatherPoint, WeatherReading
from server.app.typedefs.common import NumericInput
from server.app.typedefs.weather import WeatherRawPayload

VN_TZ = timezone(timedelta(hours=7))

SEASON_NAME_TO_ID: dict[str, int] = {
    "spring": 1,
    "summer": 2,
    "autumn": 3,
    "winter": 4,
    "all_year": 5,
}

# Ánh xạ mã WMO của Open-Meteo sang (owm_weather_id, owm_condition_main, mô tả tiếng Việt, mã icon OWM gốc).
# Giữ owm_weather_id tương thích tuyệt đối với weather_encoder & weather_food_rules hiện có.
WMO_WEATHER_MAP: dict[int, tuple[int, str, str, str]] = {
    0: (800, "Clear", "Trời quang đãng", "01"),
    1: (801, "Clouds", "Trời ít mây", "02"),
    2: (802, "Clouds", "Trời có mây rải rác", "03"),
    3: (804, "Clouds", "Trời nhiều mây", "04"),
    45: (741, "Fog", "Trời có sương mù", "50"),
    48: (741, "Fog", "Sương mù ẩm lạnh", "50"),
    51: (300, "Drizzle", "Mưa phùn nhẹ", "09"),
    53: (301, "Drizzle", "Mưa phùn vừa", "09"),
    55: (302, "Drizzle", "Mưa phùn dày", "09"),
    56: (311, "Drizzle", "Mưa phùn lạnh nhẹ", "09"),
    57: (312, "Drizzle", "Mưa phùn lạnh dày", "09"),
    61: (500, "Rain", "Mưa nhẹ", "10"),
    63: (501, "Rain", "Mưa vừa", "10"),
    65: (502, "Rain", "Mưa to", "10"),
    66: (511, "Rain", "Mưa lạnh nhẹ", "13"),
    67: (511, "Rain", "Mưa lạnh nặng hạt", "13"),
    71: (600, "Snow", "Tuyết rơi nhẹ", "13"),
    73: (601, "Snow", "Tuyết rơi vừa", "13"),
    75: (602, "Snow", "Tuyết rơi dày", "13"),
    77: (611, "Snow", "Mưa tuyết hạt nhỏ", "13"),
    80: (520, "Rain", "Mưa rào nhẹ", "09"),
    81: (521, "Rain", "Mưa rào vừa", "09"),
    82: (522, "Rain", "Mưa rào rất to", "09"),
    85: (620, "Snow", "Mưa tuyết rào nhẹ", "13"),
    86: (621, "Snow", "Mưa tuyết rào mạnh", "13"),
    95: (200, "Thunderstorm", "Có dông kèm sấm sét", "11"),
    96: (201, "Thunderstorm", "Mưa dông kèm gió giật", "11"),
    99: (202, "Thunderstorm", "Dông bão mạnh kèm mưa đá", "11"),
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
    data: Optional[WeatherRawPayload],
    *,
    now: Optional[datetime] = None,
    default_location_name: str = "Gia Lâm, Hà Nội",
    is_live: bool = False,
) -> WeatherReading:
    """Parse an OpenWeatherMap payload into a normalized WeatherReading with safe fallback."""
    if isinstance(data, Mapping):
        main_obj = data.get("main")
        if isinstance(main_obj, Mapping) and "temp" in main_obj:
            temp_val = _safe_float(main_obj.get("temp"))
            if temp_val is not None:
                feels_val = _safe_float(main_obj.get("feels_like"), temp_val)
                feels_like = feels_val if feels_val is not None else temp_val
                humidity_val = _safe_int(main_obj.get("humidity"), 65)
                humidity = humidity_val if humidity_val is not None else 65
                rain_raw = data.get("rain")
                rain_obj: Mapping[str, object] = rain_raw if isinstance(rain_raw, Mapping) else {}
                precip_raw = rain_obj.get("1h")
                if precip_raw is None:
                    precip_raw = rain_obj.get("3h")
                precip_val = _safe_float(precip_raw, 0.0)
                precipitation = precip_val if precip_val is not None else 0.0
                weather_list = data.get("weather")
                w0_raw = weather_list[0] if isinstance(weather_list, list) and weather_list else None
                w0: Mapping[str, object] = w0_raw if isinstance(w0_raw, Mapping) else {}
                w_id_val = _safe_int(w0.get("id"), 800)
                w_id = w_id_val if w_id_val is not None else 800
                condition = str(w0.get("main") or "Clear")
                desc = str(w0.get("description") or "Trời quang mát mẻ")
                icon_code = str(w0.get("icon") or "01d")
                raw_name = str(data.get("name") or "").strip()
                if raw_name.lower() in ("xom pho", "xóm phố"):
                    location_name = "Gia Lâm, Hà Nội"
                else:
                    location_name = raw_name or default_location_name
                return WeatherReading(
                    temperature=temp_val,
                    feels_like=feels_like,
                    humidity=humidity,
                    precipitation=precipitation,
                    weather_id=w_id,
                    condition=condition,
                    description=desc,
                    icon_code=icon_code,
                    location_name=location_name,
                    is_live=is_live,
                    provider="openweathermap" if is_live else "fallback",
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
        provider="fallback",
    )


def map_wmo_to_descriptor(wmo_code: Optional[int], *, is_day: bool = True) -> Tuple[int, str, str, str]:
    """Quy đổi mã thời tiết WMO sang `(weather_id kiểu OWM, condition, mô tả tiếng Việt, icon_code)`.

    Khi gặp mã WMO lạ chưa có trong bảng, trả về trạng thái mây trung tính thay vì lỗi hay fallback nguồn khác.
    """
    suffix = "d" if is_day else "n"
    if wmo_code is not None and wmo_code in WMO_WEATHER_MAP:
        owm_id, condition, desc_vi, icon_prefix = WMO_WEATHER_MAP[wmo_code]
        return owm_id, condition, desc_vi, f"{icon_prefix}{suffix}"
    return 802, "Clouds", "Thời tiết thay đổi", f"03{suffix}"


def _safe_float(value: object, default: Optional[float] = None) -> Optional[float]:
    """Chuyển đổi giá trị JSON thô sang số thực hữu hạn, trả `default` khi rỗng hoặc NaN/Inf."""
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return default
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return parsed if math.isfinite(parsed) else default


def _safe_int(value: object, default: Optional[int] = None) -> Optional[int]:
    """Chuyển đổi giá trị JSON thô sang số nguyên làm tròn gần nhất."""
    parsed = _safe_float(value, None)
    return int(round(parsed)) if parsed is not None else default


def _resolve_openmeteo_location_name(
    lat: Optional[float],
    lon: Optional[float],
    default_location_name: str,
) -> str:
    """Suy ra tên khu vực tiếng Việt gọn từ toạ độ Open-Meteo (không chứa chuỗi trạm thô)."""
    if lat is None or lon is None:
        return default_location_name
    if abs(lat - 21.0046) <= 0.04 and abs(lon - 105.9387) <= 0.04:
        return "Gia Lâm, Hà Nội"
    if 20.85 <= lat <= 21.15 and 105.70 <= lon <= 106.05:
        return "Hà Nội"
    return default_location_name


def parse_openmeteo_payload(
    data: Optional[WeatherRawPayload],
    *,
    now: Optional[datetime] = None,
    default_location_name: str = "Gia Lâm, Hà Nội",
    is_live: bool = False,
) -> WeatherReading:
    """Chuyển đổi payload JSON từ Open-Meteo (`/v1/forecast`) thành `WeatherReading` chuẩn hoá tiếng Việt."""
    if not isinstance(data, Mapping):
        return parse_openweather_payload(None, now=now, default_location_name=default_location_name, is_live=False)
    current = data.get("current")
    if not isinstance(current, Mapping):
        return parse_openweather_payload(None, now=now, default_location_name=default_location_name, is_live=False)
    temp = _safe_float(current.get("temperature_2m"))
    if temp is None:
        return parse_openweather_payload(None, now=now, default_location_name=default_location_name, is_live=False)

    feels_like = _safe_float(current.get("apparent_temperature"), temp) or temp
    humidity = max(0, min(100, _safe_int(current.get("relative_humidity_2m"), 65) or 65))
    precip_val = _safe_float(current.get("precipitation"))
    rain_val = _safe_float(current.get("rain"))
    precipitation = max(0.0, precip_val if precip_val is not None else (rain_val or 0.0))
    wmo_code = _safe_int(current.get("weather_code"), 0) or 0
    is_day_raw = current.get("is_day")
    if is_day_raw is None:
        local_dt = to_vn_datetime(now)
        is_day = 6 <= local_dt.hour < 18
    elif isinstance(is_day_raw, bool):
        is_day = is_day_raw
    else:
        parsed_day = _safe_int(is_day_raw, 1)
        is_day = bool(parsed_day if parsed_day is not None else 1)

    w_id, condition, desc_vi, icon_code = map_wmo_to_descriptor(wmo_code, is_day=is_day)
    wind_speed_kmh = _safe_float(current.get("wind_speed_10m"))
    uv_index = _safe_float(current.get("uv_index"))
    cloud_cover_raw = _safe_int(current.get("cloud_cover"))
    cloud_cover = max(0, min(100, cloud_cover_raw)) if cloud_cover_raw is not None else None

    hourly_points: List[HourlyWeatherPoint] = []
    hourly = data.get("hourly")
    if isinstance(hourly, Mapping):
        raw_times = hourly.get("time")
        if isinstance(raw_times, list):
            times: List[object] = raw_times
            raw_temps = hourly.get("temperature_2m")
            raw_probs = hourly.get("precipitation_probability")
            raw_precips = hourly.get("precipitation")
            raw_codes = hourly.get("weather_code")
            raw_uvs = hourly.get("uv_index")
            temps: List[object] = raw_temps if isinstance(raw_temps, list) else []
            probs: List[object] = raw_probs if isinstance(raw_probs, list) else []
            precips: List[object] = raw_precips if isinstance(raw_precips, list) else []
            codes: List[object] = raw_codes if isinstance(raw_codes, list) else []
            uvs: List[object] = raw_uvs if isinstance(raw_uvs, list) else []
            for idx, raw_time in enumerate(times[:12]):
                if not isinstance(raw_time, str) or not raw_time.strip():
                    continue
                h_temp = _safe_float(temps[idx] if idx < len(temps) else None)
                if h_temp is None:
                    continue
                h_prob_raw = _safe_int(probs[idx] if idx < len(probs) else None)
                h_prob = max(0, min(100, h_prob_raw)) if h_prob_raw is not None else None
                h_precip = max(0.0, _safe_float(precips[idx] if idx < len(precips) else None, 0.0) or 0.0)
                h_code = _safe_int(codes[idx] if idx < len(codes) else None, wmo_code) or 0
                h_uv = _safe_float(uvs[idx] if idx < len(uvs) else None)
                # Xác định ngày/đêm cho từng giờ dựa theo chuỗi giờ cục bộ (06h..17h là ngày)
                h_is_day = is_day
                try:
                    parsed_hour = datetime.fromisoformat(raw_time.strip()).hour
                    h_is_day = 6 <= parsed_hour < 18
                except ValueError:
                    pass
                _, _, h_desc, h_icon = map_wmo_to_descriptor(h_code, is_day=h_is_day)
                hourly_points.append(
                    HourlyWeatherPoint(
                        time=raw_time.strip(),
                        temperature=round(h_temp, 1),
                        precipitation_probability=h_prob,
                        precipitation=round(h_precip, 2),
                        weather_code=h_code,
                        description=h_desc,
                        icon_code=h_icon,
                        uv_index=round(h_uv, 1) if h_uv is not None else None,
                    )
                )

    current_precip_prob = (
        hourly_points[0].precipitation_probability if hourly_points else None
    )
    lat = _safe_float(data.get("latitude"))
    lon = _safe_float(data.get("longitude"))
    location_name = _resolve_openmeteo_location_name(lat, lon, default_location_name)

    return WeatherReading(
        temperature=temp,
        feels_like=feels_like,
        humidity=humidity,
        precipitation=precipitation,
        weather_id=w_id,
        condition=condition,
        description=desc_vi,
        icon_code=icon_code,
        location_name=location_name,
        is_live=is_live,
        wind_speed_kmh=round(wind_speed_kmh, 1) if wind_speed_kmh is not None else None,
        uv_index=round(uv_index, 1) if uv_index is not None else None,
        precipitation_probability=current_precip_prob,
        cloud_cover=cloud_cover,
        provider="open-meteo" if is_live else "fallback",
        hourly_forecast=tuple(hourly_points),
    )


def parse_weather_payload(
    data: Optional[WeatherRawPayload],
    *,
    now: Optional[datetime] = None,
    default_location_name: str = "Gia Lâm, Hà Nội",
    is_live: bool = False,
) -> WeatherReading:
    """Tự động nhận diện định dạng payload (Open-Meteo hoặc OpenWeatherMap) và chuẩn hoá về `WeatherReading`."""
    if isinstance(data, Mapping):
        current = data.get("current")
        if isinstance(current, Mapping) and "temperature_2m" in current:
            return parse_openmeteo_payload(
                data,
                now=now,
                default_location_name=default_location_name,
                is_live=is_live,
            )
    return parse_openweather_payload(
        data,
        now=now,
        default_location_name=default_location_name,
        is_live=is_live,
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
