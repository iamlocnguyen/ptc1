"""Xây dựng các cụm gợi ý Curated Hub (4 cụm Khám phá) và Lucky Pick."""
import random
from typing import Callable, Dict, List, Optional, Set, Tuple

from server.app.models.user import User
from server.app.schemas.recommendation import (
    ContextualRecommendationResponse,
    CuratedHubResponse,
    LuckyPickResponse,
    RecommendedRestaurant,
)
from server.app.services.recommendation.ranking import (
    build_dish_badges_and_explanation,
    to_recommended_restaurant,
)
from server.app.services.recommendation.scorers import (
    is_valid_positive_price,
    resolve_budget_band,
    resolve_budget_ceiling,
)
from server.app.services.recommendation.text_and_allergy import normalize_dish_key
from server.app.services.recommendation_constants import BUDGET_CEILING_MAP
from server.app.typedefs.recommendation import (
    ContextualBundleDict,
    DishEvaluationDict,
    MealPeriodInfoDict,
    ScoredRestaurantDict,
    TupleSortKeyFn,
)


def pick_diverse_curated(
    candidates: List[RecommendedRestaurant],
    limit: int,
    used_restaurant_ids: Optional[Set[int]] = None,
    used_dish_keys: Optional[Set[str]] = None,
) -> List[RecommendedRestaurant]:
    """Chọn tối đa `limit` quán cho từng cụm Curated Hub, ưu tiên khác quán & khác món với cụm trên."""
    if limit <= 0 or not candidates:
        return []

    seen_r: Set[int] = set(used_restaurant_ids or ())
    seen_d: Set[str] = set(used_dish_keys or ())
    chosen_indices: List[int] = []
    chosen_set: Set[int] = set()

    def _run_pass(need_unique_r: bool, need_unique_d: bool) -> None:
        for idx, item in enumerate(candidates):
            if len(chosen_indices) >= limit:
                break
            if idx in chosen_set:
                continue
            dish_key = normalize_dish_key(item.recommendation.featured_dish.name)
            if need_unique_r and item.id in seen_r:
                continue
            if need_unique_d and dish_key and dish_key in seen_d:
                continue
            chosen_set.add(idx)
            chosen_indices.append(idx)
            seen_r.add(item.id)
            if dish_key:
                seen_d.add(dish_key)

    for need_unique_r, need_unique_d in ((True, True), (True, False)):
        if len(chosen_indices) >= limit:
            break
        _run_pass(need_unique_r, need_unique_d)

    # Chỉ tái sử dụng quán đã xuất hiện ở cụm trên khi không còn quán mới nào khả dụng
    if not chosen_indices:
        for need_unique_r, need_unique_d in ((False, True), (False, False)):
            if len(chosen_indices) >= limit:
                break
            _run_pass(need_unique_r, need_unique_d)

    return [candidates[i] for i in chosen_indices]


