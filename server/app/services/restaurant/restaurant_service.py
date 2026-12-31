"""Restaurant CRUD, PostGIS spatial search, accent-insensitive search, and JSONB license management."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional

from fastapi import HTTPException, status
from geoalchemy2 import Geography
from sqlalchemy import Float, func, literal, or_, select, text
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.attributes import flag_modified

from server.app.core.recommendation_config import DEFAULT_RADIUS_KM
from server.app.core.url_validation import public_restaurant_image, validate_image_url
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.models.review import Review
from server.app.schemas.restaurant import RestaurantCreate, RestaurantUpdate
from server.app.services.media.image_upload_service import ImageUploadService
from server.app.services.restaurant.service_license_service import ServiceLicenseService


def _build_licenses_json(
    codes: List[str],
    existing_licenses: Optional[List[Dict[str, object]]] = None,
) -> List[Dict[str, object]]:
    """Convert canonical license codes into `restaurants.licenses` JSONB preserving existing proof URLs & expiry."""
    existing_by_code: Dict[str, Dict[str, object]] = {}
    for item in (existing_licenses or []):
        if isinstance(item, dict) and item.get("type"):
            existing_by_code[str(item["type"]).upper()] = dict(item)
    result: List[Dict[str, object]] = []
    for code in codes:
        c_up = code.upper()
        prev = existing_by_code.get(c_up, {})
        result.append(
            {
                "type": c_up,
                "image_url": prev.get("image_url"),
                "expires_at": prev.get("expires_at"),
            }
        )
    return result


class RestaurantService:
    """Manages restaurant records, PostGIS spatial queries, and JSONB license proofs."""

    @staticmethod
    def _populate_dish_count(db: Session, restaurant: Restaurant) -> None:
        restaurant.dish_count = int(
            db.scalar(select(func.count(Dish.id)).where(Dish.restaurant_id == restaurant.id)) or 0
        )

    @staticmethod
    def _attach_visible_ratings(db: Session, restaurants: List[Restaurant]) -> None:
        """Compute visible review averages & counts in one batch query (no N+1)."""
        if not restaurants:
            return
        ids = [int(r.id) for r in restaurants if r.id is not None]
        if not ids:
            return
        rows = db.execute(
            select(
                Review.restaurant_id,
                func.count(Review.id),
                func.avg(Review.rating),
            )
            .where(Review.restaurant_id.in_(ids), Review.status == "VISIBLE")
            .group_by(Review.restaurant_id)
        ).all()
        stats = {int(rid): (int(cnt), round(float(avg), 2) if avg is not None else None) for rid, cnt, avg in rows}
        for r in restaurants:
            cnt, avg = stats.get(int(r.id or 0), (0, None))
            r.reviews_count = cnt
            r.rating = avg if avg is not None else (float(r.admin_rating) if r.admin_rating is not None else None)

    @staticmethod
    def create_restaurant(db: Session, data: RestaurantCreate) -> Restaurant:
        """Create a new restaurant with WGS84 PostGIS location and JSONB licenses."""
        canonical_codes = ServiceLicenseService.validate_and_canonicalize_codes(db, data.service_licenses)
        licenses_json = _build_licenses_json(canonical_codes)
        ar = data.admin_rating if data.admin_rating is not None else data.rating
        now = datetime.now(timezone.utc)
        restaurant = Restaurant(
            name=data.name.strip(),
            address=data.address.strip(),
            location=f"SRID=4326;POINT({float(data.longitude)} {float(data.latitude)})",
            phone=data.phone.strip()[:20] if data.phone else None,
            description=data.description.strip() if data.description else None,
            image_url=data.image_url.strip() if data.image_url else None,
            open_time=data.open_time,
            close_time=data.close_time,
            admin_rating=Decimal(str(round(float(ar), 1))) if ar is not None else None,
            licenses=licenses_json,
            is_sponsor=bool(data.is_sponsor),
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        db.add(restaurant)
        db.commit()
        db.refresh(restaurant)
        RestaurantService._attach_visible_ratings(db, [restaurant])
        return restaurant

    @staticmethod
    def get_restaurant_by_id(db: Session, restaurant_id: int) -> Restaurant:
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )
        RestaurantService._populate_dish_count(db, restaurant)
        RestaurantService._attach_visible_ratings(db, [restaurant])
        return restaurant

    @staticmethod
    def update_restaurant(db: Session, restaurant_id: int, data: RestaurantUpdate) -> Restaurant:
        """Update restaurant metadata, coordinates, and JSONB licenses."""
        restaurant = db.scalars(
            select(Restaurant).where(Restaurant.id == restaurant_id).with_for_update()
        ).first()
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        update_data = data.model_dump(exclude_unset=True)
        old_image_url = restaurant.image_url
        new_lat = update_data.pop("latitude", None)
        new_lon = update_data.pop("longitude", None)
        if new_lat is not None or new_lon is not None:
            eff_lat = float(new_lat) if new_lat is not None else restaurant.latitude
            eff_lon = float(new_lon) if new_lon is not None else restaurant.longitude
            restaurant.location = f"SRID=4326;POINT({eff_lon} {eff_lat})"

        raw_licenses = update_data.pop("service_licenses", None)
        if raw_licenses is not None:
            canonical_codes = ServiceLicenseService.validate_and_canonicalize_codes(db, raw_licenses)
            restaurant.licenses = _build_licenses_json(canonical_codes, restaurant.licenses)
            flag_modified(restaurant, "licenses")

        raw_rating = update_data.pop("rating", None)
        if "admin_rating" not in update_data and raw_rating is not None:
            update_data["admin_rating"] = raw_rating

        update_data.pop("maps_url", None)

        for key, value in update_data.items():
            if not hasattr(restaurant, key):
                continue
            if key == "admin_rating" and value is not None:
                value = Decimal(str(round(float(value), 1)))
            elif key == "phone" and isinstance(value, str):
                value = value.strip()[:20] or None
            elif isinstance(value, str):
                value = value.strip()
            setattr(restaurant, key, value)

        restaurant.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(restaurant)

        if old_image_url and old_image_url != restaurant.image_url:
            ImageUploadService.delete_local_file_by_url(old_image_url)
        RestaurantService._populate_dish_count(db, restaurant)
        RestaurantService._attach_visible_ratings(db, [restaurant])
        return restaurant

    @staticmethod
    def set_restaurant_image(db: Session, restaurant_id: int, image_url: Optional[str]) -> Restaurant:
        restaurant = db.scalars(
            select(Restaurant).where(Restaurant.id == restaurant_id).with_for_update()
        ).first()
        if not restaurant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")
        old_image_url = restaurant.image_url
        restaurant.image_url = image_url
        restaurant.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(restaurant)
        if old_image_url and old_image_url != image_url:
            ImageUploadService.delete_local_file_by_url(old_image_url)
        RestaurantService._populate_dish_count(db, restaurant)
        RestaurantService._attach_visible_ratings(db, [restaurant])
        return restaurant

    @staticmethod
    def assert_restaurant_has_active_license(db: Session, restaurant_id: int, license_code: str) -> str:
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")
        canonical = license_code.strip().upper()
        if canonical not in restaurant.service_licenses:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Quán chưa được gắn chứng chỉ '{canonical}'.",
            )
        return canonical

    @staticmethod
    def set_restaurant_license_proof(
        db: Session,
        restaurant_id: int,
        license_code: str,
        image_url: Optional[str],
        expires_at: Optional[str] = None,
    ) -> Restaurant:
        """Attach, update, or remove a proof image (and optional expiry date) inside `restaurants.licenses` JSONB."""
        restaurant = db.scalars(
            select(Restaurant).where(Restaurant.id == restaurant_id).with_for_update()
        ).first()
        if not restaurant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")
        canonical = license_code.strip().upper()
        if image_url is not None:
            validate_image_url(image_url)

        updated_licenses: List[Dict[str, object]] = []
        found = False
        old_proof_url: Optional[str] = None
        for item in (restaurant.licenses or []):
            entry = dict(item) if isinstance(item, dict) else {}
            if str(entry.get("type") or "").upper() == canonical:
                found = True
                old_proof_url = str(entry["image_url"]) if entry.get("image_url") else None
                entry["image_url"] = image_url
                if expires_at is not None:
                    entry["expires_at"] = expires_at
            updated_licenses.append(entry)

        if not found and image_url is not None:
            updated_licenses.append({"type": canonical, "image_url": image_url, "expires_at": expires_at})

        restaurant.licenses = updated_licenses
        flag_modified(restaurant, "licenses")
        restaurant.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(restaurant)

        if old_proof_url and old_proof_url != image_url:
            ImageUploadService.delete_local_file_by_url(old_proof_url)
        RestaurantService._populate_dish_count(db, restaurant)
        RestaurantService._attach_visible_ratings(db, [restaurant])
        return restaurant

    @staticmethod
    def delete_restaurant(db: Session, restaurant_id: int) -> bool:
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")
        urls_to_clean = [restaurant.image_url, *restaurant.service_license_images.values()]
        db.delete(restaurant)
        db.commit()
        for url in urls_to_clean:
            if url:
                ImageUploadService.delete_local_file_by_url(url)
        return True

    @staticmethod
    def get_all_active_restaurants(
        db: Session,
        skip: int = 0,
        limit: Optional[int] = None,
        active_only: bool = True,
        search: Optional[str] = None,
    ) -> List[Restaurant]:
        """List restaurants with optional accent-insensitive search via `f_unaccent` + GIN trigram."""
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
        restaurants = list(db.scalars(stmt).all())
        RestaurantService._attach_visible_ratings(db, restaurants)
        return restaurants

    @staticmethod
    def get_nearby_restaurants(
        db: Session,
        lat: float,
        lon: float,
        radius_km: float = DEFAULT_RADIUS_KM,
        active_only: bool = True,
        min_results: int = 5,
        max_fallback_km: float = 5.0,
        auto_expand: bool = False,
    ) -> List[dict]:
        """Query active restaurants within `radius_km` (1..5 km) using PostGIS `ST_DWithin` and `ST_Distance`."""
        clamped_r = max(1.0, min(5.0, float(radius_km)))
        user_point = func.ST_SetSRID(func.ST_MakePoint(literal(lon, Float), literal(lat, Float)), 4326).cast(Geography)
        distance_meters_expr = func.ST_Distance(Restaurant.location, user_point).label("distance_meters")

        query = select(Restaurant, distance_meters_expr).where(
            func.ST_DWithin(Restaurant.location, user_point, clamped_r * 1000.0)
        )
        if active_only:
            query = query.where(Restaurant.is_active.is_(True))
        query = query.order_by(distance_meters_expr.asc())
        records = db.execute(query).all()

        restaurants_list = [r for r, _ in records]
        RestaurantService._attach_visible_ratings(db, restaurants_list)

        results = []
        for restaurant, dist_m in records:
            results.append(
                {
                    "id": restaurant.id,
                    "name": restaurant.name,
                    "address": restaurant.address,
                    "latitude": restaurant.latitude,
                    "longitude": restaurant.longitude,
                    "phone": restaurant.phone,
                    "description": restaurant.description,
                    "image_url": public_restaurant_image(restaurant.image_url),
                    "open_time": restaurant.open_time,
                    "close_time": restaurant.close_time,
                    "service_licenses": restaurant.service_licenses,
                    "service_license_images": restaurant.service_license_images,
                    "license_badges": restaurant.license_badges,
                    "licenses": restaurant.licenses,
                    "is_sponsor": restaurant.is_sponsor,
                    "rating": restaurant.rating,
                    "admin_rating": float(restaurant.admin_rating) if restaurant.admin_rating is not None else None,
                    "reviews_count": restaurant.reviews_count,
                    "is_active": restaurant.is_active,
                    "created_at": restaurant.created_at,
                    "distance_meters": round(float(dist_m), 1),
                    "distance_km": round(float(dist_m) / 1000.0, 2),
                    "applied_radius_km": clamped_r,
                    "is_fallback": False,
                }
            )
        return results

    @staticmethod
    def calculate_distance_to_restaurant(db: Session, restaurant_id: int, lat: float, lon: float) -> dict:
        restaurant = RestaurantService.get_restaurant_by_id(db=db, restaurant_id=restaurant_id)
        user_point = func.ST_SetSRID(func.ST_MakePoint(literal(lon, Float), literal(lat, Float)), 4326).cast(Geography)
        dist_m = db.scalar(select(func.ST_Distance(Restaurant.location, user_point)).where(Restaurant.id == restaurant_id))
        return {
            "restaurant_id": restaurant_id,
            "restaurant_name": restaurant.name,
            "distance_meters": round(float(dist_m or 0.0), 1),
            "distance_km": round(float(dist_m or 0.0) / 1000.0, 2),
        }
