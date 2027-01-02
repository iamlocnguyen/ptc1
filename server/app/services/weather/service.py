"""Weather service using OpenWeatherMap and 30-minute DB caching via `WeatherRepository`."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import logging
from typing import Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from server.app.cores.config import settings
from server.app.cores.recommendation_config import (
    DEFAULT_LOCATION_LAT,
    DEFAULT_LOCATION_LON,
    WEATHER_CACHE_TTL_MINUTES,
)
from server.app.dtos.weather import CurrentWeatherResponse
from server.app.models.weather_record import WeatherRecord
from server.app.repositories.weather_repository import WeatherRepository

logger = logging.getLogger(__name__)


def build_location_key(lat: float, lon: float) -> str:
    """Round coordinates to 2 decimal places (~1.1 km grid)."""
    return f"{round(float(lat), 2):.2f},{round(float(lon), 2):.2f}"


class WeatherService:
    """Fetches current weather from OpenWeatherMap and caches snapshots for 30 minutes in `weather_records`."""

    _shared_http_client: Optional[httpx.AsyncClient] = None

    @classmethod
    def get_shared_client(cls) -> httpx.AsyncClient:
        if cls._shared_http_client is None or cls._shared_http_client.is_closed:
            cls._shared_http_client = httpx.AsyncClient(timeout=settings.OPENWEATHERMAP_TIMEOUT_SECONDS)
        return cls._shared_http_client

    @staticmethod
    def get_valid_cached_record(
        db: Session,
        location_key: str,
        now: Optional[datetime] = None,
    ) -> Optional[WeatherRecord]:
        """Return the latest `weather_records` row for `location_key` fetched within 30 minutes."""
        ref_now = now or datetime.now(timezone.utc)
        cutoff = ref_now - timedelta(minutes=WEATHER_CACHE_TTL_MINUTES)
        return WeatherRepository(db).find_valid_cached_record(location_key, cutoff)

    @staticmethod
    async def fetch_from_openweathermap(lat: float, lon: float) -> Optional[Dict[str, object]]:
        """Call OpenWeatherMap Current Weather API; return parsed dict or None on failure."""
        api_key = (settings.OPENWEATHERMAP_API_KEY or "").strip()
        if not api_key:
            return None
        url = f"{settings.OPENWEATHERMAP_BASE_URL.rstrip('/')}/weather"
        params = {
            "lat": round(float(lat), 4),
            "lon": round(float(lon), 4),
            "appid": api_key,
            "units": "metric",
            "lang": "vi",
        }
        try:
            client = WeatherService.get_shared_client()
            resp = await client.get(url, params=params)
            if resp.status_code != 200:
                logger.warning("OpenWeatherMap returned HTTP %s", resp.status_code)
                return None
            payload = resp.json()
            main = payload.get("main") or {}
            weather_arr = payload.get("weather") or [{}]
            w0 = weather_arr[0] if weather_arr else {}
            rain = payload.get("rain") or {}
            precip = rain.get("1h") if isinstance(rain, dict) else 0.0
            if precip is None and isinstance(rain, dict):
                precip = rain.get("3h", 0.0)
            return {
                "temperature": float(main.get("temp")) if main.get("temp") is not None else None,
                "humidity": float(main.get("humidity")) if main.get("humidity") is not None else None,
                "precipitation": float(precip or 0.0),
                "weather_code": int(w0.get("id")) if w0.get("id") is not None else None,
                "condition": str(w0.get("description") or w0.get("main") or "Ôn hòa"),
                "icon": str(w0.get("icon") or "01d"),
                "location_name": str(payload.get("name") or settings.DEFAULT_WEATHER_LOCATION_NAME),
            }
        except Exception as exc:
            logger.warning("OpenWeatherMap request failed: %s", exc)
            return None

    @staticmethod
    def _upsert_weather_record(
        repo: WeatherRepository,
        loc_key: str,
        now: datetime,
        temp: Optional[float],
        hum: Optional[float],
        precip: float,
        wcode: Optional[int],
        condition: str,
        icon: str,
    ) -> WeatherRecord:
        forecast_for = now.replace(minute=(now.minute // 30) * 30, second=0, microsecond=0)
        rec = repo.find_by_location_and_slot(loc_key, forecast_for)
        if rec is None:
            rec = WeatherRecord(location_key=loc_key, forecast_for=forecast_for)
            repo.add(rec)
        rec.fetched_at = now
        rec.temperature = Decimal(str(round(float(temp), 2))) if temp is not None else None
        rec.humidity = Decimal(str(round(float(hum), 2))) if hum is not None else None
        rec.precipitation = Decimal(str(round(max(0.0, float(precip or 0.0)), 2)))
        rec.weather_code = int(wcode) if wcode is not None else None
        rec.condition = str(condition or "")[:100]
        rec.icon = str(icon or "")[:100]
        repo.commit()
        repo.refresh(rec)
        return rec

    @staticmethod
    def get_current_weather_record_sync(
        db: Session,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
    ) -> Optional[WeatherRecord]:
        """Synchronous helper used by the recommendation engine to fetch or read cached current weather."""
        repo = WeatherRepository(db)
        eff_lat = float(lat) if lat is not None else DEFAULT_LOCATION_LAT
        eff_lon = float(lon) if lon is not None else DEFAULT_LOCATION_LON
        loc_key = build_location_key(eff_lat, eff_lon)
        now = datetime.now(timezone.utc)

        cached = WeatherService.get_valid_cached_record(db, loc_key, now=now)
        if cached is not None:
            return cached

        api_key = (settings.OPENWEATHERMAP_API_KEY or "").strip()
        if api_key:
            try:
                url = f"{settings.OPENWEATHERMAP_BASE_URL.rstrip('/')}/weather"
                resp = httpx.get(
                    url,
                    params={
                        "lat": round(eff_lat, 4),
                        "lon": round(eff_lon, 4),
                        "appid": api_key,
                        "units": "metric",
                        "lang": "vi",
                    },
                    timeout=settings.OPENWEATHERMAP_TIMEOUT_SECONDS,
                )
                if resp.status_code == 200:
                    payload = resp.json()
                    main = payload.get("main") or {}
                    w0 = (payload.get("weather") or [{}])[0]
                    rain = payload.get("rain") or {}
                    precip = float((rain.get("1h") if isinstance(rain, dict) else 0.0) or 0.0)
                    temp = float(main.get("temp")) if main.get("temp") is not None else None
                    hum = float(main.get("humidity")) if main.get("humidity") is not None else None
                    wcode = int(w0.get("id")) if w0.get("id") is not None else None
                    return WeatherService._upsert_weather_record(
                        repo=repo,
                        loc_key=loc_key,
                        now=now,
                        temp=temp,
                        hum=hum,
                        precip=precip,
                        wcode=wcode,
                        condition=str(w0.get("description") or w0.get("main") or "Ôn hòa"),
                        icon=str(w0.get("icon") or "01d"),
                    )
            except Exception as exc:
                logger.warning("Sync OpenWeatherMap fetch failed: %s", exc)

        return None

    @staticmethod
    async def fetch_current_weather(
        db: Session,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
    ) -> CurrentWeatherResponse:
        """Fetch current weather (using 30-min DB cache or OpenWeatherMap) and return API DTO."""
        repo = WeatherRepository(db)
        eff_lat = float(lat) if lat is not None else DEFAULT_LOCATION_LAT
        eff_lon = float(lon) if lon is not None else DEFAULT_LOCATION_LON
        loc_key = build_location_key(eff_lat, eff_lon)
        now = datetime.now(timezone.utc)

        record = WeatherService.get_valid_cached_record(db, loc_key, now=now)
        location_name = settings.DEFAULT_WEATHER_LOCATION_NAME
        source = "database_cache"

        if record is None:
            fetched = await WeatherService.fetch_from_openweathermap(eff_lat, eff_lon)
            if fetched is not None:
                source = "openweathermap"
                location_name = str(fetched.get("location_name") or location_name)
                record = WeatherService._upsert_weather_record(
                    repo=repo,
                    loc_key=loc_key,
                    now=now,
                    temp=fetched["temperature"],  # type: ignore[arg-type]
                    hum=fetched["humidity"],  # type: ignore[arg-type]
                    precip=float(fetched["precipitation"] or 0.0),
                    wcode=fetched["weather_code"],  # type: ignore[arg-type]
                    condition=str(fetched["condition"] or "Ôn hòa"),
                    icon=str(fetched["icon"] or "01d"),
                )
            else:
                source = "neutral_fallback"

        if record is not None:
            temp_val = float(record.temperature) if record.temperature is not None else 25.0
            hum_val = int(round(float(record.humidity))) if record.humidity is not None else 65
            precip_val = float(record.precipitation) if record.precipitation is not None else 0.0
            cond_val = (record.condition or "Ôn hòa").strip()
            icon_val = record.icon or "01d"
        else:
            temp_val = 25.0
            hum_val = 65
            precip_val = 0.0
            cond_val = "Ôn hòa"
            icon_val = "01d"

        return CurrentWeatherResponse(
            temperature=temp_val,
            feels_like=temp_val,
            humidity=hum_val,
            precipitation=precip_val,
            condition=cond_val,
            description=cond_val,
            icon=icon_val,
            location_name=location_name,
            latitude=eff_lat,
            longitude=eff_lon,
            db_condition=cond_val,
            is_live=(source == "openweathermap"),
            provider=source,
            recommended_categories=[],
        )

    @staticmethod
    def list_recent_records(db: Session, limit: int = 50) -> List[WeatherRecord]:
        """Return recent cached weather records for diagnostics."""
        return WeatherRepository(db).list_recent_records(limit=limit)
