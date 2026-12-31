"""Contextual recommendation engine package (Chapter 3.5)."""
from server.app.services.recommendation.scorers import (
    build_recommendation_reasons,
    compute_bayesian_rating,
    compute_budget_adjustment,
    compute_dish_score,
    compute_distance_score,
    compute_nutrition_score,
    compute_personal_score,
    compute_restaurant_score,
    compute_season_bonus,
    compute_target_meal_calories,
    compute_time_score,
    compute_trust_score,
    compute_weather_score,
)
from server.app.services.recommendation.service import RecommendationService

__all__ = [
    "RecommendationService",
    "build_recommendation_reasons",
    "compute_bayesian_rating",
    "compute_budget_adjustment",
    "compute_dish_score",
    "compute_distance_score",
    "compute_nutrition_score",
    "compute_personal_score",
    "compute_restaurant_score",
    "compute_season_bonus",
    "compute_target_meal_calories",
    "compute_time_score",
    "compute_trust_score",
    "compute_weather_score",
]
