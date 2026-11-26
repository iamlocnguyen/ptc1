from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Boolean, DateTime, Integer, Index, text, func, Column
from sqlmodel import Field, Relationship
from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.dish import Dish
    from server.app.models.weather_label import CategoryWeatherLabel


# Model danh mục thực đơn món ăn toàn cục
class Category(Base, table=True):
    """Bảng nhóm món / danh mục thực đơn (Category) toàn cục (Master Catalog) dùng chung hệ thống."""
    __tablename__ = "categories"
    __table_args__ = (
        Index("uq_categories_name_lower", text("lower(name)"), unique=True),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(sa_type=String(100), nullable=False)
    description: Optional[str] = Field(default=None, sa_type=String(500), nullable=True)
    display_order: int = Field(default=0, sa_column=Column(Integer, nullable=False, default=0, server_default="0"))
    is_active: bool = Field(default=True, sa_column=Column(Boolean, nullable=False, default=True, server_default="true"))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now(), nullable=False),
    )

    # --- CÁC QUAN HỆ ORM (RELATIONSHIPS) ---
    dishes: List["Dish"] = Relationship(
        back_populates="parent_category",
        sa_relationship_kwargs={"passive_deletes": True},
    )
    weather_label_links: List["CategoryWeatherLabel"] = Relationship(
        back_populates="category",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )

    @property
    def weather_labels(self) -> List[int]:
        """Danh sách mã nhãn thời tiết (0..14) đọc từ bảng trung gian category_weather_labels."""
        return sorted(link.weather_label_id for link in (self.weather_label_links or []))
