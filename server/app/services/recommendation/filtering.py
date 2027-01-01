"""Step 2 (Filtering) for the Chapter 3.5 contextual recommendation engine.

Filters ONLY the system-side candidate pool (`prepared.system_data.nearby_restaurants` and
`prepared.system_data.dishes_by_rest`) against user constraints (`prepared.user_data`) and
current Vietnam local time (`prepared.system_data.now_vn`):
1. Drop closed restaurants (missing hours = keep, equal hours = 24h, `close < open` = overnight).
2. Drop dishes containing any declared allergy ingredient or allergen group (unverified dishes
   remain eligible and carry a warning in the output).
3. Drop dishes missing any required strict dietary type.
4. Drop restaurants with zero remaining valid dishes.

Results are returned in memory as `FilteredRecommendationData` for Step 3 scoring and are not
persisted to the database.
"""
from dataclasses import dataclass
from datetime import time
from typing import List, Optional, Set

from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.services.recommendation.input_preparation import PreparedRecommendationInput


@dataclass(frozen=True)
class FilteredRestaurantCandidate:
    """One open restaurant and its dishes that passed allergy and strict dietary filters."""

    restaurant: Restaurant
    distance_km: float
    valid_dishes: List[Dish]


@dataclass(frozen=True)
class FilteredRecommendationData:
    """In-memory output of Step 2 handed off directly to Step 3 scoring and ranking."""

    candidates: List[FilteredRestaurantCandidate]


def is_restaurant_open(open_time: Optional[time], close_time: Optional[time], now_t: time) -> bool:
    """Check whether a restaurant is open at Vietnam local time `now_t`.

    Args:
        open_time: Restaurant opening time, or `None` if unknown.
        close_time: Restaurant closing time, or `None` if unknown.
        now_t: Current local time (`Asia/Ho_Chi_Minh`).

    Returns:
        `True` if the restaurant should remain eligible. Missing hours are kept (`True`),
        equal hours mean 24-hour operation (`True`), and `close_time < open_time` handles
        overnight schedules.
    """
    if open_time is None or close_time is None:
        return True
    if open_time == close_time:
        return True
    if close_time < open_time:
        return now_t >= open_time or now_t < close_time
    return open_time <= now_t < close_time


def filter_system_candidates(prepared: PreparedRecommendationInput) -> FilteredRecommendationData:
    """Filter system-side restaurants and dishes using user constraints and current time.

    Args:
        prepared: Combined in-memory output of Step 1 (`user_data` + `system_data`).

    Returns:
        `FilteredRecommendationData` containing only open restaurants with at least one
        eligible dish after allergy and strict dietary exclusion.
    """
    u = prepared.user_data
    s = prepared.system_data
    now_t = s.now_vn.time()

    candidates: List[FilteredRestaurantCandidate] = []
    for rest, dist_km in s.nearby_restaurants:
        # 1. Exclude closed restaurants according to Vietnam local time
        if not is_restaurant_open(rest.open_time, rest.close_time, now_t):
            continue

        rid = int(rest.id or 0)
        cand_dishes = s.dishes_by_rest.get(rid, [])
        if not cand_dishes:
            continue

        valid_dishes: List[Dish] = []
        for dish in cand_dishes:
            did = int(dish.id or 0)
            d_ings = s.dish_ing_ids_map.get(did, set())

            # 2. Exclude dishes containing any user allergy ingredient or allergen group
            if u.user_allergy_ing_ids and (d_ings & u.user_allergy_ing_ids):
                continue
            if u.user_allergen_ids:
                dish_allergens: Set[int] = set()
                for iid in d_ings:
                    dish_allergens.update(s.ing_allergen_ids_map.get(iid, set()))
                if dish_allergens & u.user_allergen_ids:
                    continue

            # 3. Exclude dishes that do not satisfy ALL strict dietary preferences
            d_dietary = s.dish_dietary_ids_map.get(did, set())
            if u.strict_dietary_ids and not u.strict_dietary_ids.issubset(d_dietary):
                continue

            valid_dishes.append(dish)

        # 4. Exclude restaurants with no remaining eligible dishes
        if not valid_dishes:
            continue

        candidates.append(
            FilteredRestaurantCandidate(
                restaurant=rest,
                distance_km=dist_km,
                valid_dishes=valid_dishes,
            )
        )

    return FilteredRecommendationData(candidates=candidates)
