"""Pydantic DTOs for `user_history` matching Table 3.51 action types."""
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

UserHistoryActionType = Literal["VIEW_RESTAURANT", "VIEW_DISH", "CLICK", "FAVORITE", "SEARCH"]


class UserHistoryCreate(BaseModel):
    user_id: int = Field(..., ge=1)
    restaurant_id: Optional[int] = Field(default=None, ge=1)
    dish_id: Optional[int] = Field(default=None, ge=1)
    action_type: UserHistoryActionType
    search_query: Optional[str] = Field(default=None, max_length=255)
    weather_condition: Optional[str] = Field(default=None, max_length=100)


class UserHistoryItem(BaseModel):
    id: int
    user_id: int
    restaurant_id: int
    action_type: UserHistoryActionType
    weather_condition: Optional[str] = None
    created_at: datetime
    restaurant_name: str
    restaurant_address: str
    restaurant_image_url: Optional[str] = None
    restaurant_rating: Optional[float] = None
    restaurant_reviews_count: int = 0
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)


class UserHistoryListResponse(BaseModel):
    total: int = 0
    items: List[UserHistoryItem] = Field(default_factory=list)
