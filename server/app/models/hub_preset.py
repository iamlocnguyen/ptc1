from datetime import datetime
from typing import Optional
from sqlalchemy import String, Float, Boolean, DateTime, Index, text, Column, Integer, ForeignKeyConstraint, UniqueConstraint
from sqlmodel import Field
from server.app.db.base import Base


class PrecomputedHubRestaurant(Base, table=True):
    """Bảng lưu trữ danh sách quán ăn đã tính sẵn cự ly đi bộ <= 2km quanh các trung tâm (HVNN, Ocean Park)."""
    __tablename__ = "precomputed_hub_restaurants"
    __table_args__ = (
        UniqueConstraint("hub_code", "restaurant_id", name="uq_precomputed_hub_restaurant"),
        Index("ix_precomputed_hub_code_rank", "hub_code", "rank_order"),
        Index("ix_precomputed_hub_restaurant_id", "restaurant_id"),
        ForeignKeyConstraint(
            ["restaurant_id"],
            ["restaurants.id"],
            ondelete="CASCADE",
            name="fk_precomputed_hub_restaurant_id",
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    hub_code: str = Field(sa_type=String(32), nullable=False)   # 'HVNN' | 'OCEAN_PARK_1'
    hub_name: str = Field(sa_type=String(100), nullable=False)  # 'Học viện Nông nghiệp Việt Nam' | 'Vinhomes Ocean Park 1'
    hub_lat: float = Field(sa_type=Float, nullable=False)
    hub_lon: float = Field(sa_type=Float, nullable=False)
    restaurant_id: int = Field(sa_type=Integer, nullable=False)
    walking_distance_m: float = Field(sa_type=Float, nullable=False)  # Quãng đường đi bộ (mét)
    walking_duration_s: float = Field(sa_type=Float, nullable=False)  # Thời gian đi bộ (giây)
    straight_distance_m: float = Field(sa_type=Float, nullable=False) # Đường chim bay Haversine (mét)
    rank_order: int = Field(sa_type=Integer, default=1, nullable=False)
    is_fallback: bool = Field(default=False, sa_column=Column(Boolean, default=False, nullable=False))
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=True), server_default=text("NOW()"), nullable=False),
    )
