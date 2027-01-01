"""Precomputed hub walking-distance service backed by `HubRepository`."""
import logging
from typing import List, Optional

from sqlalchemy.orm import Session

from server.app.cores.url_validation import public_restaurant_image
from server.app.repositories.hub_repository import HubRepository

logger = logging.getLogger(__name__)


class HubPrecomputeService:
    """Reads precomputed OSRM walking distances around reference hubs (`hubs` + `hub_restaurants`)."""

    @classmethod
    def get_preset_restaurants(
        cls,
        db: Session,
        hub_code: Optional[str] = None,
        limit: int = 100,
    ) -> List[dict]:
        """Return precomputed walking distances from hubs to active restaurants."""
        rows = HubRepository(db).list_preset_restaurants(hub_code=hub_code, limit=limit)
        results: List[dict] = []
        seen_rest_ids = set()
        for hr, hub, rest in rows:
            if not hub_code and rest.id in seen_rest_ids:
                continue
            seen_rest_ids.add(rest.id)
            walk_m = float(hr.walking_distance_m)
            results.append(
                {
                    "id": rest.id,
                    "name": rest.name,
                    "address": rest.address,
                    "latitude": rest.latitude,
                    "longitude": rest.longitude,
                    "phone": rest.phone,
                    "description": rest.description,
                    "image_url": public_restaurant_image(rest.image_url),
                    "open_time": rest.open_time.strftime("%H:%M") if rest.open_time else None,
                    "close_time": rest.close_time.strftime("%H:%M") if rest.close_time else None,
                    "licenses": rest.licenses or [],
                    "license_badges": rest.license_badges,
                    "is_sponsor": rest.is_sponsor,
                    "rating": rest.rating,
                    "admin_rating": float(rest.admin_rating) if rest.admin_rating is not None else None,
                    "reviews_count": rest.reviews_count,
                    "is_active": rest.is_active,
                    "created_at": rest.created_at,
                    "distance_km": round(walk_m / 1000.0, 2),
                    "distance_meters": round(walk_m, 1),
                    "applied_radius_km": 3.0,
                    "is_fallback": hr.is_fallback,
                    "hub_code": hub.code,
                    "hub_name": hub.name,
                    "walking_duration_s": hr.walking_duration_s,
                }
            )
        return results
