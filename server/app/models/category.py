from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Boolean, DateTime, Integer, Index, Text, text, func, Column
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import Field, Relationship
from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.dish import Dish


# Model danh mục thực đơn món ăn toàn cục
class Category(Base, table=True):
    """Bảng nhóm món / danh mục thực đơn (Category) toàn cục (Master Catalog) dùng chung hệ thống."""
    __tablename__ = "categories"
    __table_args__ = (
        Index("uq_categories_name_lower", text("lower(name)"), unique=True),
        Index("ix_categories_weather_labels_gin", "weather_labels", postgresql_using="gin"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(sa_type=String(100), nullable=False)
    description: Optional[str] = Field(default=None, sa_type=String(500), nullable=True)
    display_order: int = Field(default=0, sa_column=Column(Integer, nullable=False, default=0, server_default="0"))
    weather_labels: List[int] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(Integer), nullable=False, server_default=text("'{}'::integer[]")),
    )
    is_active: bool = Field(default=True, sa_column=Column(Boolean, nullable=False, default=True, server_default="true"))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now(), nullable=False),
    )

    # --- CÁC QUAN HỆ ORM (RELATIONSHIPS) ---
    # Danh sách các món ăn thuộc danh mục này (Quan hệ 1-N: 1 Category -> Nhiều Dishes)
    # passive_deletes=True: khi xóa danh mục, để CSDL PostgreSQL tự SET NULL category_id của món ăn, code Python không can thiệp thừa
    dishes: List["Dish"] = Relationship(
        back_populates="parent_category",
        sa_relationship_kwargs={"passive_deletes": True},
    )
