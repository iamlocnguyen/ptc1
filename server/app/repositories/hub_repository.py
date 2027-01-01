"""Repository for precomputed walking distances in `hubs` and `hub_restaurants`."""
from typing import Any, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.app.models.hub import Hub
from server.app.models.hub_restaurant import HubRestaurant
from server.app.models.restaurant import Restaurant
from server.app.repositories.base_repository import BaseRepository


class HubRepository(BaseRepository[Hub]):
    """Data-access layer for landmark `hubs` and `hub_restaurants` precomputed links."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Hub)

    def list_preset_restaurants(
        self,
        *,
        hub_code: Optional[str] = None,
        limit: int = 100,
    ) -> List[Any]:
        """Return `(HubRestaurant, Hub, Restaurant)` rows for active restaurants."""
        stmt = (
            select(HubRestaurant, Hub, Restaurant)
            .join(Hub, HubRestaurant.hub_id == Hub.id)
            .join(Restaurant, HubRestaurant.restaurant_id == Restaurant.id)
            .where(Restaurant.is_active.is_(True))
        )
        if hub_code:
            stmt = stmt.where(Hub.code == hub_code.strip().upper())
        stmt = stmt.order_by(Hub.code.asc(), HubRestaurant.walking_distance_m.asc()).limit(limit)
        return list(self.db.execute(stmt).all())
