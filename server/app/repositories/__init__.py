"""Repositories package providing Spring-style data access for all domain aggregates."""
from server.app.repositories.admin_repository import AdminRepository
from server.app.repositories.auth_session_repository import AuthSessionRepository
from server.app.repositories.base_repository import BaseRepository
from server.app.repositories.category_repository import CategoryRepository
from server.app.repositories.dietary_type_repository import DietaryTypeRepository
from server.app.repositories.dish_repository import DishRepository
from server.app.repositories.favourite_restaurant_repository import FavouriteRestaurantRepository
from server.app.repositories.hub_repository import HubRepository
from server.app.repositories.ingredient_group_repository import IngredientGroupRepository
from server.app.repositories.ingredient_repository import IngredientRepository
from server.app.repositories.meal_type_repository import MealTypeRepository
from server.app.repositories.recommendation_repository import RecommendationRepository
from server.app.repositories.restaurant_report_repository import RestaurantReportRepository
from server.app.repositories.restaurant_repository import RestaurantRepository
from server.app.repositories.review_repository import ReviewRepository
from server.app.repositories.season_repository import SeasonRepository
from server.app.repositories.tag_repository import TagRepository
from server.app.repositories.user_category_preference_repository import UserCategoryPreferenceRepository
from server.app.repositories.user_history_repository import UserHistoryRepository
from server.app.repositories.user_repository import UserRepository
from server.app.repositories.weather_repository import WeatherRepository

__all__ = [
    "AdminRepository",
    "AuthSessionRepository",
    "BaseRepository",
    "CategoryRepository",
    "DietaryTypeRepository",
    "DishRepository",
    "FavouriteRestaurantRepository",
    "HubRepository",
    "IngredientGroupRepository",
    "IngredientRepository",
    "MealTypeRepository",
    "RecommendationRepository",
    "RestaurantReportRepository",
    "RestaurantRepository",
    "ReviewRepository",
    "SeasonRepository",
    "TagRepository",
    "UserCategoryPreferenceRepository",
    "UserHistoryRepository",
    "UserRepository",
    "WeatherRepository",
]