def select_budget_picks(
    scored_restaurants: List[ScoredRestaurantDict],
    user: Optional[User],
    used_restaurant_ids: Set[int],
    used_dish_keys: Set[str],
    period_info: MealPeriodInfoDict,
    season_name: Optional[str],
    limit: int = 5,
    ceilings_map: Optional[Dict[str, float]] = None,
    budget_meal_max: Optional[float] = None,
) -> List[RecommendedRestaurant]:
    """Chọn tối đa `limit` quán cho cụm Bữa Ăn Tiết Kiệm với fallback 3 tầng không vượt trần giá."""
    if limit <= 0 or not scored_restaurants:
        return []

    active_ceilings = ceilings_map or BUDGET_CEILING_MAP
    budget_max = float(active_ceilings.get("budget", 40000.0))
    moderate_max = float(active_ceilings.get("moderate", 80000.0))
    premium_max = float(active_ceilings.get("premium", 300000.0))

    band_key, _ = resolve_budget_band(user.budget_range if user else None)
    band_lo = 0.0 if band_key in ("budget", "default") else (budget_max if band_key == "moderate" else moderate_max + 0.01)
    chosen: List[RecommendedRestaurant] = []
    chosen_r_ids: Set[int] = set()
    seen_r: Set[int] = set(used_restaurant_ids)
    seen_d: Set[str] = set(used_dish_keys)

    def run_pass(
        price_predicate: Callable[[float], bool],
        sort_key_fn: TupleSortKeyFn,
        require_unique_r: bool,
        require_unique_d: bool,
    ) -> None:
        if len(chosen) >= limit:
            return
        candidates: List[Tuple[Tuple[object, ...], ScoredRestaurantDict, DishEvaluationDict]] = []
        for item in scored_restaurants:
            r_info = item["restaurant"]
            r_id = r_info["id"]
            if r_id in chosen_r_ids or (require_unique_r and r_id in seen_r):
                continue

            eligible_dishes: List[DishEvaluationDict] = []
            for ev in item.get("scored_dishes", []):
                raw_price = ev["dish"].get("price")
                if not is_valid_positive_price(raw_price):
                    continue
                if not price_predicate(float(raw_price)):
                    continue
                dish_key = normalize_dish_key(ev["dish"].get("name"))
                if require_unique_d and dish_key and dish_key in seen_d:
                    continue
                eligible_dishes.append(ev)

            if eligible_dishes:
                best_ev = min(eligible_dishes, key=lambda ev: sort_key_fn(ev, r_info))
                candidates.append((sort_key_fn(best_ev, r_info), item, best_ev))

        candidates.sort(key=lambda entry: entry[0])
        for _, item, best_ev in candidates:
            if len(chosen) >= limit:
                break
            r_info = item["restaurant"]
            r_id = r_info["id"]
            dish_key = normalize_dish_key(best_ev["dish"].get("name"))
            if r_id in chosen_r_ids or (require_unique_d and dish_key and dish_key in seen_d):
                continue

            badges, explanation = build_dish_badges_and_explanation(
                best_ev["dish"], r_info, period_info, season_name
            )
            chosen.append(
                to_recommended_restaurant({
                    "restaurant": r_info,
                    "score": best_ev.get("rest_score", 0.0),
                    "featured_dish": best_ev["dish"],
                    "badges": badges,
                    "explanation": explanation,
                })
            )
            chosen_r_ids.add(r_id)
            seen_r.add(r_id)
            if dish_key:
                seen_d.add(dish_key)

    def _in_active_band(price: float) -> bool:
        if band_key == "budget":
            return 0.0 < price <= budget_max
        if band_key == "moderate":
            return budget_max <= price <= moderate_max
        if band_key == "premium":
            return moderate_max < price <= premium_max
        return 0.0 < price <= 50000.0

    primary_sort: TupleSortKeyFn = lambda ev, r_info: (
        -int(ev["personal_match"]), -ev.get("rest_score", 0.0), float(ev["dish"]["price"]),
        r_info["distance_km"], r_info["id"], ev["dish"]["id"],
    )

    # Nhánh trần giá Bữa Ăn Tiết Kiệm riêng (REQ-133): độc lập với budget_range, bất biến giá <= cap
    if budget_meal_max is not None:
        if not is_valid_positive_price(budget_meal_max):
            return []
        strict_cap = float(budget_meal_max)
        cap_pred = lambda p: 0.0 < p <= strict_cap
        run_pass(cap_pred, primary_sort, require_unique_r=True, require_unique_d=True)
        run_pass(cap_pred, primary_sort, require_unique_r=False, require_unique_d=True)
        run_pass(cap_pred, primary_sort, require_unique_r=False, require_unique_d=False)
        return chosen

    primary_pred = _in_active_band
    downward_sort: TupleSortKeyFn = lambda ev, r_info: (
        -int(ev["personal_match"]), -ev.get("rest_score", 0.0), max(0.0, band_lo - float(ev["dish"]["price"])),
        r_info["distance_km"], r_info["id"], ev["dish"]["id"],
    )

    # Tầng A: Đúng dải & tách quán/món; Tầng B: Đúng dải & cho phép quán đã dùng ở cụm trên
    run_pass(primary_pred, primary_sort, require_unique_r=True, require_unique_d=True)
    run_pass(primary_pred, primary_sort, require_unique_r=False, require_unique_d=True)

    # Tầng C: Thiếu quán -> nới xuống mức rẻ hơn cho gói moderate/premium (tuyệt đối không vượt trần)
    if len(chosen) < limit and band_key in ("moderate", "premium"):
        cheaper_cap = budget_max if band_key == "moderate" else moderate_max
        cheaper_pred = (lambda p: 0.0 < p < cheaper_cap) if band_key == "moderate" else (lambda p: 0.0 < p <= cheaper_cap)
        run_pass(cheaper_pred, downward_sort, require_unique_r=True, require_unique_d=True)
        run_pass(cheaper_pred, downward_sort, require_unique_r=False, require_unique_d=True)

    if len(chosen) < limit:
        band_ceiling = {
            "budget": budget_max,
            "moderate": moderate_max,
            "premium": premium_max,
            "default": 50000.0,
        }[band_key]
        within_ceiling_pred = lambda p: 0.0 < p <= band_ceiling
        run_pass(primary_pred, primary_sort, require_unique_r=False, require_unique_d=False)
        if band_key in ("moderate", "premium"):
            run_pass(within_ceiling_pred, downward_sort, require_unique_r=False, require_unique_d=False)

    if not chosen and band_key == "default":
        run_pass(lambda p: p > 0.0, primary_sort, require_unique_r=False, require_unique_d=False)

    return chosen


