"""Restaurant CRUD, PostGIS spatial search, accent-insensitive search, and JSONB license management."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from server.app.cores.recommendation_config import DEFAULT_RADIUS_KM
from server.app.cores.url_validation import public_restaurant_image, validate_image_url
from server.app.dtos.restaurant import RestaurantCreate, RestaurantLicenseItem, RestaurantUpdate
from server.app.models.restaurant import Restaurant
from server.app.repositories.restaurant_repository import RestaurantRepository
from server.app.services.media.image_upload_service import ImageUploadService

ALLOWED_LICENSE_CODES = ("ATTP", "PCCC", "GPKD")


def _normalize_licenses_payload(items: Optional[List[RestaurantLicenseItem]]) -> List[Dict[str, object]]:
    """Convert validated `RestaurantLicenseItem` entries into deduplicated JSONB list (Table 3.22)."""
    if not items:
        return []
    seen = set()
    result: List[Dict[str, object]] = []
    for item in items:
        code = str(item.type).strip().upper()
        if code in ALLOWED_LICENSE_CODES and code not in seen:
            seen.add(code)
            result.append(
                {
                    "type": code,
                    "image_url": item.image_url,
                    "expires_at": item.expires_at,
                }
            )
    return result


class RestaurantService:
    """Manages restaurant records, PostGIS spatial queries, and JSONB license proofs."""

    @staticmethod
    def _populate_dish_count(repo: RestaurantRepository, restaurant: Restaurant) -> None:
        restaurant.dish_count = repo.count_dishes(int(restaurant.id))

    @staticmethod
    def _attach_visible_ratings(repo: RestaurantRepository, restaurants: List[Restaurant]) -> None:
        """Compute visible review averages & counts in one batch query (no N+1)."""
        ids = [int(r.id) for r in restaurants if r.id is not None]
        stats = repo.get_visible_rating_stats(ids)
        for r in restaurants:
            cnt, avg = stats.get(int(r.id or 0), (0, None))
            r.reviews_count = cnt
            r.rating = avg if avg is not None else (float(r.admin_rating) if r.admin_rating is not None else None)

    @staticmethod
    def create_restaurant(db: Session, data: RestaurantCreate) -> Restaurant:
        """Create a new restaurant with WGS84 PostGIS location and JSONB licenses."""
        repo = RestaurantRepository(db)
        licenses_json = _normalize_licenses_payload(data.licenses)
        ar = data.admin_rating if data.admin_rating is not None else data.rating
        now = datetime.now(timezone.utc)
        restaurant = repo.save(
            Restaurant(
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
            ),
            commit=True,
        )
        RestaurantService._attach_visible_ratings(repo, [restaurant])
        return restaurant

    @staticmethod
    def get_restaurant_by_id(db: Session, restaurant_id: int) -> Restaurant:
        """Return one restaurant with dish count and visible review stats."""
        repo = RestaurantRepository(db)
        restaurant = repo.find_by_id(restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )
        RestaurantService._populate_dish_count(repo, restaurant)
        RestaurantService._attach_visible_ratings(repo, [restaurant])
        return restaurant

    @staticmethod
    def update_restaurant(db: Session, restaurant_id: int, data: RestaurantUpdate) -> Restaurant:
        """Update restaurant metadata, coordinates, and JSONB licenses."""
        repo = RestaurantRepository(db)
        restaurant = repo.find_by_id_for_update(restaurant_id)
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

        raw_licenses = update_data.pop("licenses", None)
        if raw_licenses is not None:
            parsed_items = [RestaurantLicenseItem.model_validate(it) for it in raw_licenses]
            restaurant.licenses = _normalize_licenses_payload(parsed_items)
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
        repo.commit()
        repo.refresh(restaurant)

        if old_image_url and old_image_url != restaurant.image_url:
            ImageUploadService.delete_local_file_by_url(old_image_url)
        RestaurantService._populate_dish_count(repo, restaurant)
        RestaurantService._attach_visible_ratings(repo, [restaurant])
        return restaurant

    @staticmethod
    def set_restaurant_image(db: Session, restaurant_id: int, image_url: Optional[str]) -> Restaurant:
        """Replace or clear a restaurant's main image URL."""
        repo = RestaurantRepository(db)
        restaurant = repo.find_by_id_for_update(restaurant_id)
        if not restaurant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")
        old_image_url = restaurant.image_url
        restaurant.image_url = image_url
        restaurant.updated_at = datetime.now(timezone.utc)
        repo.commit()
        repo.refresh(restaurant)
        if old_image_url and old_image_url != image_url:
            ImageUploadService.delete_local_file_by_url(old_image_url)
        RestaurantService._populate_dish_count(repo, restaurant)
        RestaurantService._attach_visible_ratings(repo, [restaurant])
        return restaurant

    @staticmethod
    def assert_restaurant_has_active_license(db: Session, restaurant_id: int, license_code: str) -> str:
        """Verify that a restaurant already holds `license_code` in `restaurants.licenses` JSONB."""
        restaurant = RestaurantRepository(db).find_by_id(restaurant_id)
        if not restaurant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")
        canonical = license_code.strip().upper()
        active_codes = {
            str(item.get("type") or "").upper()
            for item in (restaurant.licenses or [])
            if isinstance(item, dict)
        }
        if canonical not in active_codes:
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
        repo = RestaurantRepository(db)
        restaurant = repo.find_by_id_for_update(restaurant_id)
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
        repo.commit()
        repo.refresh(restaurant)

        if old_proof_url and old_proof_url != image_url:
            ImageUploadService.delete_local_file_by_url(old_proof_url)
        RestaurantService._populate_dish_count(repo, restaurant)
        RestaurantService._attach_visible_ratings(repo, [restaurant])
        return restaurant

    @staticmethod
    def delete_restaurant(db: Session, restaurant_id: int) -> bool:
        """Delete a restaurant and clean up associated local images."""
        repo = RestaurantRepository(db)
        restaurant = repo.find_by_id(restaurant_id)
        if not restaurant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy quán ăn.")
        proof_urls = [
            str(it["image_url"])
            for it in (restaurant.licenses or [])
            if isinstance(it, dict) and it.get("image_url")
        ]
        urls_to_clean = [restaurant.image_url, *proof_urls]
        repo.delete(restaurant)
        repo.commit()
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
        repo = RestaurantRepository(db)
        restaurants = repo.list_filtered(skip=skip, limit=limit, active_only=active_only, search=search)
        RestaurantService._attach_visible_ratings(repo, restaurants)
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
        _ = (min_results, max_fallback_km, auto_expand)
        repo = RestaurantRepository(db)
        clamped_r = max(1.0, min(5.0, float(radius_km)))
        records = repo.list_nearby_postgis(lat=lat, lon=lon, radius_km=clamped_r, active_only=active_only)
        RestaurantService._attach_visible_ratings(repo, [r for r, _ in records])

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
                    "licenses": restaurant.licenses or [],
                    "license_badges": restaurant.license_badges,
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
        """Compute PostGIS geodesic distance between `(lat, lon)` and a restaurant."""
        restaurant = RestaurantService.get_restaurant_by_id(db=db, restaurant_id=restaurant_id)
        dist_m = RestaurantRepository(db).distance_meters_to(restaurant_id, lat, lon)
        return {
            "restaurant_id": restaurant_id,
            "restaurant_name": restaurant.name,
            "distance_meters": round(dist_m, 1),
            "distance_km": round(dist_m / 1000.0, 2),
        }
