from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field
from server.app.schemas.restaurant import RestaurantResponse


class FavouriteRestaurantResponse(BaseModel):
    id: int
    user_id: int
    restaurant_id: int
    created_at: datetime
    restaurant: Optional[RestaurantResponse] = None

    model_config = ConfigDict(from_attributes=True)


class FavouriteRestaurantSyncRequest(BaseModel):
    restaurant_ids: List[int] = Field(
        default_factory=list,
        max_length=500,
        description="Danh sách restaurant_id cần hợp nhất từ local lên server (tối đa 500)",
    )


class FavouriteRestaurantSyncResponse(BaseModel):
    favourites: List[FavouriteRestaurantResponse]
    skipped_ids: List[int] = Field(default_factory=list)
