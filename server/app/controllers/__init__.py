"""Controllers package."""
from server.app.controllers import (
    admin,
    auth_admin,
    auth_user,
    categories,
    dishes,
    ingredient_groups,
    ingredients,
    map,
    meal_types,
    recommendations,
    restaurants,
    user_category_preferences,
    user_profiles,
    weather,
)

__all__ = [
    "admin",
    "auth_admin",
    "auth_user",
    "categories",
    "dishes",
    "ingredient_groups",
    "ingredients",
    "map",
    "meal_types",
    "recommendations",
    "restaurants",
    "user_category_preferences",
    "user_profiles",
    "weather",
]
