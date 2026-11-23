from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from server.app.db.session import get_db
from server.app.schemas.recommendation import (
    ContextualRecommendationResponse,
    LuckyPickResponse,
    CuratedHubResponse,
)
from server.app.services.recommendation_service import RecommendationService

router = APIRouter()


@router.get(
    "/contextual",
    response_model=ContextualRecommendationResponse,
    status_code=status.HTTP_200_OK,
    summary="Gợi ý ẩm thực theo ngữ cảnh đa chiều (CARS)",
    description=(
        "Đề xuất danh sách quán ăn theo ngữ cảnh thời gian, thời tiết, khoảng cách địa lý PostGIS 15km, "
        "nhu cầu calo thể trạng (TDEE/BMI), phòng vệ dị ứng 2 lớp, lọc ăn chay và sở thích cá nhân/học ngầm."
    ),
)
def get_contextual_recommendations(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Vĩ độ GPS người dùng"),
    lon: float = Query(..., ge=-180.0, le=180.0, description="Kinh độ GPS người dùng"),
    user_id: Optional[int] = Query(None, description="ID người dùng để cá nhân hóa (Bỏ trống nếu là Guest)"),
    temp: Optional[float] = Query(None, ge=-10.0, le=50.0, description="Nhiệt độ ngoài trời (°C)"),
    weather_code: Optional[str] = Query(None, description="Mã thời tiết: hot, cold, rainy, mild"),
    humidity: Optional[float] = Query(None, ge=0.0, le=100.0, description="Độ ẩm tương đối (%)"),
    precipitation: Optional[float] = Query(None, ge=0.0, le=500.0, description="Lượng mưa (mm)"),
    condition: Optional[str] = Query(None, max_length=100, description="Trạng thái thời tiết (Sunny, Rain, Drizzle...)"),
    seed: Optional[int] = Query(None, description="Seed ngẫu nhiên phục vụ kiểm thử đơn vị"),
    db: Session = Depends(get_db),
) -> ContextualRecommendationResponse:
    return RecommendationService.get_contextual_recommendations(
        db=db,
        lat=lat,
        lon=lon,
        user_id=user_id,
        temp=temp,
        weather_code=weather_code,
        humidity=humidity,
        precipitation=precipitation,
        condition=condition,
        seed=seed,
    )


@router.get(
    "/lucky-pick",
    response_model=LuckyPickResponse,
    status_code=status.HTTP_200_OK,
    summary="Bốc thăm gacha may rủi (Ăn Gì Cũng Được)",
    description="Trả về duy nhất 1 quán ăn ngẫu nhiên trong danh sách quán an toàn và phù hợp nhất gần đây.",
)
def get_lucky_pick(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Vĩ độ GPS người dùng"),
    lon: float = Query(..., ge=-180.0, le=180.0, description="Kinh độ GPS người dùng"),
    user_id: Optional[int] = Query(None, description="ID người dùng"),
    temp: Optional[float] = Query(None, ge=-10.0, le=50.0, description="Nhiệt độ ngoài trời (°C)"),
    weather_code: Optional[str] = Query(None, description="Mã thời tiết"),
    humidity: Optional[float] = Query(None, ge=0.0, le=100.0, description="Độ ẩm tương đối (%)"),
    precipitation: Optional[float] = Query(None, ge=0.0, le=500.0, description="Lượng mưa (mm)"),
    condition: Optional[str] = Query(None, max_length=100, description="Trạng thái thời tiết"),
    seed: Optional[int] = Query(None, description="Seed ngẫu nhiên"),
    db: Session = Depends(get_db),
) -> LuckyPickResponse:
    return RecommendationService.get_lucky_pick(
        db=db,
        lat=lat,
        lon=lon,
        user_id=user_id,
        temp=temp,
        weather_code=weather_code,
        humidity=humidity,
        precipitation=precipitation,
        condition=condition,
        seed=seed,
    )


@router.get(
    "/curated-hub",
    response_model=CuratedHubResponse,
    status_code=status.HTTP_200_OK,
    summary="Trung tâm đề xuất đa phong cách (Smart Decision Hub)",
    description="Trả về các cụm đề xuất cố định theo phiên: Top 3 chốt đơn cấp tốc, Chuẩn thể trạng calo, Thẩm định viên, Bữa ăn tiết kiệm.",
)
def get_curated_hub(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Vĩ độ GPS người dùng"),
    lon: float = Query(..., ge=-180.0, le=180.0, description="Kinh độ GPS người dùng"),
    user_id: Optional[int] = Query(None, description="ID người dùng"),
    temp: Optional[float] = Query(None, ge=-10.0, le=50.0, description="Nhiệt độ ngoài trời (°C)"),
    weather_code: Optional[str] = Query(None, description="Mã thời tiết"),
    humidity: Optional[float] = Query(None, ge=0.0, le=100.0, description="Độ ẩm tương đối (%)"),
    precipitation: Optional[float] = Query(None, ge=0.0, le=500.0, description="Lượng mưa (mm)"),
    condition: Optional[str] = Query(None, max_length=100, description="Trạng thái thời tiết"),
    seed: Optional[int] = Query(None, description="Seed ngẫu nhiên"),
    db: Session = Depends(get_db),
) -> CuratedHubResponse:
    return RecommendationService.get_curated_hub(
        db=db,
        lat=lat,
        lon=lon,
        user_id=user_id,
        temp=temp,
        weather_code=weather_code,
        humidity=humidity,
        precipitation=precipitation,
        condition=condition,
        seed=seed,
    )
