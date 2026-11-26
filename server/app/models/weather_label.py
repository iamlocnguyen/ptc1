from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlmodel import Field, Relationship
from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.category import Category
    from server.app.models.weather import Weather


class WeatherLabel(Base, table=True):
    """Bảng từ điển 15 nhãn ngữ cảnh thời tiết (0..14) chuẩn hóa 3NF."""

    __tablename__ = "weather_labels"
    __table_args__ = (
        CheckConstraint("id >= 0 AND id <= 14", name="ck_weather_labels_id_range"),
    )

    id: int = Field(sa_column=Column(Integer, primary_key=True, autoincrement=False))
    code: str = Field(sa_type=String(60), unique=True, index=True, nullable=False)
    name: str = Field(sa_type=String(100), nullable=False)
    description: Optional[str] = Field(default=None, sa_type=Text, nullable=True)
    is_active: bool = Field(
        default=True,
        sa_column=Column(Boolean, nullable=False, default=True, server_default="true"),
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

    category_links: List["CategoryWeatherLabel"] = Relationship(
        back_populates="weather_label",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    weathers: List["Weather"] = Relationship(
        back_populates="weather_label_ref",
        sa_relationship_kwargs={"passive_deletes": True},
    )


class CategoryWeatherLabel(Base, table=True):
    """Bảng trung gian N-N giữa Categories và WeatherLabels (chuẩn hóa 3NF)."""

    __tablename__ = "category_weather_labels"
    __table_args__ = (
        UniqueConstraint("category_id", "weather_label_id", name="uq_category_weather_label"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    category_id: int = Field(
        sa_column=Column(
            ForeignKey("categories.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    weather_label_id: int = Field(
        sa_column=Column(
            ForeignKey("weather_labels.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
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

    category: Optional["Category"] = Relationship(back_populates="weather_label_links")
    weather_label: Optional["WeatherLabel"] = Relationship(back_populates="category_links")
