"""Router tổng hợp cho toàn bộ API v1 của hệ thống PTC1."""
from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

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
