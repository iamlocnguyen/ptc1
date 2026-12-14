from datetime import datetime, timezone, time
from typing import Dict, Optional, List, Sequence, TYPE_CHECKING
from sqlalchemy import String, Float, Boolean, DateTime, Index, CheckConstraint, Computed, Time, Text, text, Column, Integer, DDL, event
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from geoalchemy2 import Geography
from sqlmodel import Field, Relationship
from server.app.core.url_validation import image_url_check_sql, restaurant_image_not_dish_check_sql
from server.app.db.base import Base
from server.app.typedefs.recommendation import LicenseBadgeDict

if TYPE_CHECKING:
    from server.app.models.dish import Dish


# Model quán ăn và thông tin địa lý không gian
class Restaurant(Base, table=True):
    """Bảng quán ăn (Restaurant) với cột không gian PostGIS và mảng giấy phép dịch vụ."""
    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint("latitude >= -90.0 AND latitude <= 90.0", name="ck_restaurant_latitude"),
        CheckConstraint("longitude >= -180.0 AND longitude <= 180.0", name="ck_restaurant_longitude"),
        CheckConstraint("rating IS NULL OR (rating >= 0.0 AND rating <= 5.0)", name="ck_restaurant_rating"),
        CheckConstraint("admin_rating IS NULL OR (admin_rating >= 0.0 AND admin_rating <= 5.0)", name="ck_restaurant_admin_rating"),
        CheckConstraint("reviews_count >= 0", name="ck_restaurant_reviews_count"),
        CheckConstraint(restaurant_image_not_dish_check_sql("image_url"), name="ck_restaurants_image_url_not_dish"),
        Index("ix_restaurants_lat_lon", "latitude", "longitude"),
        Index("ix_restaurants_is_sponsor", "is_sponsor"),
        Index("ix_restaurants_service_licenses_gin", "service_licenses", postgresql_using="gin"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(sa_type=String(255), nullable=False)
    address: str = Field(sa_type=String(500), nullable=False)
    latitude: float = Field(sa_type=Float, nullable=False)
    longitude: float = Field(sa_type=Float, nullable=False)
    phone: Optional[str] = Field(default=None, sa_type=String(50), nullable=True)
    description: Optional[str] = Field(default=None, sa_type=String(1000), nullable=True)
    image_url: Optional[str] = Field(default=None, sa_type=String(1000), nullable=True)
    open_time: Optional[time] = Field(default=None, sa_type=Time, nullable=True)
    close_time: Optional[time] = Field(default=None, sa_type=Time, nullable=True)
    service_licenses: List[str] = Field(
        default_factory=list,
        sa_column=Column(ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")),
    )
    service_license_images: Dict[str, str] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    )
    is_sponsor: bool = Field(default=False, sa_column=Column(Boolean, default=False, server_default="false", nullable=False))
    rating: Optional[float] = Field(
        default=None,
        sa_column=Column(Float, nullable=True),
    )
    admin_rating: Optional[float] = Field(
        default=None,
        sa_column=Column(Float, nullable=True),
    )
    maps_url: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    coords_source: Optional[str] = Field(
        default=None,
        sa_column=Column(String(50), nullable=True),
    )
    reviews_count: int = Field(
        default=0,
        sa_column=Column(Integer, nullable=False, server_default="0"),
    )
    seed_rating: Optional[float] = Field(
        default=None,
        sa_column=Column(Float, nullable=True),
    )
    seed_reviews_count: int = Field(
        default=0,
        sa_column=Column(Integer, nullable=False, server_default="0"),
    )
    is_open: Optional[bool] = Field(
        default=None,
        sa_column=Column(Boolean, nullable=True),
    )
    open_status: Optional[str] = Field(
        default=None,
        sa_column=Column(String(100), nullable=True),
    )
    open_status_raw: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    is_active: bool = Field(default=True, sa_column=Column(Boolean, default=True, nullable=False))
    closure_reports_count: int = Field(
        default=0,
        sa_column=Column(Integer, nullable=False, server_default="0"),
    )
    is_closure_highlighted: bool = Field(
        default=False,
        sa_column=Column(Boolean, default=False, server_default="false", nullable=False),
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False),
    )

    # Cột không gian PostGIS (Geography POINT WGS84 - SRID 4326), tự động đồng bộ từ longitude/latitude
    location: Optional[object] = Field(
        default=None,
        sa_column=Column(
            Geography(geometry_type="POINT", srid=4326, spatial_index=True),
            Computed(
                "ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography",
                persisted=True,
            ),
            nullable=True,
        ),
    )

    # --- CÁC QUAN HỆ ORM (RELATIONSHIPS) ---
    # Danh sách các món ăn thuộc sở hữu của quán ăn này (Quan hệ 1-N: 1 Restaurant -> Nhiều Dishes)
    # cascade="all, delete-orphan": Khi xóa quán ăn, toàn bộ món ăn của quán sẽ tự động bị xóa theo
    dishes: List["Dish"] = Relationship(
        back_populates="restaurant",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )

    @property
    def dish_count(self) -> int:
        """Tổng số món ăn của quán."""
        if hasattr(self, "_dish_count_val") and self._dish_count_val is not None:
            return self._dish_count_val
        if "dishes" in self.__dict__ and self.dishes is not None:
            return len(self.dishes)
        return 0

    @dish_count.setter
    def dish_count(self, value: int) -> None:
        self._dish_count_val = value

    @property
    def license_badges(self) -> List[LicenseBadgeDict]:
        """Danh sách nhãn chứng nhận đang kích hoạt đã ánh xạ từ danh mục."""
        return getattr(self, "_license_badges_val", None) or []

    @license_badges.setter
    def license_badges(self, value: Sequence[LicenseBadgeDict]) -> None:
        object.__setattr__(self, "_license_badges_val", list(value))


event.listen(
    Restaurant.__table__,
    "after_create",
    DDL(
        "ALTER TABLE restaurants ADD CONSTRAINT ck_restaurants_image_url_format "
        f"CHECK ({image_url_check_sql('image_url')})"
    ).execute_if(dialect="postgresql"),
)
