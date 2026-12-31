"""SQLModel models package registering all 36 domain tables."""
from server.app.models.admin import Admin
from server.app.models.allergen import Allergen, IngredientAllergen, UserAllergen, UserAllergy
from server.app.models.auth_session import AuthSession
from server.app.models.category import Category
from server.app.models.context_rule import ContextRule, ContextRuleCategory, ContextRuleTag
from server.app.models.dietary_type import DietaryType, DishDietaryType, UserDietaryPreference
from server.app.models.dish import Dish
from server.app.models.favourite_dish import FavouriteDish
from server.app.models.favourite_restaurant import FavouriteRestaurant
from server.app.models.hub import Hub, HubRestaurant
from server.app.models.ingredient import DishIngredient, Ingredient, IngredientSeason
from server.app.models.ingredient_group import IngredientGroup
from server.app.models.meal_type import DishMealType, MealType
from server.app.models.restaurant import Restaurant
from server.app.models.restaurant_report import RestaurantReport
from server.app.models.review import Review
from server.app.models.season import Season
from server.app.models.seed_meta import SeedMeta
from server.app.models.tag import DishTag, Tag
from server.app.models.user import User
from server.app.models.user_category_preference import UserCategoryPreference
from server.app.models.user_history import UserHistory
from server.app.models.weather_label import WeatherLabel
from server.app.models.weather_record import WeatherRecord

# Backward-compatible aliases (not separate tables)
Opinion = UserCategoryPreference
PrecomputedHubRestaurant = HubRestaurant
Weather = WeatherRecord

__all__ = [
    "Admin",
    "Allergen",
    "AuthSession",
    "Category",
    "ContextRule",
    "ContextRuleCategory",
    "ContextRuleTag",
    "DietaryType",
    "Dish",
    "DishDietaryType",
    "DishIngredient",
    "DishMealType",
    "DishTag",
    "FavouriteDish",
    "FavouriteRestaurant",
    "Hub",
    "HubRestaurant",
    "Ingredient",
    "IngredientAllergen",
    "IngredientGroup",
    "IngredientSeason",
    "MealType",
    "Opinion",
    "PrecomputedHubRestaurant",
    "Restaurant",
    "RestaurantReport",
    "Review",
    "Season",
    "SeedMeta",
    "Tag",
    "User",
    "UserAllergen",
    "UserAllergy",
    "UserCategoryPreference",
    "UserDietaryPreference",
    "UserHistory",
    "Weather",
    "WeatherLabel",
    "WeatherRecord",
]
