"""Contextual recommendation, quick cluster, and random dish picker endpoints."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from server.app.cores.auth import AuthPrincipal, ensure_owner_or_admin, get_optional_principal
from server.app.cores.recommendation_config import (
    DEFAULT_RADIUS_KM,
    DEFAULT_RECOMMENDATION_PAGE_SIZE,
    MAX_RADIUS_KM,
    MIN_RADIUS_KM,
)
from server.app.dbs.session import get_db
from server.app.dtos.recommendation import (
    ContextualRecommendationResponse,
    CuratedHubResponse,
    LuckyPickResponse,
)
from server.app.services.recommendation.service import RecommendationService

router = APIRouter()


def _resolve_authorized_user_id(
    user_id: Optional[int],
    principal: Optional[AuthPrincipal],
) -> Optional[int]:
    """Validate ownership if `user_id` is passed, or infer from authenticated User principal."""
    if user_id is not None:
        if principal is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Vui lòng đăng nhập để sử dụng gợi ý cá nhân hóa theo tài khoản.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        ensure_owner_or_admin(principal, user_id)
        return user_id
    if principal is not None and principal.actor_type == "user":
        return principal.actor_id
    return None


@router.get(
    "/contextual",
    response_model=ContextualRecommendationResponse,
    status_code=status.HTTP_200_OK,
)
def get_contextual_recommendations(
    lat: Optional[float] = Query(None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(None, ge=-180.0, le=180.0),
    radius_km: float = Query(DEFAULT_RADIUS_KM, ge=MIN_RADIUS_KM, le=MAX_RADIUS_KM),
    user_id: Optional[int] = Query(None),
    temp: Optional[float] = Query(None, ge=-10.0, le=50.0),
    weather_code: Optional[str] = Query(None),
    humidity: Optional[float] = Query(None, ge=0.0, le=100.0),
    precipitation: Optional[float] = Query(None, ge=0.0, le=500.0),
    condition: Optional[str] = Query(None, max_length=100),
    weather_label: Optional[int] = Query(None, ge=0, le=100),
    seed: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_RECOMMENDATION_PAGE_SIZE, ge=1, le=50),
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> ContextualRecommendationResponse:
    """Return contextual ranked restaurants per Chapter 3.5 (defaults to Giảng đường Nguyễn Đăng when GPS omitted)."""
    eff_user_id = _resolve_authorized_user_id(user_id, principal)
    return RecommendationService.get_contextual_recommendations(
        db=db,
        lat=lat,
        lon=lon,
        radius_km=radius_km,
        user_id=eff_user_id,
        temp=temp,
        weather_code=weather_code,
        humidity=humidity,
        precipitation=precipitation,
        condition=condition,
        weather_label=weather_label,
        seed=seed,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/lucky-pick",
    response_model=LuckyPickResponse,
    status_code=status.HTTP_200_OK,
)
def get_lucky_pick(
    lat: Optional[float] = Query(None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(None, ge=-180.0, le=180.0),
    radius_km: float = Query(DEFAULT_RADIUS_KM, ge=MIN_RADIUS_KM, le=MAX_RADIUS_KM),
    user_id: Optional[int] = Query(None),
    temp: Optional[float] = Query(None, ge=-10.0, le=50.0),
    weather_code: Optional[str] = Query(None),
    humidity: Optional[float] = Query(None, ge=0.0, le=100.0),
    precipitation: Optional[float] = Query(None, ge=0.0, le=500.0),
    condition: Optional[str] = Query(None, max_length=100),
    weather_label: Optional[int] = Query(None, ge=0, le=100),
    seed: Optional[int] = Query(None),
    exclude_restaurant_id: Optional[int] = Query(None, gt=0),
    exclude_dish_ids: Optional[List[int]] = Query(None),
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> LuckyPickResponse:
    """Pick a random dish from top 20 highest-scoring valid dishes without repeating the last 3."""
    eff_user_id = _resolve_authorized_user_id(user_id, principal)
    return RecommendationService.get_lucky_pick(
        db=db,
        lat=lat,
        lon=lon,
        radius_km=radius_km,
        user_id=eff_user_id,
        temp=temp,
        weather_code=weather_code,
        humidity=humidity,
        precipitation=precipitation,
        condition=condition,
        weather_label=weather_label,
        seed=seed,
        exclude_restaurant_id=exclude_restaurant_id,
        exclude_dish_ids=exclude_dish_ids,
    )


@router.get(
    "/curated-hub",
    response_model=CuratedHubResponse,
    status_code=status.HTTP_200_OK,
)
def get_curated_hub(
    lat: Optional[float] = Query(None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(None, ge=-180.0, le=180.0),
    radius_km: float = Query(DEFAULT_RADIUS_KM, ge=MIN_RADIUS_KM, le=MAX_RADIUS_KM),
    user_id: Optional[int] = Query(None),
    temp: Optional[float] = Query(None, ge=-10.0, le=50.0),
    weather_code: Optional[str] = Query(None),
    humidity: Optional[float] = Query(None, ge=0.0, le=100.0),
    precipitation: Optional[float] = Query(None, ge=0.0, le=500.0),
    condition: Optional[str] = Query(None, max_length=100),
    weather_label: Optional[int] = Query(None, ge=0, le=100),
    seed: Optional[int] = Query(None),
    budget_meal_max: Optional[int] = Query(None, ge=10000, le=500000),
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> CuratedHubResponse:
    """Return quick clusters ('Gần bạn', 'Vừa túi tiền', 'Hợp thời tiết') and Explore hub sections."""
    eff_user_id = _resolve_authorized_user_id(user_id, principal)
    return RecommendationService.get_curated_hub(
        db=db,
        lat=lat,
        lon=lon,
        radius_km=radius_km,
        user_id=eff_user_id,
        temp=temp,
        weather_code=weather_code,
        humidity=humidity,
        precipitation=precipitation,
        condition=condition,
        weather_label=weather_label,
        seed=seed,
        budget_meal_max=budget_meal_max,
    )
