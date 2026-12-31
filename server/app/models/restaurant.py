"""ORM model for restaurants (`restaurants`) with PostGIS GEOGRAPHY(POINT,4326) and JSONB licenses."""
from datetime import date, datetime, time, timezone
from decimal import Decimal
import struct
from typing import Dict, List, Optional, Sequence, Tuple, TYPE_CHECKING

from geoalchemy2 import Geography
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Identity,
    Index,
    Numeric,
    String,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, Relationship

from server.app.db.base import Base
from server.app.typedefs.recommendation import LicenseBadgeDict

if TYPE_CHECKING:
    from server.app.models.dish import Dish

LICENSE_LABEL_MAP: Dict[str, str] = {
    "ATTP": "An toàn thực phẩm",
    "PCCC": "Phòng cháy chữa cháy",
    "GPKD": "Giấy phép kinh doanh",
}


def parse_location_lat_lon(location: object) -> Tuple[Optional[float], Optional[float]]:
    """Extract `(latitude, longitude)` from a PostGIS Geography WKB/EWKB/WKT element without shapely."""
    if location is None:
        return None, None
    if isinstance(location, str):
        cleaned = location.strip()
        if cleaned.upper().startswith("SRID="):
            cleaned = cleaned.split(";", 1)[-1].strip()
        if cleaned.upper().startswith("POINT(") and cleaned.endswith(")"):
            parts = cleaned[6:-1].strip().split()
            if len(parts) == 2:
                return float(parts[1]), float(parts[0])
        try:
            raw_bytes = bytes.fromhex(cleaned)
            return _decode_ewkb_point(raw_bytes)
        except Exception:
            return None, None
    data = getattr(location, "data", None)
    if isinstance(data, (bytes, bytearray, memoryview)):
        return _decode_ewkb_point(bytes(data))
    if isinstance(data, str):
        return parse_location_lat_lon(data)
    return None, None


def _decode_ewkb_point(raw: bytes) -> Tuple[Optional[float], Optional[float]]:
    """Decode a PostGIS WKB or EWKB 2D Point into `(latitude, longitude)`."""
    if len(raw) < 21:
        return None, None
    byte_order = "<" if raw[0] == 1 else ">"
    geom_type = struct.unpack(f"{byte_order}I", raw[1:5])[0]
    has_srid = bool(geom_type & 0x20000000)
    offset = 9 if has_srid else 5
    if len(raw) < offset + 16:
        return None, None
    lon, lat = struct.unpack(f"{byte_order}dd", raw[offset : offset + 16])
    return float(lat), float(lon)


def is_license_valid(entry: Dict[str, object], today: Optional[date] = None) -> bool:
    """Return True if a license JSON object has no expiry or has not expired yet."""
    raw_exp = entry.get("expires_at")
    if not raw_exp:
        return True
    ref_day = today or date.today()
    if isinstance(raw_exp, date):
        return raw_exp >= ref_day
    if isinstance(raw_exp, str):
        try:
            exp_date = date.fromisoformat(raw_exp[:10])
            return exp_date >= ref_day
        except ValueError:
            return True
    return True


def has_valid_attp_license(licenses: Optional[Sequence[Dict[str, object]]], today: Optional[date] = None) -> bool:
    """Return True when the restaurant holds a non-expired ATTP license."""
    for item in (licenses or []):
        if isinstance(item, dict) and str(item.get("type") or "").upper() == "ATTP":
            if is_license_valid(item, today=today):
                return True
    return False


