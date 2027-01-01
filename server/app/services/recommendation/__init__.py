"""Contextual recommendation engine package (Chapter 3.5)."""
from server.app.services.recommendation.filtering import (
    FilteredRecommendationData,
    FilteredRestaurantCandidate,
    filter_system_candidates,
    is_restaurant_open,
)
from server.app.services.recommendation.input_preparation import (
    PreparedRecommendationInput,
    SystemInputData,
    UserInputData,
    prepare_recommendation_input,
)
from server.app.services.recommendation.scorers import (
    build_recommendation_reasons,
    compute_bayesian_rating,
    compute_budget_adjustment,
    compute_dish_score,
    compute_distance_score,
    compute_nutrition_score,
    compute_personal_score,
    compute_restaurant_score,
    compute_target_meal_calories,
    compute_time_score,
    compute_trust_score,
    compute_weather_score,
)
from server.app.services.recommendation.service import RecommendationService

__all__ = [
    "FilteredRecommendationData",
    "FilteredRestaurantCandidate",
    "PreparedRecommendationInput",
    "RecommendationService",
    "SystemInputData",
    "UserInputData",
    "build_recommendation_reasons",
    "compute_bayesian_rating",
    "compute_budget_adjustment",
    "compute_dish_score",
    "compute_distance_score",
    "compute_nutrition_score",
    "compute_personal_score",
    "compute_restaurant_score",
    "compute_target_meal_calories",
    "compute_time_score",
    "compute_trust_score",
    "compute_weather_score",
    "filter_system_candidates",
    "is_restaurant_open",
    "prepare_recommendation_input",
]
