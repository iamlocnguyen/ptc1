from datetime import datetime, timezone, time
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Boolean, DateTime, Time, Integer, ForeignKey, UniqueConstraint, func, Column
from sqlmodel import Field, Relationship
from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.dish import Dish


# Model loại bữa ăn trong ngày
class MealType(Base, table=True):
    """Bảng loại bữa ăn (MealType): Sáng, Trưa, Tối, Ăn vặt, Cả ngày..."""
    __tablename__ = "meal_types"

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(sa_type=String(30), unique=True, index=True, nullable=False)
    name: str = Field(sa_type=String(100), nullable=False)
    description: Optional[str] = Field(default=None, sa_type=String(500), nullable=True)
    start_time: Optional[time] = Field(default=None, sa_type=Time, nullable=True)
    end_time: Optional[time] = Field(default=None, sa_type=Time, nullable=True)
    sort_order: int = Field(default=0, sa_column=Column(Integer, nullable=False, default=0, server_default="0"))
    is_active: bool = Field(default=True, sa_column=Column(Boolean, nullable=False, default=True, server_default="true"))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now(), nullable=False),
    )

    dish_links: List["DishMealType"] = Relationship(
        back_populates="meal_type",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )


class DishMealType(Base, table=True):
    """Bảng trung gian N-N giữa Món ăn (dishes) và Loại bữa ăn (meal_types) chuẩn 3NF."""

    __tablename__ = "dish_meal_types"
    __table_args__ = (
        UniqueConstraint("dish_id", "meal_type_id", name="uq_dish_meal_type"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    dish_id: int = Field(
        sa_column=Column(ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    meal_type_id: int = Field(
        sa_column=Column(ForeignKey("meal_types.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now(), nullable=False),
    )

    dish: Optional["Dish"] = Relationship(back_populates="meal_type_links")
    meal_type: Optional["MealType"] = Relationship(back_populates="dish_links")
