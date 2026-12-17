"""SQLModel models package."""
# Nạp toàn bộ các model SQLModel để khởi tạo quan hệ và metadata CSDL
from server.app.models.user import User
from server.app.models.admin import Admin
from server.app.models.auth_session import AuthSession
from server.app.models.restaurant import Restaurant
from server.app.models.category import Category
from server.app.models.dish import Dish
from server.app.models.ingredient import Ingredient, DishIngredient
from server.app.models.ingredient_group import IngredientGroup
from server.app.models.favourite_dish import FavouriteDish
from server.app.models.favourite_restaurant import FavouriteRestaurant
from server.app.models.review import Review
from server.app.models.user_history import UserHistory
from server.app.models.meal_type import MealType, DishMealType
from server.app.models.weather import Weather
from server.app.models.weather_label import WeatherLabel, CategoryWeatherLabel
from server.app.models.season import Season
from server.app.models.opinion import Opinion
from server.app.models.seed_meta import SeedMeta
from server.app.models.notification import Notification
from server.app.models.hub_preset import PrecomputedHubRestaurant
from server.app.models.restaurant_report import RestaurantReport
from server.app.models.context_rule import ContextRule
from server.app.models.algorithm_config import AlgorithmConfig
from server.app.models.service_license_type import ServiceLicenseType

__all__ = [
    "User",
    "Admin",
    "AuthSession",
    "Restaurant",
    "RestaurantReport",
    "Category",
    "Dish",
    "Ingredient",
    "DishIngredient",
    "IngredientGroup",
    "FavouriteDish",
    "FavouriteRestaurant",
    "Review",
    "UserHistory",
    "MealType",
    "DishMealType",
    "Weather",
    "WeatherLabel",
    "CategoryWeatherLabel",
    "Season",
    "Opinion",
    "SeedMeta",
    "Notification",
    "PrecomputedHubRestaurant",
    "ContextRule",
    "AlgorithmConfig",
    "ServiceLicenseType",
]
