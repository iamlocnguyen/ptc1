"""Weather API endpoints backed by OpenWeatherMap and `weather_records` / `weather_labels`."""
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from server.app.core.auth import AuthPrincipal, require_admin
from server.app.db.session import get_db
from server.app.schemas.weather import CurrentWeatherResponse, WeatherLabelSummary
from server.app.services.weather.service import WeatherService

router = APIRouter()


@router.get(
    "/current",
    response_model=CurrentWeatherResponse,
)
async def get_current_weather(
    lat: Optional[float] = Query(None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(None, ge=-180.0, le=180.0),
    db: Session = Depends(get_db),
) -> CurrentWeatherResponse:
    """Return current weather from 30-minute `weather_records` cache or OpenWeatherMap."""
    return await WeatherService.fetch_current_weather(db=db, lat=lat, lon=lon)


@router.get(
    "/labels",
    response_model=List[WeatherLabelSummary],
)
def list_weather_labels(
    db: Session = Depends(get_db),
) -> List[WeatherLabelSummary]:
    """Return the 15 fixed weather labels defined in Backend configuration (read-only)."""
    return WeatherService.get_weather_labels_summary(db)


@router.get(
    "/records",
)
def list_weather_records(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
) -> List[Dict[str, object]]:
    """Return recent OpenWeatherMap snapshots persisted in `weather_records`."""
    rows = WeatherService.list_recent_records(db, limit=limit)
    return [
        {
            "id": r.id,
            "location_key": r.location_key,
            "forecast_for": r.forecast_for.isoformat(),
            "fetched_at": r.fetched_at.isoformat(),
            "temperature": float(r.temperature) if r.temperature is not None else None,
            "humidity": float(r.humidity) if r.humidity is not None else None,
            "precipitation": float(r.precipitation) if r.precipitation is not None else None,
            "weather_code": r.weather_code,
            "condition": r.condition,
            "icon": r.icon,
            "weather_label_id": r.weather_label_id,
        }
        for r in rows
    ]
