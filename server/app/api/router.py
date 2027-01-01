"""Router tổng hợp cho toàn bộ API v1 của hệ thống PTC1."""
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from server.app.cores.auth import (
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
    dishes,
    favourite_restaurants,
    ingredient_groups,
    ingredients,
    map,
    meal_types,
    recommendations,
    restaurant_reports,
    restaurants,
    reviews,
    seasons,
    user_category_preferences,
    user_history,
    user_profiles,
    weather,
)
from server.app.dbs.session import get_db
from server.app.dtos.allergen import AllergenResponse
from server.app.dtos.dietary_type import DietaryTypeResponse
from server.app.repositories.dietary_type_repository import DietaryTypeRepository
from server.app.repositories.ingredient_repository import IngredientRepository
from server.app.services.catalog.ingredient_service import IngredientService

api_router = APIRouter()

api_router.include_router(
    admin.router,
    prefix="/admin",
)

api_router.include_router(
    auth_user.router,
    prefix="/auth/user",
)

api_router.include_router(
    auth_admin.router,
    prefix="/auth/admin",
)

api_router.include_router(
    map.router,
    prefix="/map",
)

api_router.include_router(
    restaurants.router,
)

api_router.include_router(
    categories.router,
)

api_router.include_router(
    dishes.router,
)

api_router.include_router(
    meal_types.router,
    prefix="/meal-types",
)

api_router.include_router(
    weather.router,
    prefix="/weather",
)

api_router.include_router(
    user_category_preferences.router,
    prefix="/users",
)

api_router.include_router(
    user_profiles.router,
    prefix="/users",
)

api_router.include_router(
    seasons.router,
    prefix="/seasons",
)

api_router.include_router(
    recommendations.router,
    prefix="/recommendations",
)

api_router.include_router(
    ingredients.router,
    prefix="/ingredients",
)

api_router.include_router(
    ingredient_groups.router,
    prefix="/ingredient-groups",
)

api_router.include_router(
    restaurant_reports.router,
)

api_router.include_router(
    favourite_restaurants.router,
)

api_router.include_router(
    reviews.router,
)

api_router.include_router(
    user_history.router,
)


@api_router.post(
    "/auth/logout",
    status_code=status.HTTP_200_OK,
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
    deprecated=True,
    include_in_schema=False,
)
def get_allergens(
    canonical_only: bool = Query(False),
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


@api_router.get(
    "/allergens/catalog",
    response_model=List[AllergenResponse],
    status_code=status.HTTP_200_OK,
)
def list_allergen_catalog(db: Session = Depends(get_db)) -> List[AllergenResponse]:
    """Return structured allergen catalog rows from `allergens` (Table 3.34)."""
    return IngredientRepository(db).list_allergens()  # type: ignore[return-value]


@api_router.get(
    "/dietary-types",
    response_model=List[DietaryTypeResponse],
    status_code=status.HTTP_200_OK,
)
def list_dietary_types(
    active_only: bool = Query(True),
    db: Session = Depends(get_db),
) -> List[DietaryTypeResponse]:
    """Return dietary types from `dietary_types` (Table 3.38)."""
    return DietaryTypeRepository(db).find_all(active_only=active_only)  # type: ignore[return-value]
