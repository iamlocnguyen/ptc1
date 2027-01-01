"""ORM model for recorded weather snapshots (`weather_records`)."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.weather_label import WeatherLabel


class WeatherRecord(Base, table=True):
    """Cached OpenWeatherMap weather records keyed by rounded location and forecast timestamp."""

    __tablename__ = "weather_records"
    __table_args__ = (
        UniqueConstraint("location_key", "forecast_for", name="uq_weather_records_location_forecast"),
        CheckConstraint("humidity IS NULL OR (humidity >= 0 AND humidity <= 100)", name="ck_weather_records_humidity"),
        CheckConstraint("precipitation IS NULL OR precipitation >= 0", name="ck_weather_records_precipitation"),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    location_key: str = Field(
        sa_column=Column(String(50), nullable=False, index=True),
    )
    forecast_for: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    fetched_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )
    temperature: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(5, 2), nullable=True),
    )
    humidity: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(5, 2), nullable=True),
    )
    precipitation: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(7, 2), nullable=True),
    )
    weather_code: Optional[int] = Field(
        default=None,
        sa_column=Column(Integer, nullable=True),
    )
    condition: Optional[str] = Field(
        default=None,
        sa_column=Column(String(100), nullable=True),
    )
    icon: Optional[str] = Field(
        default=None,
        sa_column=Column(String(100), nullable=True),
    )
    weather_label_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("weather_labels.id", ondelete="SET NULL"), nullable=True, index=True),
    )

    weather_label_ref: Optional["WeatherLabel"] = Relationship()
