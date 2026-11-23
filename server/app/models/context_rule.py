from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy import Column, String, Float, Boolean, DateTime, Text, text, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import Field
from server.app.db.base import Base


class ContextRule(Base, table=True):
    """Bảng thiết kế Ma trận Luật Ngữ cảnh (Context Rules Matrix) cho hệ thống gợi ý CARS."""
    __tablename__ = "context_rules"

    id: Optional[int] = Field(default=None, primary_key=True)
    rule_code: str = Field(sa_column=Column(String(100), unique=True, index=True, nullable=False))
    rule_name: str = Field(sa_column=Column(String(255), nullable=False))
    weather_condition: str = Field(sa_column=Column(String(100), nullable=False))
    min_temp: float = Field(sa_column=Column(Float, nullable=False))
    max_temp: float = Field(sa_column=Column(Float, nullable=False))
    meal_period: str = Field(sa_column=Column(String(100), nullable=False))
    suggested_tags: List[str] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")),
    )
    suggested_categories: Optional[str] = Field(default=None, sa_column=Column(String(255), nullable=True))
    user_intent: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    is_active: bool = Field(default=True, sa_column=Column(Boolean, default=True, server_default=text("true"), nullable=False))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now(), nullable=False),
    )
