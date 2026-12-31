"""Weather service using OpenWeatherMap and 30-minute DB caching in `weather_records`."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import logging
from typing import Dict, List, Optional, Tuple

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from server.app.core.config import settings
from server.app.core.recommendation_config import (
    DEFAULT_LOCATION_LAT,
    DEFAULT_LOCATION_LON,
    WEATHER_CACHE_TTL_MINUTES,
)
from server.app.models.weather_label import WeatherLabel
from server.app.models.weather_record import WeatherRecord
from server.app.schemas.weather import CurrentWeatherResponse, WeatherLabelSummary

logger = logging.getLogger(__name__)

VN_TZ = timezone(timedelta(hours=7))


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def build_location_key(lat: float, lon: float) -> str:
    """Round coordinates to 2 decimal places per Table 3.58 (~1.1 km grid)."""
    return f"{round(float(lat), 2):.2f},{round(float(lon), 2):.2f}"


def resolve_weather_label_from_db(
    db: Session,
    temperature: Optional[float],
    humidity: Optional[float],
    weather_code: Optional[int],
) -> Optional[WeatherLabel]:
    """Match OpenWeatherMap telemetry against active `weather_labels` ordered by priority DESC.

    A label matches only when ALL of its declared non-null criteria are satisfied:
    `weather_codes`, `min_temp`, `max_temp`, `min_humidity`.
    """
    labels = list(
        db.scalars(
            select(WeatherLabel)
            .where(WeatherLabel.is_active.is_(True))
            .order_by(WeatherLabel.priority.desc(), WeatherLabel.id.asc())
        ).all()
    )
    fallback_mild: Optional[WeatherLabel] = None
    for lbl in labels:
        if lbl.code == "MILD":
            fallback_mild = lbl
        if lbl.weather_codes:
            if weather_code is None or int(weather_code) not in lbl.weather_codes:
                continue
        if lbl.min_temp is not None:
            if temperature is None or float(temperature) < float(lbl.min_temp):
                continue
        if lbl.max_temp is not None:
            if temperature is None or float(temperature) > float(lbl.max_temp):
                continue
        if lbl.min_humidity is not None:
            if humidity is None or float(humidity) < float(lbl.min_humidity):
                continue
        return lbl
    return fallback_mild


class WeatherService:
    """Fetches current weather from OpenWeatherMap, caches 30 min in `weather_records`, and resolves labels."""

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
        return db.scalars(
            select(WeatherRecord)
            .where(
                WeatherRecord.location_key == location_key,
                WeatherRecord.fetched_at >= cutoff,
            )
            .order_by(desc(WeatherRecord.fetched_at))
            .limit(1)
        ).first()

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
    def get_current_weather_record_sync(
        db: Session,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
    ) -> Tuple[Optional[WeatherRecord], Optional[WeatherLabel]]:
        """Synchronous helper used by the recommendation engine to fetch or read cached weather."""
        eff_lat = float(lat) if lat is not None else DEFAULT_LOCATION_LAT
        eff_lon = float(lon) if lon is not None else DEFAULT_LOCATION_LON
        loc_key = build_location_key(eff_lat, eff_lon)
        now = datetime.now(timezone.utc)

        cached = WeatherService.get_valid_cached_record(db, loc_key, now=now)
        if cached is not None:
            lbl = db.get(WeatherLabel, cached.weather_label_id) if cached.weather_label_id else None
            return cached, lbl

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
                    lbl = resolve_weather_label_from_db(db, temp, hum, wcode)
                    forecast_for = now.replace(minute=(now.minute // 30) * 30, second=0, microsecond=0)
                    rec = db.scalars(
                        select(WeatherRecord).where(
                            WeatherRecord.location_key == loc_key,
                            WeatherRecord.forecast_for == forecast_for,
                        )
                    ).first()
                    if rec is None:
                        rec = WeatherRecord(
                            location_key=loc_key,
                            forecast_for=forecast_for,
                        )
                        db.add(rec)
                    rec.fetched_at = now
                    rec.temperature = Decimal(str(round(temp, 2))) if temp is not None else None
                    rec.humidity = Decimal(str(round(hum, 2))) if hum is not None else None
                    rec.precipitation = Decimal(str(round(max(0.0, precip), 2)))
                    rec.weather_code = wcode
                    rec.condition = str(w0.get("description") or w0.get("main") or "")[:100]
                    rec.icon = str(w0.get("icon") or "")[:100]
                    rec.weather_label_id = int(lbl.id) if lbl and lbl.id is not None else None
                    db.commit()
                    db.refresh(rec)
                    return rec, lbl
            except Exception as exc:
                logger.warning("Sync OpenWeatherMap fetch failed: %s", exc)

        mild_lbl = db.scalars(select(WeatherLabel).where(WeatherLabel.code == "MILD")).first()
        return None, mild_lbl

    @staticmethod
    async def fetch_current_weather(
        db: Session,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
    ) -> CurrentWeatherResponse:
        """Fetch current weather (using 30-min DB cache or OpenWeatherMap) and return API schema."""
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
                temp = fetched["temperature"]
                hum = fetched["humidity"]
                wcode = fetched["weather_code"]
                lbl = resolve_weather_label_from_db(db, temp, hum, wcode)  # type: ignore[arg-type]
                forecast_for = now.replace(minute=(now.minute // 30) * 30, second=0, microsecond=0)
                record = db.scalars(
                    select(WeatherRecord).where(
                        WeatherRecord.location_key == loc_key,
                        WeatherRecord.forecast_for == forecast_for,
                    )
                ).first()
                if record is None:
                    record = WeatherRecord(location_key=loc_key, forecast_for=forecast_for)
                    db.add(record)
                record.fetched_at = now
                record.temperature = Decimal(str(round(float(temp), 2))) if temp is not None else None
                record.humidity = Decimal(str(round(float(hum), 2))) if hum is not None else None
                record.precipitation = Decimal(str(round(max(0.0, float(fetched["precipitation"] or 0.0)), 2)))
                record.weather_code = int(wcode) if wcode is not None else None
                record.condition = str(fetched["condition"] or "")[:100]
                record.icon = str(fetched["icon"] or "")[:100]
                record.weather_label_id = int(lbl.id) if lbl and lbl.id is not None else None
                db.commit()
                db.refresh(record)
            else:
                source = "neutral_fallback"

        if record is not None:
            lbl = db.get(WeatherLabel, record.weather_label_id) if record.weather_label_id else None
            label_id = int(lbl.id) if lbl and lbl.id is not None else None
            label_code = lbl.code if lbl else "MILD"
            label_name = lbl.name if lbl else "Ôn hòa"
            temp_val = float(record.temperature) if record.temperature is not None else 25.0
            hum_val = int(round(float(record.humidity))) if record.humidity is not None else 65
            precip_val = float(record.precipitation) if record.precipitation is not None else 0.0
            cond_val = record.condition or label_name
            icon_val = record.icon or "01d"
        else:
            label_id = None
            label_code = "MILD"
            label_name = "Ôn hòa"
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
            weather_code=label_code,
            condition=cond_val,
            description=label_name,
            icon=icon_val,
            location_name=location_name,
            latitude=eff_lat,
            longitude=eff_lon,
            weather_label=label_id,
            weather_label_name=label_name,
            provider=source,
            suggested_categories=[],
        )

    @staticmethod
    def get_weather_labels_summary(db: Session) -> List[WeatherLabelSummary]:
        """Return the 15 fixed weather labels ordered by priority DESC."""
        labels = list(
            db.scalars(
                select(WeatherLabel).order_by(WeatherLabel.priority.desc(), WeatherLabel.id.asc())
            ).all()
        )
        return [
            WeatherLabelSummary(
                label=int(lbl.id or 0),
                code=lbl.code,
                name_vi=lbl.name,
                criteria=lbl.description or "",
                sample_count=0,
                category_ids=[],
            )
            for lbl in labels
        ]

    @staticmethod
    def list_recent_records(db: Session, limit: int = 50) -> List[WeatherRecord]:
        """Return recent cached weather records for diagnostics."""
        return list(
            db.scalars(
                select(WeatherRecord).order_by(desc(WeatherRecord.fetched_at)).limit(limit)
            ).all()
        )
