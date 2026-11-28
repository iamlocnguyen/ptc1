from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReviewCreate(BaseModel):
    user_id: int = Field(..., ge=1, description="ID người dùng gửi đánh giá")
    rating: int = Field(..., ge=1, le=5, description="Số sao đánh giá (1 đến 5)")
    comment: Optional[str] = Field(
        default=None, max_length=1000, description="Nội dung nhận xét (tối đa 1000 ký tự)"
    )

    @field_validator("comment")
    @classmethod
    def sanitize_comment(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None


class ReviewResponse(BaseModel):
    id: int
    user_id: int
    user_name: str
    restaurant_id: int
    rating: int
    comment: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RestaurantReviewsResponse(BaseModel):
    restaurant_id: int
    average_rating: Optional[float] = None
    reviews_count: int = 0
    user_reviews_count: int = 0
    reviews: List[ReviewResponse] = Field(default_factory=list)


class ReviewMutationResponse(BaseModel):
    review: Optional[ReviewResponse] = None
    restaurant_id: int
    average_rating: Optional[float] = None
    reviews_count: int = 0
    message: str


class AdminReviewItem(ReviewResponse):
    restaurant_name: str = ""
    user_email: Optional[str] = None


class AdminReviewsResponse(BaseModel):
    total: int = 0
    reviews: List[AdminReviewItem] = Field(default_factory=list)