def build_curated_hub(
    bundle: ContextualBundleDict,
    seed: Optional[int] = None,
    budget_meal_max: Optional[float] = None,
) -> CuratedHubResponse:
    """Chia kết quả CARS thành 4 cụm riêng biệt (Top 3, Calo, Thẩm định, Tiết kiệm)."""
    rec = bundle["contextual_response"]
    hub_user = bundle["user"]

    feed_candidates: List[RecommendedRestaurant] = (
        ([rec.hero_restaurant] if rec.hero_restaurant else []) + list(rec.recommended_restaurants)
    )
    feed_ids = {r.id for r in feed_candidates}
    all_candidates: List[RecommendedRestaurant] = feed_candidates + [
        to_recommended_restaurant(it)
        for it in bundle["scored_restaurants"]
        if it["restaurant"]["id"] not in feed_ids
    ]

    hub_rng = random.Random(seed) if seed is not None else random.Random()

    def _rotate_top(items: List[RecommendedRestaurant], window: int) -> List[RecommendedRestaurant]:
        if len(items) <= 1 or window <= 1:
            return items
        head = list(items[:window])
        hub_rng.shuffle(head)
        return head + list(items[window:])

    # Cụm 1: Top 3 gợi ý cấp tốc (ưu tiên gần nhất + điểm CARS cao, xoay vòng trong Top 8)
    quick_candidates = _rotate_top(
        sorted(all_candidates, key=lambda r: (r.distance_km, -r.recommendation.score, r.id)),
        window=8,
    )
    top3_picks = pick_diverse_curated(quick_candidates, 3)
    used_r: Set[int] = {r.id for r in top3_picks}
    used_d: Set[str] = {
        k for k in (normalize_dish_key(r.recommendation.featured_dish.name) for r in top3_picks) if k
    }

    # Cụm 2: Chuẩn Thể Trạng & Calo (ưu tiên món nằm trong trần ngân sách người dùng)
    algo_cfg = bundle.get("algo_cfg")
    hub_ceilings = algo_cfg.budget_ceilings.model_dump() if algo_cfg else None
    hub_budget_ceiling = resolve_budget_ceiling(
        hub_user.budget_range if hub_user else None,
        ceilings_map=hub_ceilings or BUDGET_CEILING_MAP,
    )
    nutrition_candidates = [r for r in all_candidates if r.recommendation.featured_dish.calories is not None]
    nutrition_candidates.sort(
        key=lambda r: (
            1 if (hub_budget_ceiling is None or r.recommendation.featured_dish.price <= hub_budget_ceiling) else 0,
            r.recommendation.score,
            -r.id,
        ),
        reverse=True,
    )
    nutrition_candidates = _rotate_top(nutrition_candidates, window=12)
    nutrition_picks = pick_diverse_curated(
        nutrition_candidates or all_candidates,
        5 if nutrition_candidates else 4,
        used_restaurant_ids=used_r,
        used_dish_keys=used_d,
    )
    used_r.update(r.id for r in nutrition_picks)
    used_d.update(
        k for k in (normalize_dish_key(r.recommendation.featured_dish.name) for r in nutrition_picks) if k
    )

    # Cụm 3: Thẩm Định Viên Khuyên Thử (admin_rating >= 4.0, có nhãn chứng nhận active, hoặc rating >= 4.5)
    critic_candidates = [
        r for r in all_candidates
        if (r.admin_rating is not None and r.admin_rating >= 4.0)
        or bool(r.license_badges)
        or "ATTP" in r.service_licenses
        or (r.rating is not None and r.rating >= 4.5)
    ]
    critic_candidates.sort(
        key=lambda r: (
            r.admin_rating or 0.0,
            1 if (r.license_badges or "ATTP" in r.service_licenses) else 0,
            len(r.license_badges),
            r.overall_rating or r.rating or 0.0,
        ),
        reverse=True,
    )
    critic_candidates = _rotate_top(critic_candidates, window=12)
    critic_picks = pick_diverse_curated(
        critic_candidates or all_candidates,
        5 if critic_candidates else 4,
        used_restaurant_ids=used_r,
        used_dish_keys=used_d,
    )
    used_r.update(r.id for r in critic_picks)
    used_d.update(
        k for k in (normalize_dish_key(r.recommendation.featured_dish.name) for r in critic_picks) if k
    )

    # Cụm 4: Bữa Ăn Tiết Kiệm bám sát trần giá tiết kiệm riêng (nếu có) hoặc dải ngân sách & gu người dùng
    budget_picks = select_budget_picks(
        scored_restaurants=bundle["scored_restaurants"],
        user=hub_user,
        used_restaurant_ids=used_r,
        used_dish_keys=used_d,
        period_info=bundle["period_info"],
        season_name=bundle["season_name"],
        limit=5,
        ceilings_map=hub_ceilings,
        budget_meal_max=budget_meal_max,
    )

    return CuratedHubResponse(
        context=rec.context,
        top3_quick_picks=top3_picks,
        nutrition_picks=nutrition_picks,
        critic_picks=critic_picks,
        budget_picks=budget_picks,
    )


