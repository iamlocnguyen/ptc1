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
    """Require matching authenticated session whenever user_id is supplied."""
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
    weather_label: Optional[int] = Query(None, ge=0, le=14, description="Mã nhãn thời tiết số (0..14) từ /weather/current"),
    seed: Optional[int] = Query(None, description="Seed ngẫu nhiên phục vụ kiểm thử đơn vị"),
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> ContextualRecommendationResponse:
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
    exclude_restaurant_id: Optional[int] = Query(None, gt=0, description="ID quán vừa bốc để tránh lặp khi lắc lại"),
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> LuckyPickResponse:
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
    budget_meal_max: Optional[int] = Query(
        None,
        ge=10000,
        le=500000,
        description="Trần giá tối đa (VNĐ) riêng cho cụm Bữa ăn tiết kiệm (bỏ trống = dùng budget_range)",
    ),
    db: Session = Depends(get_db),
    principal: Optional[AuthPrincipal] = Depends(get_optional_principal),
) -> CuratedHubResponse:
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
        seed=seed,
        budget_meal_max=budget_meal_max,
    )
