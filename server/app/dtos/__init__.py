"""Pydantic DTOs package."""
from server.app.dtos.user import UserRegister, UserLogin, UserResponse
from server.app.dtos.admin import AdminLogin, AdminResponse
from server.app.dtos.common import LoginRequest, RoleLoginResponse
from server.app.dtos.map import PlaceItem, MapSearchResponse, MapReverseResponse
from server.app.dtos.restaurant import (
    RestaurantCreate,
    RestaurantUpdate,
    RestaurantResponse,
    NearbyRestaurantResponse,
    DistanceResponse,
    RestaurantRouteResponse,
)
from server.app.dtos.user_profile import (
    UserProfileBase,
    UserProfileUpdate,
    UserProfileResponse,
)

__all__ = [
    "UserRegister",
    "UserLogin",
    "UserResponse",
    "AdminLogin",
    "AdminResponse",
    "LoginRequest",
    "RoleLoginResponse",
    "PlaceItem",
    "MapSearchResponse",
    "MapReverseResponse",
    "RestaurantCreate",
    "RestaurantUpdate",
    "RestaurantResponse",
    "NearbyRestaurantResponse",
    "DistanceResponse",
    "RestaurantRouteResponse",
    "UserProfileBase",
    "UserProfileUpdate",
    "UserProfileResponse",
]
