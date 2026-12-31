"""ORM models for meal types (`meal_types`, `dish_meal_types`)."""
from datetime import datetime, time, timezone
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Identity, SmallInteger, String, Time, func, text
from sqlmodel import Field, Relationship

from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.dish import Dish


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


class DishMealType(Base, table=True):
    """Many-to-many junction table between dishes and meal types (composite PK)."""

    __tablename__ = "dish_meal_types"

    dish_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("dishes.id", ondelete="CASCADE"), primary_key=True),
    )
    meal_type_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("meal_types.id", ondelete="CASCADE"), primary_key=True),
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

    dish: Optional["Dish"] = Relationship(back_populates="meal_type_links")
    meal_type: Optional["MealType"] = Relationship(back_populates="dish_links")
