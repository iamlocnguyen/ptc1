"""Exact Chapter 3.5 scoring functions for dishes and restaurants."""
from typing import Dict, List, Optional, Set, Tuple

from server.app.cores.recommendation_config import (
    ACTIVITY_MULTIPLIERS,
    BUDGET_BONUS_WITHIN,
    BUDGET_CEILINGS_VND,
    BUDGET_PENALTY_HIGH_OVER,
    BUDGET_PENALTY_SLIGHT_OVER,
    DEFAULT_MAIN_MEAL_KCAL,
    DEFAULT_SNACK_MEAL_KCAL,
    DISTANCE_SCORE_EXPONENT,
    DISTANCE_SCORE_MAX_KM,
    GOAL_MULTIPLIERS,
    RESTAURANT_DISH_WEIGHT,
    RESTAURANT_TRUST_WEIGHT,
    SEASON_BONUS_EXACT,
    TRUST_ATTP_POINTS,
    TRUST_BAYESIAN_PRIOR_COUNT,
    TRUST_DEFAULT_ADMIN_RATING,
    TRUST_REVIEW_MAX_POINTS,
    TRUST_SPONSOR_POINTS,
)


def clamp_score(value: float, low: float = 0.0, high: float = 100.0) -> float:
    """Clamp numeric score into `[low, high]`."""
    return max(low, min(high, float(value)))


def compute_target_meal_calories(
    weight_kg: Optional[float],
    height_cm: Optional[float],
    gender: Optional[str],
    birth_year: Optional[int],
    activity_level: Optional[str],
    target_goal: Optional[str],
    meal_ratio: float,
    is_main_meal: bool,
    current_year: int,
) -> Tuple[float, bool]:
    """Compute target meal calories via Mifflin-St Jeor (Section 3.5.4c).

    Returns:
        `(target_kcal, has_body_profile)`. Falls back to 650 kcal (main) or 230 kcal (snack)
        whenever any required body metric is missing.
    """
    if (
        weight_kg is None
        or height_cm is None
        or gender is None
        or birth_year is None
        or activity_level is None
    ):
        return (DEFAULT_MAIN_MEAL_KCAL if is_main_meal else DEFAULT_SNACK_MEAL_KCAL), False

    age = max(1, current_year - int(birth_year))
    g_up = gender.upper()
    s = 5.0 if g_up == "MALE" else (-161.0 if g_up == "FEMALE" else -78.0)
    bmr = 10.0 * float(weight_kg) + 6.25 * float(height_cm) - 5.0 * float(age) + s
    act_mult = ACTIVITY_MULTIPLIERS.get(activity_level.upper(), 1.55)
    goal_mult = GOAL_MULTIPLIERS.get((target_goal or "").upper(), 1.00)
    daily_kcal = max(800.0, bmr * act_mult * goal_mult)
    return round(daily_kcal * float(meal_ratio), 1), True


def compute_time_score(dish_meal_type_codes: Set[str], current_meal_code: str) -> float:
    """Table 3.63 time-of-day score: unlabelled=50, all 6 slots=70, exact match=100, mismatch=30."""
    if not dish_meal_type_codes:
        return 50.0
    if len(dish_meal_type_codes) >= 6:
        return 70.0
    if current_meal_code in dish_meal_type_codes:
        return 100.0
    return 30.0


def compute_nutrition_score(
    calories: Optional[int],
    target_meal_cal: float,
    target_goal: Optional[str],
) -> float:
    """Table 3.63 nutrition score: `max(0, 100 - 100 * k * |cal - target| / target)`."""
    if calories is None or target_meal_cal <= 0:
        return 50.0
    cal = float(calories)
    goal = (target_goal or "").upper()
    if (goal == "LOSE_WEIGHT" and cal > target_meal_cal) or (goal == "GAIN_WEIGHT" and cal < target_meal_cal):
        k = 1.5
    else:
        k = 1.0
    return max(0.0, 100.0 - 100.0 * k * abs(cal - target_meal_cal) / target_meal_cal)


def compute_distance_score(distance_km: float) -> float:
    """Table 3.63 distance score: `100 * (1 - d/5)^1.8` using fixed 5 km reference."""
    if distance_km <= 0.0:
        return 100.0
    if distance_km >= DISTANCE_SCORE_MAX_KM:
        return 0.0
    return 100.0 * ((1.0 - (distance_km / DISTANCE_SCORE_MAX_KM)) ** DISTANCE_SCORE_EXPONENT)


def compute_personal_score(
    category_score: int,
    is_favourite_dish: bool,
    is_favourite_restaurant: bool,
    matches_non_strict_dietary: bool,
    viewed_within_7_days: bool,
) -> float:
    """Table 3.63 personal score: category_score (default 50) + fav dish (+20) + fav rest (+10) + dietary (+10) + recent view (+10), max 100."""
    total = float(category_score)
    if is_favourite_dish:
        total += 20.0
    if is_favourite_restaurant:
        total += 10.0
    if matches_non_strict_dietary:
        total += 10.0
    if viewed_within_7_days:
        total += 10.0
    return clamp_score(total)