def build_lucky_pick(
    rec: ContextualRecommendationResponse,
    seed: Optional[int] = None,
    exclude_restaurant_id: Optional[int] = None,
) -> LuckyPickResponse:
    """Bốc thăm ngẫu nhiên 1 quán từ nhóm quán an toàn đứng đầu (tránh lặp quán vừa bốc)."""
    pool = ([rec.hero_restaurant] if rec.hero_restaurant else []) + list((rec.recommended_restaurants or [])[:10])
    if not pool:
        return LuckyPickResponse(
            context=rec.context,
            restaurant=None,
            quote="Hiện chưa tìm thấy quán phù hợp quanh đây, thử tăng bán kính nhé!",
        )

    if exclude_restaurant_id is not None and len(pool) >= 2:
        filtered_pool = [r for r in pool if r.id != exclude_restaurant_id]
        if filtered_pool:
            pool = filtered_pool

    rng = random.Random(seed) if seed is not None else random.Random()
    quotes = [
        "Vũ trụ đã gọi tên quán này, xách xe đi ăn thôi!",
        "Số phận hôm nay trao quyền chọn món cho quán này!",
        "Khỏi cần nghĩ nữa, hôm nay ăn quán này là chuẩn bài!",
        "Tín hiệu từ vũ trụ: Quán này đang chờ bạn ghé!",
    ]
    return LuckyPickResponse(
        context=rec.context,
        restaurant=rng.choice(pool),
        quote=rng.choice(quotes),
    )
