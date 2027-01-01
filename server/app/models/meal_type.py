"""ORM model for `meal_types` (Table 3.25)."""
from datetime import datetime, time, timezone
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Identity, SmallInteger, String, Time, func, text
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.dish_meal_type import DishMealType


class MealType(Base, table=True):
    """Standard 6 meal periods (BREAKFAST, LUNCH, AFTERNOON, DINNER, LATE_EVENING, NIGHT)."""

    __tablename__ = "meal_types"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    code: str = Field(
        sa_column=Column(String(30), nullable=False, unique=True, index=True),
    )
    name: str = Field(
        sa_column=Column(String(100), nullable=False),
    )
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(String(500), nullable=True),
    )
    start_time: Optional[time] = Field(
        default=None,
        sa_column=Column(Time, nullable=True),
    )
    end_time: Optional[time] = Field(
        default=None,
        sa_column=Column(Time, nullable=True),
    )
    sort_order: int = Field(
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

    dish_links: List["DishMealType"] = Relationship(
        back_populates="meal_type",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
