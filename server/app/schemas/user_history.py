"""Pydantic schemas for `user_history` supporting all 5 Word action types plus legacy aliases."""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class UserHistoryCreate(BaseModel):
    user_id: int = Field(..., ge=1)
    restaurant_id: Optional[int] = Field(default=None, ge=1)
    dish_id: Optional[int] = Field(default=None, ge=1)
    action_type: str = Field(...)
    search_query: Optional[str] = Field(default=None, max_length=255)
    weather_label: Optional[str] = Field(default=None, max_length=100)


class UserHistoryItem(BaseModel):
    id: int
    user_id: int
    restaurant_id: int
    action_type: str
    weather_label: Optional[str] = None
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
