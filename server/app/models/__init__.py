"""SQLModel models package registering all 36 domain tables (1 file per table)."""
from server.app.models.admin import Admin
from server.app.models.allergen import Allergen
from server.app.models.auth_session import AuthSession
from server.app.models.category import Category
from server.app.models.context_rule import ContextRule
from server.app.models.context_rule_category import ContextRuleCategory
from server.app.models.context_rule_tag import ContextRuleTag
from server.app.models.dietary_type import DietaryType
from server.app.models.dish import Dish
from server.app.models.dish_dietary_type import DishDietaryType
from server.app.models.dish_ingredient import DishIngredient
from server.app.models.dish_meal_type import DishMealType
from server.app.models.dish_tag import DishTag
from server.app.models.favourite_dish import FavouriteDish
from server.app.models.favourite_restaurant import FavouriteRestaurant
from server.app.models.hub import Hub
from server.app.models.hub_restaurant import HubRestaurant
from server.app.models.ingredient import Ingredient
from server.app.models.ingredient_allergen import IngredientAllergen
from server.app.models.ingredient_group import IngredientGroup
from server.app.models.ingredient_season import IngredientSeason
from server.app.models.meal_type import MealType
from server.app.models.restaurant import Restaurant
from server.app.models.restaurant_report import RestaurantReport
from server.app.models.review import Review
from server.app.models.season import Season
from server.app.models.seed_meta import SeedMeta
from server.app.models.tag import Tag
from server.app.models.user import User
from server.app.models.user_allergen import UserAllergen
from server.app.models.user_allergy import UserAllergy
from server.app.models.user_category_preference import UserCategoryPreference
from server.app.models.user_dietary_preference import UserDietaryPreference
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
