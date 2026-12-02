from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class UserHistoryCreate(BaseModel):
    user_id: int = Field(..., ge=1, description="ID người dùng")
    restaurant_id: int = Field(..., ge=1, description="ID quán ăn")
    action_type: Literal["view", "click_route", "check_in"] = Field(
        ..., description="Loại tương tác: view, click_route, check_in"
    )
    weather_label: Optional[str] = Field(
        default=None, max_length=100, description="Nhãn thời tiết tại thời điểm tương tác"
    )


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
