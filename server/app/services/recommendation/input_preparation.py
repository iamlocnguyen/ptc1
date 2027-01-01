"""Step 1 (Data Preparation) for the Chapter 3.5 contextual recommendation engine.

Aggregates recommendation inputs into two distinct immutable structures:
- `UserInputData`: device location/radius, account, nutrition target, dietary/allergy
  constraints, preferences, 7-day interaction history, and scoring weights.
- `SystemInputData`: real-time Vietnam time/meal period, weather (mapped to the
  15 weather labels), highest-priority context rule, nearby active restaurants from PostGIS,
  and batch-loaded dish/ingredient/allergen/review feature maps.

Both are combined into `PreparedRecommendationInput` and handed off to Step 2 (Filtering)
and Step 3 (Scoring & Ranking).
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Mapping, Optional, Set, Tuple, cast

from sqlalchemy.orm import Session

from server.app.cores.recommendation_config import (
    DEFAULT_LOCATION_LAT,
    DEFAULT_LOCATION_LON,
    DEFAULT_RADIUS_KM,
    MAX_RADIUS_KM,
    MEAL_TYPE_SPECS,
    MIN_RADIUS_KM,
    WEIGHTS_COLD_START,
    WEIGHTS_PERSONALIZED,
)
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.models.user import User
from server.app.repositories.recommendation_repository import RecommendationRepository
from server.app.services.recommendation.scorers import compute_target_meal_calories
from server.app.services.weather.service import WeatherService

VN_TZ = timezone(timedelta(hours=7))


@dataclass(frozen=True)
class UserInputData:
    """User-supplied inputs, dietary/allergy constraints, preferences, and derived weights."""

    # Device / request inputs
    lat: float
    lon: float
    radius_km: float
    using_default_location: bool
    user: Optional[User]
    # Nutrition & dietary constraints
    target_calories: float
    has_body_profile: bool
    target_goal: Optional[str]
    budget_range: Optional[str]
    user_allergen_ids: Set[int]
    user_allergy_ing_ids: Set[int]
    strict_dietary_ids: Set[int]
    non_strict_dietary_ids: Set[int]
    allergy_filtered: bool
    # Preferences, interaction history & scoring weights
    fav_dish_ids: Set[int]
    fav_rest_ids: Set[int]
    cat_scores: Dict[int, int]
    recent_dish_ids: Set[int]
    recent_rest_ids: Set[int]
    has_personal_data: bool
    weights: Mapping[str, float]


@dataclass(frozen=True)
class SystemInputData:
    """System-resolved real-time context and pre-existing catalog data loaded from the DB."""

    # Real-time context (time, weather -> 15 labels, highest-priority context rule)
    now_utc: datetime
    now_vn: datetime
    today_vn: date
    meal_code: str
    meal_name: str
    meal_range: str
    meal_ratio: float
    is_main_meal: bool
    meal_type_id: Optional[int]
    weather_label_id: Optional[int]
    weather_label_code: str
    weather_label_name: str
    temperature: float
    rule_category_ids: Set[int]
    rule_tag_ids: Set[int]
    active_rule_names: List[str]
    # Pre-existing catalog data loaded from DB (distances stored in kilometers)
    nearby_restaurants: List[Tuple[Restaurant, float]]
    out_of_service_area: bool
    dishes_by_rest: Dict[int, List[Dish]]
    dish_meal_codes: Dict[int, Set[str]]
    dish_tag_ids_map: Dict[int, Set[int]]
    dish_dietary_ids_map: Dict[int, Set[int]]
    dish_ing_ids_map: Dict[int, Set[int]]
    ing_allergen_ids_map: Dict[int, Set[int]]
    review_stats: Dict[int, Tuple[int, Optional[float]]]


@dataclass(frozen=True)
class PreparedRecommendationInput:
    """Unified output container of Step 1 combining User and System input groups."""

    user_data: UserInputData
    system_data: SystemInputData


def resolve_meal_period(now_vn: datetime) -> Tuple[str, str, str, float, bool]:
    """Resolve the active meal slot for a Vietnam local timestamp.

    Args:
        now_vn: Current timestamp converted to `Asia/Ho_Chi_Minh`.

    Returns:
        Tuple of `(code, name, range_str, cal_ratio, is_main_meal)`.
        Handles overnight wrap-around for the `NIGHT` slot (23:00 - 05:00).
    """
    cur_t = now_vn.time()
    for code, name, _, start_t, end_t, _, ratio, is_main in MEAL_TYPE_SPECS:
        if start_t <= end_t:
            if start_t <= cur_t < end_t:
                return code, name, f"{start_t.strftime('%H:%M')} - {end_t.strftime('%H:%M')}", ratio, is_main
        else:
            # Overnight slot (NIGHT: 23:00 - 05:00)
            if cur_t >= start_t or cur_t < end_t:
                return code, name, f"{start_t.strftime('%H:%M')} - {end_t.strftime('%H:%M')}", ratio, is_main
    return "LUNCH", "Bữa trưa", "10:00 - 14:00", 0.35, True


def match_highest_priority_context_rule(
    repo: RecommendationRepository,
    weather_label_id: Optional[int],
    meal_type_id: Optional[int],
    temperature: Optional[float],
) -> Tuple[Set[int], Set[int], List[str]]:
    """Select the single highest-priority active context rule whose declared conditions all match.

    Args:
        repo: Recommendation read repository (returns active rules sorted by `priority DESC`).
        weather_label_id: Resolved weather label ID (or `None`).
        meal_type_id: Current meal type ID (or `None`).
        temperature: Effective ambient temperature in Celsius (or `None`).

    Returns:
        Tuple `(rule_category_ids, rule_tag_ids, active_rule_names)`.
    """
    for rule in repo.list_active_context_rules():
        if rule.weather_label_id is not None and rule.weather_label_id != weather_label_id:
            continue
        if rule.meal_type_id is not None and rule.meal_type_id != meal_type_id:
            continue
        if rule.min_temp is not None:
            if temperature is None or temperature < float(rule.min_temp):
                continue
        if rule.max_temp is not None:
            if temperature is None or temperature > float(rule.max_temp):
                continue
        cat_ids = {int(c.category_id) for c in (rule.category_links or [])}
        tag_ids = {int(t.tag_id) for t in (rule.tag_links or [])}
        return cat_ids, tag_ids, [rule.rule_name]
    return set(), set(), []


def prepare_system_input_data(
    db: Session,
    repo: RecommendationRepository,
    *,
    eff_lat: float,
    eff_lon: float,
    eff_radius_km: float,
    temp_override: Optional[float],
    weather_code_override: Optional[str],
    ref_utc: datetime,
) -> SystemInputData:
    """Gather all system-side real-time context and catalog feature maps for Step 1.

    Args:
        db: Active SQLAlchemy session.
        repo: Recommendation read repository.
        eff_lat: Normalized latitude (default campus location if client omitted GPS).
        eff_lon: Normalized longitude (default campus location if client omitted GPS).
        eff_radius_km: Clamped search radius in kilometers (`MIN_RADIUS_KM..MAX_RADIUS_KM`).
        temp_override: Optional temperature override for testing/simulation.
        weather_code_override: Optional weather label code override (case-insensitive).
        ref_utc: Reference UTC timestamp for deterministic evaluation.

    Returns:
        Populated immutable `SystemInputData`. Open-hours filtering is intentionally
        deferred to Step 2 so `nearby_restaurants` holds all active candidates in radius.
    """
    now_vn = ref_utc.astimezone(VN_TZ)
    today_vn = now_vn.date()

    meal_code, meal_name, meal_range, meal_ratio, is_main_meal = resolve_meal_period(now_vn)
    meal_type_row = repo.find_meal_type_by_code(meal_code)
    meal_type_id = int(meal_type_row.id) if meal_type_row and meal_type_row.id is not None else None

    # Weather resolution (OpenWeatherMap + 30-min weather_records cache -> neutral MILD)
    weather_rec, weather_lbl = WeatherService.get_current_weather_record_sync(db, eff_lat, eff_lon)
    if weather_code_override:
        ov = repo.find_weather_label_by_code_ci(weather_code_override)
        if ov is not None:
            weather_lbl = ov
    eff_temp = (
        float(temp_override)
        if temp_override is not None
        else (float(weather_rec.temperature) if weather_rec and weather_rec.temperature is not None else 25.0)
    )
    wl_id = int(weather_lbl.id) if weather_lbl and weather_lbl.id is not None else None
    wl_code = weather_lbl.code if weather_lbl else "MILD"
    wl_name = weather_lbl.name if weather_lbl else "Ôn hòa"

    rule_cat_ids, rule_tag_ids, active_rule_names = match_highest_priority_context_rule(
        repo, wl_id, meal_type_id, eff_temp
    )

    # Spatial candidate lookup within radius R (PostGIS returns distance in meters)
    rest_rows = repo.list_active_restaurants_within(eff_lat, eff_lon, eff_radius_km)
    out_of_service_area = False
    if not rest_rows:
        out_of_service_area = not repo.has_active_restaurant_within(eff_lat, eff_lon, MAX_RADIUS_KM)

    nearby_restaurants: List[Tuple[Restaurant, float]] = [
        (r, float(dm) / 1000.0) for r, dm in rest_rows
    ]
    nearby_rest_ids = [int(r.id) for r, _ in nearby_restaurants if r.id is not None]

    # Batch load dishes, meal types, tags, dietary types, ingredients, allergens, visible reviews
    fmaps = repo.load_dish_feature_maps(nearby_rest_ids)

    return SystemInputData(
        now_utc=ref_utc,
        now_vn=now_vn,
        today_vn=today_vn,
        meal_code=meal_code,
        meal_name=meal_name,
        meal_range=meal_range,
        meal_ratio=meal_ratio,
        is_main_meal=is_main_meal,
        meal_type_id=meal_type_id,
        weather_label_id=wl_id,
        weather_label_code=wl_code,
        weather_label_name=wl_name,
        temperature=eff_temp,
        rule_category_ids=rule_cat_ids,
        rule_tag_ids=rule_tag_ids,
        active_rule_names=active_rule_names,
        nearby_restaurants=nearby_restaurants,
        out_of_service_area=out_of_service_area,
        dishes_by_rest=cast(Dict[int, List[Dish]], fmaps["dishes_by_rest"]),
        dish_meal_codes=cast(Dict[int, Set[str]], fmaps["dish_meal_codes"]),
        dish_tag_ids_map=cast(Dict[int, Set[int]], fmaps["dish_tag_ids_map"]),
        dish_dietary_ids_map=cast(Dict[int, Set[int]], fmaps["dish_dietary_ids_map"]),
        dish_ing_ids_map=cast(Dict[int, Set[int]], fmaps["dish_ing_ids_map"]),
        ing_allergen_ids_map=cast(Dict[int, Set[int]], fmaps["ing_allergen_ids_map"]),
        review_stats=cast(Dict[int, Tuple[int, Optional[float]]], fmaps["review_stats"]),
    )


def prepare_user_input_data(
    repo: RecommendationRepository,
    *,
    lat: Optional[float],
    lon: Optional[float],
    radius_km: float,
    user_id: Optional[int],
    ref_utc: datetime,
    now_vn: datetime,
    meal_ratio: float,
    is_main_meal: bool,
) -> UserInputData:
    """Gather and normalize all user-supplied data, preferences, and scoring weights for Step 1.

    Args:
        repo: Recommendation read repository.
        lat: Raw client latitude (or `None` to fall back to campus default).
        lon: Raw client longitude (or `None` to fall back to campus default).
        radius_km: Requested search radius in kilometers (clamped to valid bounds).
        user_id: Authenticated user ID, or `None` for guest mode.
        ref_utc: Reference UTC timestamp used for the 7-day interaction lookback.
        now_vn: Vietnam local timestamp used to compute the user's age.
        meal_ratio: Active meal period share of daily calorie intake.
        is_main_meal: Whether the active meal slot is a main meal (controls default kcal).

    Returns:
        Populated immutable `UserInputData`.
    """
    using_default_location = lat is None or lon is None
    eff_lat = float(lat) if lat is not None else DEFAULT_LOCATION_LAT
    eff_lon = float(lon) if lon is not None else DEFAULT_LOCATION_LON
    eff_radius_km = max(MIN_RADIUS_KM, min(MAX_RADIUS_KM, float(radius_km)))

    user: Optional[User] = repo.find_user_by_id(user_id) if user_id is not None else None
    user_allergen_ids: Set[int] = set()
    user_allergy_ing_ids: Set[int] = set()
    strict_dietary_ids: Set[int] = set()
    non_strict_dietary_ids: Set[int] = set()
    fav_dish_ids: Set[int] = set()
    fav_rest_ids: Set[int] = set()
    cat_scores: Dict[int, int] = {}
    recent_dish_ids: Set[int] = set()
    recent_rest_ids: Set[int] = set()
    has_personal_data = False

    if user is not None and user.id is not None:
        uid = int(user.id)
        uctx = repo.load_user_context(uid, ref_utc - timedelta(days=7))
        user_allergen_ids = cast(Set[int], uctx["user_allergen_ids"])
        user_allergy_ing_ids = cast(Set[int], uctx["user_allergy_ing_ids"])
        strict_dietary_ids = cast(Set[int], uctx["strict_dietary_ids"])
        non_strict_dietary_ids = cast(Set[int], uctx["non_strict_dietary_ids"])
        fav_dish_ids = cast(Set[int], uctx["fav_dish_ids"])
        fav_rest_ids = cast(Set[int], uctx["fav_rest_ids"])
        cat_scores = cast(Dict[int, int], uctx["cat_scores"])
        recent_dish_ids = cast(Set[int], uctx["recent_dish_ids"])
        recent_rest_ids = cast(Set[int], uctx["recent_rest_ids"])

        has_personal_data = bool(
            user.onboarded_at is not None
            or fav_dish_ids
            or fav_rest_ids
            or cat_scores
            or recent_dish_ids
            or recent_rest_ids
            or strict_dietary_ids
            or non_strict_dietary_ids
        )

    weights: Mapping[str, float] = WEIGHTS_PERSONALIZED if has_personal_data else WEIGHTS_COLD_START

    target_cal, has_body_profile = compute_target_meal_calories(
        weight_kg=float(user.weight_kg) if user and user.weight_kg is not None else None,
        height_cm=float(user.height_cm) if user and user.height_cm is not None else None,
        gender=user.gender if user else None,
        birth_year=user.birth_year if user else None,
        activity_level=user.activity_level if user else None,
        target_goal=user.target_goal if user else None,
        meal_ratio=meal_ratio,
        is_main_meal=is_main_meal,
        current_year=now_vn.year,
    )

    allergy_filtered = bool(user_allergen_ids or user_allergy_ing_ids)

    return UserInputData(
        lat=eff_lat,
        lon=eff_lon,
        radius_km=eff_radius_km,
        using_default_location=using_default_location,
        user=user,
        target_calories=target_cal,
        has_body_profile=has_body_profile,
        target_goal=user.target_goal if user else None,
        budget_range=user.budget_range if user else None,
        user_allergen_ids=user_allergen_ids,
        user_allergy_ing_ids=user_allergy_ing_ids,
        strict_dietary_ids=strict_dietary_ids,
        non_strict_dietary_ids=non_strict_dietary_ids,
        allergy_filtered=allergy_filtered,
        fav_dish_ids=fav_dish_ids,
        fav_rest_ids=fav_rest_ids,
        cat_scores=cat_scores,
        recent_dish_ids=recent_dish_ids,
        recent_rest_ids=recent_rest_ids,
        has_personal_data=has_personal_data,
        weights=weights,
    )


def prepare_recommendation_input(
    db: Session,
    *,
    lat: Optional[float],
    lon: Optional[float],
    radius_km: float = DEFAULT_RADIUS_KM,
    user_id: Optional[int] = None,
    temp_override: Optional[float] = None,
    weather_code_override: Optional[str] = None,
    now_utc: Optional[datetime] = None,
) -> PreparedRecommendationInput:
    """Execute Step 1 (Data Preparation) and aggregate User + System inputs.

    Args:
        db: Active SQLAlchemy session.
        lat: Client latitude (or `None` for campus default).
        lon: Client longitude (or `None` for campus default).
        radius_km: Requested search radius in kilometers.
        user_id: Authenticated user ID, or `None` for guest mode.
        temp_override: Optional temperature override in Celsius.
        weather_code_override: Optional weather label code override.
        now_utc: Optional reference UTC timestamp.

    Returns:
        `PreparedRecommendationInput` containing `user_data` and `system_data`.
    """
    ref_utc = now_utc or datetime.now(timezone.utc)
    eff_lat = float(lat) if lat is not None else DEFAULT_LOCATION_LAT
    eff_lon = float(lon) if lon is not None else DEFAULT_LOCATION_LON
    eff_radius_km = max(MIN_RADIUS_KM, min(MAX_RADIUS_KM, float(radius_km)))

    repo = RecommendationRepository(db)
    # System context runs first so user calorie targeting uses the resolved meal slot and VN year.
    system_data = prepare_system_input_data(
        db,
        repo,
        eff_lat=eff_lat,
        eff_lon=eff_lon,
        eff_radius_km=eff_radius_km,
        temp_override=temp_override,
        weather_code_override=weather_code_override,
        ref_utc=ref_utc,
    )
    user_data = prepare_user_input_data(
        repo,
        lat=lat,
        lon=lon,
        radius_km=radius_km,
        user_id=user_id,
        ref_utc=ref_utc,
        now_vn=system_data.now_vn,
        meal_ratio=system_data.meal_ratio,
        is_main_meal=system_data.is_main_meal,
    )
    return PreparedRecommendationInput(user_data=user_data, system_data=system_data)
