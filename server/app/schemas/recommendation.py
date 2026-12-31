"""Pydantic response schemas for contextual recommendations, quick clusters, and random dish picker."""
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from server.app.schemas.restaurant import HHMMTime
from server.app.schemas.service_license import LicenseBadge


class ContextInfo(BaseModel):
    meal_period: str = Field(...)
    meal_time_range: str = Field(...)
    weather_desc: str = Field(...)
    weather_label: Optional[int] = Field(None)
    weather_label_code: Optional[str] = Field(None)
    weather_label_name: Optional[str] = Field(None)
    season_name: Optional[str] = Field(None)
    active_context_tags: List[str] = Field(default_factory=list)
    target_calories_display: str = Field(...)
    unverified_allergies: List[str] = Field(default_factory=list)
    allergy_filtered: bool = Field(False)
    using_default_location: bool = Field(False)
    out_of_service_area: bool = Field(False)
    guest_notice: Optional[str] = Field(None)
    disclaimer: str = Field(...)


class FeaturedDishInfo(BaseModel):
    id: int
    name: str
    price: float
    calories: Optional[int] = None
    image_url: Optional[str] = None
    category_id: Optional[int] = None
    dietary_tags: List[str] = Field(default_factory=list)
    best_seller: bool = Field(False)
    allergen_verified: bool = Field(False)
    allergen_warning: Optional[str] = Field(None)


class RecommendationDetail(BaseModel):
    score: float = Field(...)
    dish_score: Optional[float] = Field(None)
    trust_score: Optional[float] = Field(None)
    featured_dish: FeaturedDishInfo = Field(...)
    badges: List[str] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list)
    explanation: Optional[str] = Field(None)


class RecommendedRestaurant(BaseModel):
    id: int
    name: str
    address: str
    latitude: float
    longitude: float
    phone: Optional[str] = None
    open_time: Optional[HHMMTime] = None
    close_time: Optional[HHMMTime] = None
    open_hours_label: Optional[str] = None
    is_sponsor: bool = False
    rating: Optional[float] = None
    overall_rating: Optional[float] = None
    admin_rating: Optional[float] = None
    service_licenses: List[str] = Field(default_factory=list)
    license_badges: List[LicenseBadge] = Field(default_factory=list)
    distance_km: float = Field(...)
    distance_display: str = Field(...)
    image_url: Optional[str] = Field(None)
    recommendation: RecommendationDetail

    model_config = ConfigDict(from_attributes=True)


class ContextualRecommendationResponse(BaseModel):
    context: ContextInfo
    hero_restaurant: Optional[RecommendedRestaurant] = None
    recommended_restaurants: List[RecommendedRestaurant] = Field(default_factory=list)
    page: int = Field(1)
    page_size: int = Field(10)
    total: int = Field(0)


class LuckyPickResponse(BaseModel):
    context: ContextInfo
    restaurant: Optional[RecommendedRestaurant] = Field(None)
    quote: str = Field("Gợi ý ngẫu nhiên phù hợp với ngữ cảnh hiện tại của bạn!")


class CuratedHubResponse(BaseModel):
    context: ContextInfo
    top3_quick_picks: List[RecommendedRestaurant] = Field(default_factory=list)
    nutrition_picks: List[RecommendedRestaurant] = Field(default_factory=list)
    critic_picks: List[RecommendedRestaurant] = Field(default_factory=list)
    budget_picks: List[RecommendedRestaurant] = Field(default_factory=list)
    nearby_picks: List[RecommendedRestaurant] = Field(default_factory=list)
    weather_picks: List[RecommendedRestaurant] = Field(default_factory=list)