def compute_weather_score(
    dish_category_id: Optional[int],
    dish_tag_ids: Set[int],
    rule_category_ids: Set[int],
    rule_tag_ids: Set[int],
) -> float:
    """Table 3.63 weather & context score from the single highest-priority matching rule."""
    has_cats = bool(rule_category_ids)
    has_tags = bool(rule_tag_ids)
    if not has_cats and not has_tags:
        return 50.0
    cat_match = dish_category_id is not None and dish_category_id in rule_category_ids
    tag_match = bool(dish_tag_ids & rule_tag_ids)
    if has_cats and has_tags:
        if cat_match and tag_match:
            return 100.0
        if cat_match or tag_match:
            return 75.0
        return 50.0
    if has_cats:
        return 100.0 if cat_match else 50.0
    return 100.0 if tag_match else 50.0


def compute_budget_adjustment(price_vnd: float, budget_range: Optional[str]) -> float:
    """Table 3.63 budget adjustment: +5 if p<=C, -5 if C<p<=1.2C, -10 if p>1.2C, 0 if unset/UNLIMITED."""
    if not budget_range:
        return 0.0
    ceiling = BUDGET_CEILINGS_VND.get(budget_range.upper())
    if ceiling is None:
        return 0.0
    if price_vnd <= ceiling:
        return BUDGET_BONUS_WITHIN
    if price_vnd <= 1.2 * ceiling:
        return BUDGET_PENALTY_SLIGHT_OVER
    return BUDGET_PENALTY_HIGH_OVER


def compute_season_bonus(has_in_season_main_ingredient: bool) -> float:
    """Table 3.63 seasonal bonus: +5 if a main ingredient is in current season (excluding ALL_YEAR), else 0."""
    return SEASON_BONUS_EXACT if has_in_season_main_ingredient else 0.0


def compute_dish_score(
    s_time: float,
    s_nutrition: float,
    s_distance: float,
    s_personal: float,
    s_weather: float,
    weights: Dict[str, float],
    b_budget: float,
    b_season: float,
) -> float:
    """Section 3.5.4a: `S_dish = max(0, min(100, S_base + B_budget + B_season))`."""
    s_base = (
        weights["time"] * s_time
        + weights["nutrition"] * s_nutrition
        + weights["distance"] * s_distance
        + weights["personal"] * s_personal
        + weights["weather"] * s_weather
    )
    return clamp_score(s_base + b_budget + b_season)


def compute_bayesian_rating(
    visible_review_count: int,
    visible_avg_rating: Optional[float],
    admin_rating: Optional[float],
) -> float:
    """Section 3.5.5b: `R = (n * r + 5 * R0) / (n + 5)` with `R0 = admin_rating or 2.5`."""
    r0 = float(admin_rating) if admin_rating is not None else TRUST_DEFAULT_ADMIN_RATING
    if visible_review_count <= 0 or visible_avg_rating is None:
        return r0
    n = float(visible_review_count)
    return (n * float(visible_avg_rating) + TRUST_BAYESIAN_PRIOR_COUNT * r0) / (n + TRUST_BAYESIAN_PRIOR_COUNT)


def compute_trust_score(
    has_valid_attp: bool,
    visible_review_count: int,
    visible_avg_rating: Optional[float],
    admin_rating: Optional[float],
    is_sponsor: bool,
) -> Tuple[float, float]:
    """Section 3.5.5b: `S_trust = min(100, attp(50) + R/5*50 + sponsor(5))`. Returns `(S_trust, R)`."""
    r_adj = compute_bayesian_rating(visible_review_count, visible_avg_rating, admin_rating)
    attp_pts = TRUST_ATTP_POINTS if has_valid_attp else 0.0
    review_pts = (r_adj / 5.0) * TRUST_REVIEW_MAX_POINTS
    sponsor_pts = TRUST_SPONSOR_POINTS if is_sponsor else 0.0
    return min(100.0, attp_pts + review_pts + sponsor_pts), r_adj


def compute_restaurant_score(s_dish: float, s_trust: float) -> float:
    """Section 3.5.5c: `S_restaurant = 0.85 * S_dish + 0.15 * S_trust`."""
    return RESTAURANT_DISH_WEIGHT * s_dish + RESTAURANT_TRUST_WEIGHT * s_trust


def build_recommendation_reasons(
    scores: Dict[str, float],
    weights: Dict[str, float],
    has_body_profile: bool,
) -> List[str]:
    """Section 3.5.8: pick up to 2 criteria with score >= 75 and largest `w * S`."""
    label_map = {
        "time": "Đúng bữa",
        "nutrition": "Phù hợp mức năng lượng" if has_body_profile else "Phù hợp mức năng lượng tham khảo",
        "distance": "Gần bạn",
        "personal": "Hợp sở thích",
        "weather": "Hợp thời tiết",
    }
    eligible = [
        (weights[k] * scores[k], label_map[k])
        for k in ("time", "nutrition", "distance", "personal", "weather")
        if scores[k] >= 75.0 and weights[k] > 0.0
    ]
    eligible.sort(key=lambda pair: -pair[0])
    reasons = [lbl for _, lbl in eligible[:2]]
    return reasons if reasons else ["Phù hợp điều kiện đã chọn"]
