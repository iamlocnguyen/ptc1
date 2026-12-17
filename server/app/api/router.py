"""Router tổng hợp cho toàn bộ API v1 của hệ thống PTC1."""
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from server.app.core.auth import (
    AuthPrincipal,
    bearer_scheme,
    require_authenticated,
    revoke_session_by_token,
)

from server.app.controllers import (
    admin,
    auth_admin,
    auth_user,
    categories,
    context_rules,
    dishes,
    favourite_restaurants,
    ingredient_groups,
    ingredients,
    map,
    meal_types,
    notifications,
    opinion,
    recommendations,
    restaurant_reports,
    restaurants,
    reviews,
    seasons,
    user_history,
    user_profiles,
    weather,
)
from server.app.db.session import get_db
from server.app.services.ingredient_service import IngredientService

api_router = APIRouter()

api_router.include_router(
    admin.router,
    prefix="/admin",
    tags=["Admin Operations"],
)

api_router.include_router(
    auth_user.router,
    prefix="/auth/user",
    tags=["User Authentication"],
)

api_router.include_router(
    auth_admin.router,
    prefix="/auth/admin",
    tags=["Admin Authentication"],
)

api_router.include_router(
    map.router,
    prefix="/map",
    tags=["Map (OpenStreetMap)"],
)

api_router.include_router(
    restaurants.router,
)

api_router.include_router(
    categories.router,
    tags=["Categories"],
)

api_router.include_router(
    dishes.router,
    tags=["Dishes & Favourites"],
)

api_router.include_router(
    meal_types.router,
    prefix="/meal-types",
    tags=["Meal Types"],
)

api_router.include_router(
    weather.router,
    prefix="/weather",
    tags=["Weather"],
)

api_router.include_router(
    opinion.router,
    prefix="/users",
    tags=["User Opinions"],
)

api_router.include_router(
    user_profiles.router,
    prefix="/users",
    tags=["User Profiles & Onboarding"],
)

api_router.include_router(
    seasons.router,
    prefix="/seasons",
    tags=["Seasons"],
)

api_router.include_router(
    recommendations.router,
    prefix="/recommendations",
    tags=["Contextual Recommendations (CARS)"],
)

api_router.include_router(
    ingredients.router,
    prefix="/ingredients",
    tags=["Ingredients Management"],
)

api_router.include_router(
    ingredient_groups.router,
    prefix="/ingredient-groups",
    tags=["Ingredient Groups Management"],
)

api_router.include_router(
    notifications.router,
    prefix="/notifications",
    tags=["Notifications"],
)

api_router.include_router(
    restaurant_reports.router,
)

api_router.include_router(
    favourite_restaurants.router,
    tags=["Favourite Restaurants"],
)

api_router.include_router(
    reviews.router,
    tags=["Restaurant Reviews"],
)

api_router.include_router(
    user_history.router,
    tags=["User History"],
)

api_router.include_router(
    context_rules.router,
    prefix="/context-rules",
    tags=["Context Rules"],
)


@api_router.post(
    "/auth/logout",
    status_code=status.HTTP_200_OK,
    tags=["Authentication"],
    summary="Đăng xuất và thu hồi phiên đăng nhập hiện tại",
)
def logout_session(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Dict[str, object]:
    """Revoke the bearer session token if supplied; idempotent."""
    revoked = False
    if creds is not None and creds.scheme.lower() == "bearer" and creds.credentials.strip():
        revoked = revoke_session_by_token(db, creds.credentials.strip())
    return {"message": "Đã đăng xuất phiên làm việc.", "revoked": revoked}


@api_router.get(
    "/auth/me",
    status_code=status.HTTP_200_OK,
    tags=["Authentication"],
    summary="Kiểm tra phiên đăng nhập hiện tại",
)
def get_current_session_info(
    principal: AuthPrincipal = Depends(require_authenticated),
) -> Dict[str, object]:
    """Return metadata of the active authenticated Admin or User session."""
    return {
        "role": principal.actor_type,
        "id": principal.actor_id,
        "email": principal.email,
        "full_name": principal.full_name,
        "expires_at": principal.expires_at.isoformat(),
    }


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/allergens
# Headers: (Không bắt buộc)
# Status Code gợi ý:
#   - 200 OK: Lấy danh sách các dị ứng thực phẩm có trong hệ thống thành công
@api_router.get(
    "/allergens",
    response_model=List[str],
    tags=["Allergens"],
    summary="Alias cũ của /ingredients/allergens",
    deprecated=True,
    include_in_schema=False,
)
def get_allergens(
    canonical_only: bool = Query(False, description="Chỉ lấy tên chuẩn (tránh lặp alias)"),
    db: Session = Depends(get_db),
) -> List[str]:
    """Trả về danh sách tên dị ứng thực phẩm (alias tương thích ngược của `/ingredients/allergens`).

    Args:
        canonical_only: Nếu `True`, chỉ lấy tên dị ứng chuẩn và loại bỏ alias trùng lặp.
        db: Phiên làm việc SQLAlchemy dùng để truy vấn danh mục nguyên liệu gây dị ứng.

    Returns:
        Danh sách chuỗi tên dị ứng đang có trong hệ thống; trả danh sách rỗng nếu chưa có dữ liệu.
    """
    return IngredientService.get_allergen_options(db=db, canonical_only=canonical_only)