class Restaurant(Base, table=True):
    """Restaurant table with PostGIS WGS84 point location and JSONB service licenses."""

    __tablename__ = "restaurants"
    __table_args__ = (
        CheckConstraint(
            "admin_rating IS NULL OR (admin_rating >= 0 AND admin_rating <= 5)",
            name="ck_restaurant_admin_rating",
        ),
        Index("ix_restaurants_is_active", "is_active"),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    name: str = Field(sa_column=Column(String(255), nullable=False))
    address: str = Field(sa_column=Column(String(500), nullable=False))
    location: object = Field(
        sa_column=Column(
            Geography(geometry_type="POINT", srid=4326, spatial_index=True),
            nullable=False,
        ),
    )
    phone: Optional[str] = Field(default=None, sa_column=Column(String(20), nullable=True))
    description: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    image_url: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    open_time: Optional[time] = Field(default=None, sa_column=Column(Time, nullable=True))
    close_time: Optional[time] = Field(default=None, sa_column=Column(Time, nullable=True))
    admin_rating: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(2, 1), nullable=True),
    )
    licenses: List[Dict[str, object]] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")),
    )
    is_sponsor: bool = Field(
        default=False,
        sa_column=Column(Boolean, nullable=False, default=False, server_default=text("false")),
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
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            onupdate=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )

    dishes: List["Dish"] = Relationship(
        back_populates="restaurant",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )

    @property
    def latitude(self) -> float:
        """Return WGS84 latitude derived from PostGIS location."""
        cached = getattr(self, "_cached_lat", None)
        if cached is not None:
            return float(cached)
        lat, _ = parse_location_lat_lon(self.location)
        return float(lat) if lat is not None else 0.0

    @latitude.setter
    def latitude(self, value: float) -> None:
        object.__setattr__(self, "_cached_lat", float(value))

    @property
    def longitude(self) -> float:
        """Return WGS84 longitude derived from PostGIS location."""
        cached = getattr(self, "_cached_lon", None)
        if cached is not None:
            return float(cached)
        _, lon = parse_location_lat_lon(self.location)
        return float(lon) if lon is not None else 0.0

    @longitude.setter
    def longitude(self, value: float) -> None:
        object.__setattr__(self, "_cached_lon", float(value))

    @property
    def service_licenses(self) -> List[str]:
        """Backward-compatible list of active license codes extracted from `licenses` JSONB."""
        codes: List[str] = []
        for item in (self.licenses or []):
            if isinstance(item, dict) and item.get("type"):
                code = str(item["type"]).upper()
                if code not in codes:
                    codes.append(code)
        return codes

    @property
    def service_license_images(self) -> Dict[str, str]:
        """Backward-compatible map of `{code: image_url}` extracted from `licenses` JSONB."""
        images: Dict[str, str] = {}
        for item in (self.licenses or []):
            if isinstance(item, dict) and item.get("type") and item.get("image_url"):
                images[str(item["type"]).upper()] = str(item["image_url"])
        return images

    @property
    def license_badges(self) -> List[LicenseBadgeDict]:
        """Backward-compatible badge objects derived from `licenses` JSONB."""
        override = getattr(self, "_license_badges_val", None)
        if override is not None:
            return override
        badges: List[LicenseBadgeDict] = []
        for item in (self.licenses or []):
            if not isinstance(item, dict) or not item.get("type"):
                continue
            code = str(item["type"]).upper()
            badges.append(
                {
                    "code": code,
                    "label": LICENSE_LABEL_MAP.get(code, code),
                    "image_url": None,
                    "proof_image_url": str(item["image_url"]) if item.get("image_url") else None,
                }
            )
        return badges

    @license_badges.setter
    def license_badges(self, value: Sequence[LicenseBadgeDict]) -> None:
        object.__setattr__(self, "_license_badges_val", list(value))

    @property
    def dish_count(self) -> int:
        """Return total dishes belonging to this restaurant."""
        if hasattr(self, "_dish_count_val") and self._dish_count_val is not None:
            return int(self._dish_count_val)
        if "dishes" in self.__dict__ and self.dishes is not None:
            return len(self.dishes)
        return 0

    @dish_count.setter
    def dish_count(self, value: int) -> None:
        object.__setattr__(self, "_dish_count_val", int(value))

    @property
    def rating(self) -> Optional[float]:
        """Derived visible review average rating (set dynamically by service layer)."""
        val = getattr(self, "_rating_val", None)
        if val is not None:
            return float(val)
        return float(self.admin_rating) if self.admin_rating is not None else None

    @rating.setter
    def rating(self, value: Optional[float]) -> None:
        object.__setattr__(self, "_rating_val", float(value) if value is not None else None)

    @property
    def reviews_count(self) -> int:
        """Derived visible review count (set dynamically by service layer)."""
        return int(getattr(self, "_reviews_count_val", 0) or 0)

    @reviews_count.setter
    def reviews_count(self, value: int) -> None:
        object.__setattr__(self, "_reviews_count_val", int(value or 0))
