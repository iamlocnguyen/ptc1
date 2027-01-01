"""Repository for `restaurants` CRUD, PostGIS spatial search, and visible ratings."""
from typing import Any, Dict, List, Optional, Set, Tuple

from geoalchemy2 import Geography
from sqlalchemy import Float, func, literal, or_, select, text
from sqlalchemy.orm import Session, selectinload

from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.models.review import Review
from server.app.repositories.base_repository import BaseRepository


class RestaurantRepository(BaseRepository[Restaurant]):
    """Data-access layer for `restaurants`, PostGIS queries, and batch rating stats."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Restaurant)

    def find_by_id_for_update(self, restaurant_id: int) -> Optional[Restaurant]:
        """Load a restaurant row with a `FOR UPDATE` lock."""
        return self.db.scalars(
            select(Restaurant).where(Restaurant.id == restaurant_id).with_for_update()
        ).first()

    def count_dishes(self, restaurant_id: int) -> int:
        """Count dishes belonging to `restaurant_id`."""
        return int(
            self.db.scalar(select(func.count(Dish.id)).where(Dish.restaurant_id == restaurant_id)) or 0
        )

    def get_visible_rating_stats(self, restaurant_ids: List[int]) -> Dict[int, Tuple[int, Optional[float]]]:
        """Batch-load `(review_count, avg_rating)` for VISIBLE reviews keyed by `restaurant_id`."""
        if not restaurant_ids:
            return {}
        rows = self.db.execute(
            select(Review.restaurant_id, func.count(Review.id), func.avg(Review.rating))
            .where(Review.restaurant_id.in_(restaurant_ids), Review.status == "VISIBLE")
            .group_by(Review.restaurant_id)
        ).all()
        return {
            int(rid): (int(cnt), round(float(avg), 2) if avg is not None else None)
            for rid, cnt, avg in rows
        }

    def list_all_ordered_asc(self) -> List[Restaurant]:
        """Return all restaurants ordered by `id ASC` (used by batch maintenance jobs)."""
        return list(self.db.scalars(select(Restaurant).order_by(Restaurant.id)).all())

    def find_existing_ids(self, restaurant_ids: List[int]) -> Set[int]:
        """Return the subset of IDs that exist in `restaurants`."""
        if not restaurant_ids:
            return set()
        return {
            int(x)
            for x in self.db.scalars(select(Restaurant.id).where(Restaurant.id.in_(restaurant_ids))).all()
        }

    def list_filtered(
        self,
        *,
        skip: int = 0,
        limit: Optional[int] = None,
        active_only: bool = True,
        search: Optional[str] = None,
    ) -> List[Restaurant]:
        """List restaurants with eager-loaded dishes and optional accent-insensitive search."""
        stmt = select(Restaurant).options(selectinload(Restaurant.dishes))
        if active_only:
            stmt = stmt.where(Restaurant.is_active.is_(True))
        if search and search.strip():
            kw_pattern = f"%{search.strip().lower()}%"
            stmt = stmt.where(
                or_(
                    text("f_unaccent(lower(restaurants.name)) LIKE f_unaccent(:kw)"),
                    text("f_unaccent(lower(restaurants.address)) LIKE f_unaccent(:kw)"),
                    text(
                        "EXISTS (SELECT 1 FROM dishes d WHERE d.restaurant_id = restaurants.id "
                        "AND d.is_active = TRUE AND f_unaccent(lower(d.name)) LIKE f_unaccent(:kw))"
                    ),
                )
            ).params(kw=kw_pattern)
        stmt = stmt.order_by(Restaurant.id.desc()).offset(skip)
        if limit is not None and limit > 0:
            stmt = stmt.limit(limit)
        return list(self.db.scalars(stmt).all())

    def list_nearby_postgis(
        self,
        *,
        lat: float,
        lon: float,
        radius_km: float,
        active_only: bool = True,
    ) -> List[Tuple[Restaurant, float]]:
        """Query restaurants within `radius_km` using PostGIS `ST_DWithin` ordered by distance."""
        user_point = func.ST_SetSRID(func.ST_MakePoint(literal(lon, Float), literal(lat, Float)), 4326).cast(Geography)
        distance_expr = func.ST_Distance(Restaurant.location, user_point).label("distance_meters")
        stmt = select(Restaurant, distance_expr).where(
            func.ST_DWithin(Restaurant.location, user_point, radius_km * 1000.0)
        )
        if active_only:
            stmt = stmt.where(Restaurant.is_active.is_(True))
        stmt = stmt.order_by(distance_expr.asc())
        rows: List[Any] = list(self.db.execute(stmt).all())
        return [(rest, float(dist_m)) for rest, dist_m in rows]

    def distance_meters_to(self, restaurant_id: int, lat: float, lon: float) -> float:
        """Compute PostGIS geodesic distance (meters) from `(lat, lon)` to a restaurant."""
        user_point = func.ST_SetSRID(func.ST_MakePoint(literal(lon, Float), literal(lat, Float)), 4326).cast(Geography)
        dist_m = self.db.scalar(
            select(func.ST_Distance(Restaurant.location, user_point)).where(Restaurant.id == restaurant_id)
        )
        return float(dist_m or 0.0)
