"""Softmax rotation & Hero/Feed selection strategies (SRP/OCP/DIP)."""
import math
import random
from typing import Callable, Generic, List, Optional, Set, Tuple, TypeVar

from server.app.services.recommendation.text_and_allergy import normalize_dish_key
from server.app.typedefs.recommendation import (
    ScoreableItemDict,
    SelectorRestaurantItemDict,
)

_TScoreable = TypeVar("_TScoreable", bound=ScoreableItemDict)
_TRestItem = TypeVar("_TRestItem", bound=SelectorRestaurantItemDict)


def softmax_sample_order(
    items: List[_TScoreable],
    rng: random.Random,
    pool_limit: int = 10,
    temperature: float = 12.0,
) -> List[_TScoreable]:
    """Weighted Softmax sampling without replacement across the top `pool_limit` items."""
    if temperature <= 0.0 or not math.isfinite(temperature):
        raise ValueError(f"temperature must be finite and > 0, got {temperature}")
    if len(items) <= 1 or pool_limit <= 1:
        return list(items)
    pool = list(items[:pool_limit])
    tail = list(items[pool_limit:])
    ordered: List[_TScoreable] = []
    while pool:
        if len(pool) == 1:
            ordered.append(pool.pop())
            break
        scores = [float(it["score"]) for it in pool]
        max_score = max(scores)
        weights = [math.exp((s - max_score) / temperature) for s in scores]
        picked = rng.choices(pool, weights=weights, k=1)[0]
        ordered.append(picked)
        pool.remove(picked)
    return ordered + tail


class SoftmaxRotationSelector(Generic[_TRestItem]):
    """Implements CandidateSelector with injectable RNG & diversity filter (OCP/DIP)."""

    def __init__(
        self,
        *,
        diverse_filter: Callable[[List[_TRestItem], int], List[_TRestItem]],
        hero_pool_limit: int = 8,
        feed_pool_limit: int = 10,
        temperature: float = 12.0,
        target_min: int = 6,
    ) -> None:
        if temperature <= 0.0 or not math.isfinite(temperature):
            raise ValueError(f"temperature must be finite and > 0, got {temperature}")
        if hero_pool_limit < 1 or feed_pool_limit < 1:
            raise ValueError("pool limits must be >= 1")
        self._diverse_filter = diverse_filter
        self._hero_pool_limit = hero_pool_limit
        self._feed_pool_limit = feed_pool_limit
        self._temperature = temperature
        self._target_min = target_min

    def select(
        self,
        scored_restaurants: List[_TRestItem],
        *,
        explicit_category_ids: Set[int],
        implicit_category_ids: Set[int],
        rng: Optional[random.Random] = None,
    ) -> Tuple[Optional[_TRestItem], List[_TRestItem]]:
        """Chọn quán Hero bằng Softmax, xáo trộn danh sách và chèn thêm quán khám phá mới."""
        remaining_restaurants = self._diverse_filter(scored_restaurants, self._target_min)
        active_rng = rng if rng is not None else random.Random()

        hero_item: Optional[_TRestItem] = None
        if remaining_restaurants:
            top_pool = remaining_restaurants[: min(self._hero_pool_limit, len(remaining_restaurants))]
            if len(top_pool) == 1:
                hero_item = top_pool[0]
            else:
                scores = [float(it["score"]) for it in top_pool]
                max_score = max(scores)
                exp_weights = [math.exp((s - max_score) / self._temperature) for s in scores]
                hero_item = active_rng.choices(top_pool, weights=exp_weights, k=1)[0]
            remaining_restaurants.remove(hero_item)
            remaining_restaurants = softmax_sample_order(
                remaining_restaurants,
                rng=active_rng,
                pool_limit=self._feed_pool_limit,
                temperature=self._temperature,
            )

        known_category_ids = explicit_category_ids | implicit_category_ids
        shown_ids: Set[int] = ({hero_item["restaurant"]["id"]} if hero_item else set()) | {
            r["restaurant"]["id"] for r in remaining_restaurants
        }
        existing_dish_keys: Set[str] = set()
        for it in ([hero_item] if hero_item else []) + remaining_restaurants:
            fd = it.get("featured_dish")
            if fd is not None:
                key = normalize_dish_key(fd.get("name"))
                if key:
                    existing_dish_keys.add(key)

        for item in scored_restaurants:
            if item["restaurant"]["id"] in shown_ids:
                continue
            fd_item = item.get("featured_dish")
            exp_dish_key = normalize_dish_key(fd_item.get("name") if fd_item is not None else None)
            if exp_dish_key and exp_dish_key in existing_dish_keys:
                continue
            cat = item.get("category_id")
            if cat and cat not in known_category_ids and "ATTP" in item["restaurant"]["service_licenses"]:
                item["badges"].append("✨ Khám phá hương vị mới")
                if len(remaining_restaurants) >= 3:
                    remaining_restaurants.insert(2, item)
                else:
                    remaining_restaurants.append(item)
                break

        return hero_item, remaining_restaurants
