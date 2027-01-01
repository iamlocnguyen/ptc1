"""ORM model for weather labels (`weather_labels`)."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Identity,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import Field

from server.app.dbs.base import Base


class WeatherLabel(Base, table=True):
    """15 normalized weather labels initialized from Backend source configuration."""

    __tablename__ = "weather_labels"
    __table_args__ = (
        CheckConstraint(
            "min_humidity IS NULL OR (min_humidity >= 0 AND min_humidity <= 100)",
            name="ck_weather_labels_min_humidity",
        ),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    code: str = Field(
        sa_column=Column(String(60), nullable=False, unique=True, index=True),
    )
    name: str = Field(
        sa_column=Column(String(100), nullable=False),
    )
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    min_temp: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(5, 2), nullable=True),
    )
    max_temp: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(5, 2), nullable=True),
    )
    min_humidity: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(5, 2), nullable=True),
    )
    weather_codes: Optional[List[int]] = Field(
        default=None,
        sa_column=Column(ARRAY(Integer), nullable=True),
    )
    priority: int = Field(
        default=0,
        sa_column=Column(SmallInteger, nullable=False, default=0, server_default=text("0")),
    )
    is_active: bool = Field(
        default=True,
        sa_column=Column(Boolean, nullable=False, default=True, server_default=text("true")),
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )
