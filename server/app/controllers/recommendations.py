from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from server.app.core.auth import (
    AuthPrincipal,
    ensure_owner_or_admin,
    get_optional_principal,
)
from server.app.db.session import get_db
from server.app.schemas.recommendation import (
    ContextualRecommendationResponse,
    LuckyPickResponse,
    CuratedHubResponse,
)
from server.app.services.recommendation_service import RecommendationService

router = APIRouter()


def _authorize_personalized_user_id(
    user_id: Optional[int],
    principal: Optional[AuthPrincipal],
) -> None:
    """Kiểm tra quyền: nếu truyền `user_id` thì phải đăng nhập đúng chủ tài khoản hoặc Admin."""
    if user_id is None:
        return
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để sử dụng gợi ý cá nhân hoá theo tài khoản.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    ensure_owner_or_admin(principal, user_id)


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/recommendations/contextual?lat=21.0062&lon=105.9341&temp=28.5&weather_code=hot&humidity=65.0
# Headers: (Không bắt buộc)
#   - Authorization: Bearer <token> (tuỳ chọn, bỏ qua để test chế độ Khách Guest)
# Đầu vào (Query Params):
#   - lat          : 21.0062 (float -90..90, bắt buộc - Toạ độ GPS người dùng)
#   - lon          : 105.9341 (float -180..180, bắt buộc - Kinh độ GPS)
#   - user_id      : 1 (int, tuỳ chọn - Bỏ trống để test chế độ Khách chỉ hiển thị quán tài trợ)
#   - temp         : 28.5 (float -10..50, tuỳ chọn - Nhiệt độ °C)
#   - weather_code : "hot" (string, tuỳ chọn: hot, cold, rainy, mild)
#   - humidity     : 65.0 (float 0..100, tuỳ chọn - Độ ẩm %)
#   - precipitation: 0.0 (float 0..500, tuỳ chọn - Lượng mưa mm)
#   - condition    : "Sunny" (string, tuỳ chọn - Trạng thái thời tiết)
#   - seed         : 42 (int, tuỳ chọn - Seed ngẫu nhiên kiểm thử)
# Status Code gợi ý:
#   - 200 OK                   : Lấy danh sách gợi ý quán ăn CARS thành công
#   - 422 Unprocessable Content: Thiếu lat/lon hoặc toạ độ nằm ngoài phạm vi
@router.get(
    "/contextual",
    response_model=ContextualRecommendationResponse,
    status_code=status.HTTP_200_OK,
)
def get_contextual_recommendations(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    user_id: Optional[int] = Query(None),
    temp: Optional[float] = Query(None, ge=-10.0, le=50.0),
    weather_code: Optional[str] = Query(None),
    humidity: Optional[float] = Query(None, ge=0.0, le=100.0),
    precipitation: Optional[float] = Query(None, ge=0.0, le=500.0),
    condition: Optional[str] = Query(None, max_length=100),
    weather_label: Optional[int] = Query(None, ge=0, le=14),
    seed: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> ContextualRecommendationResponse:
    """Lấy danh sách quán ăn gợi ý theo ngữ cảnh (vị trí, thời tiết, mùa và hồ sơ người dùng)."""
    _authorize_personalized_user_id(user_id, principal)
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
        weather_label=weather_label,
        seed=seed,
    )


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/recommendations/lucky-pick?lat=21.0062&lon=105.9341
# Headers: (Không bắt buộc)
# Đầu vào (Query Params):
#   - lat          : 21.0062 (float -90..90, bắt buộc)
#   - lon          : 105.9341 (float -180..180, bắt buộc)
#   - user_id      : 1 (int, tuỳ chọn)
#   - temp         : 25.0 (float -10..50, tuỳ chọn)
#   - weather_code : "mild" (string, tuỳ chọn)
#   - humidity     : 70.0 (float 0..100, tuỳ chọn)
#   - precipitation: 0.0 (float 0..500, tuỳ chọn)
#   - condition    : "Clear" (string, tuỳ chọn)
#   - seed         : 123 (int, tuỳ chọn)
# Status Code gợi ý:
#   - 200 OK                   : Bốc thăm được 1 quán ăn phù hợp thành công
#   - 404 Not Found            : Không tìm thấy quán ăn nào an toàn trong bán kính
#   - 422 Unprocessable Content: Sai toạ độ hoặc thiếu tham số bắt buộc
@router.get(
    "/lucky-pick",
    response_model=LuckyPickResponse,
    status_code=status.HTTP_200_OK,
)
def get_lucky_pick(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    user_id: Optional[int] = Query(None),
    temp: Optional[float] = Query(None, ge=-10.0, le=50.0),
    weather_code: Optional[str] = Query(None),
    humidity: Optional[float] = Query(None, ge=0.0, le=100.0),
    precipitation: Optional[float] = Query(None, ge=0.0, le=500.0),
    condition: Optional[str] = Query(None, max_length=100),
    weather_label: Optional[int] = Query(None, ge=0, le=14),
    seed: Optional[int] = Query(None),
    exclude_restaurant_id: Optional[int] = Query(None, gt=0),
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> LuckyPickResponse:
    """Bốc thăm ngẫu nhiên 1 quán ăn phù hợp và an toàn trong bán kính gần người dùng."""
    _authorize_personalized_user_id(user_id, principal)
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
        weather_label=weather_label,
        seed=seed,
        exclude_restaurant_id=exclude_restaurant_id,
    )


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/recommendations/curated-hub?lat=21.0062&lon=105.9341
# Headers: (Không bắt buộc)
# Đầu vào (Query Params):
#   - lat          : 21.0062 (float -90..90, bắt buộc)
#   - lon          : 105.9341 (float -180..180, bắt buộc)
#   - user_id      : 1 (int, tuỳ chọn)
#   - temp         : 30.0 (float -10..50, tuỳ chọn)
#   - weather_code : "hot" (string, tuỳ chọn)
#   - humidity     : 60.0 (float 0..100, tuỳ chọn)
#   - precipitation: 0.0 (float 0..500, tuỳ chọn)
#   - condition    : "Sunny" (string, tuỳ chọn)
#   - seed         : 99 (int, tuỳ chọn)
# Status Code gợi ý:
#   - 200 OK                   : Lấy danh sách 4 cụm đề xuất Smart Decision Hub thành công
#   - 422 Unprocessable Content: Sai toạ độ hoặc thiếu tham số bắt buộc
@router.get(
    "/curated-hub",
    response_model=CuratedHubResponse,
    status_code=status.HTTP_200_OK,
)
def get_curated_hub(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    user_id: Optional[int] = Query(None),
    temp: Optional[float] = Query(None, ge=-10.0, le=50.0),
    weather_code: Optional[str] = Query(None),
    humidity: Optional[float] = Query(None, ge=0.0, le=100.0),
    precipitation: Optional[float] = Query(None, ge=0.0, le=500.0),
    condition: Optional[str] = Query(None, max_length=100),
    weather_label: Optional[int] = Query(None, ge=0, le=14),
    seed: Optional[int] = Query(None),
    budget_meal_max: Optional[int] = Query(
        None,
        ge=10000,
        le=500000,
    ),
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> CuratedHubResponse:
    """Lấy 4 cụm đề xuất ẩm thực cá nhân hóa hiển thị trên Trang chủ (Smart Decision Hub)."""
    _authorize_personalized_user_id(user_id, principal)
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
        weather_label=weather_label,
        seed=seed,
        budget_meal_max=budget_meal_max,
    )
