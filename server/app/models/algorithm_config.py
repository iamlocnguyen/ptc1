from datetime import datetime, timezone
from typing import Dict, List, Optional
from sqlalchemy import Column, DateTime, Float, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field
from server.app.db.base import Base
from server.app.typedefs.common import AllergenRuleMapping


class AlgorithmConfig(Base, table=True):
    """Bảng lưu cấu hình động toàn bộ tham số và từ điển của thuật toán CARS."""

    __tablename__ = "algorithm_configs"

    id: Optional[int] = Field(default=None, primary_key=True)
    config_key: str = Field(
        default="default",
        sa_column=Column(String(50), unique=True, index=True, nullable=False),
    )
    weights_personalized: Dict[str, float] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False),
    )
    weights_cold_start: Dict[str, float] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False),
    )
    weather_blend_category_pct: float = Field(
        default=0.65,
        sa_column=Column(Float, nullable=False, default=0.65),
    )
    budget_ceilings: Dict[str, float] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False),
    )
    bonuses: Dict[str, float] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False),
    )
    allergen_rules: List[AllergenRuleMapping] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default=text("'[]'::jsonb")),
    )
    tag_keyword_rules: Dict[str, List[str]] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            onupdate=lambda: datetime.now(timezone.utc),
            nullable=False,
        ),
    )
