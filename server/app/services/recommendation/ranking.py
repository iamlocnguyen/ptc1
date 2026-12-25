"""Chấm điểm quán ăn 5 trục, sinh huy hiệu/giải thích, lọc đa dạng và đóng gói schema."""
import random
from typing import Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session

from server.app.core.url_validation import public_restaurant_image
from server.app.models.user import User
from server.app.schemas.recommendation import (
    FeaturedDishInfo,
    RecommendationDetail,
    RecommendedRestaurant,
)
from server.app.services.recommendation.repository import get_main_ingredient_seasons_batch
from server.app.services.recommendation.scorers import (
    CompositeScorer,
    DistanceScorer,
    NutritionScorer,
    PersonalScorer,
    TimeScorer,
    WeatherScorer,
    compute_budget_multiplier,
    compute_opinion_bonus,
    compute_seasonal_bonus,
    compute_trust_boost,
    resolve_budget_ceiling,
)
from server.app.services.recommendation.selectors import SoftmaxRotationSelector
from server.app.services.recommendation.text_and_allergy import (
    clamp,
    normalize_dish_key,
    normalize_text,
)
from server.app.services.recommendation_constants import (
    BUDGET_CEILING_MAP,
    DEFAULT_TAG_KEYWORD_RULES,
    SCORING_WEIGHTS_COLD_START,
    SCORING_WEIGHTS_PERSONALIZED,
)
from server.app.typedefs.recommendation import (
    AlgoConfigLike,
    DishCandidateDict,
    DishEvaluationDict,
    MealPeriodInfoDict,
    RestaurantDishGroupDict,
    RestaurantInfoDict,
    ScoredRestaurantDict,
    UserNutritionContextDict,
    UserPreferencesContextDict,
    WeatherContextDict,
)

BEST_SELLER_BONUS: float = 4.5


def build_dish_badges_and_explanation(
    d: DishCandidateDict,
    r_info: RestaurantInfoDict,
    period_info: MealPeriodInfoDict,
    season_name: Optional[str],
) -> Tuple[List[str], str]:
    """Sinh danh sách huy hiệu và câu giải thích đồng bộ cho một món ăn."""
    badges: List[str] = []
    if d.get("best_seller"):
        badges.append("🔥 Bán chạy")
    if d.get("context_badge"):
        badges.append(d["context_badge"])
    if d.get("is_exact_season") and season_name:
        badges.append(f"Hợp mùa {season_name}")
    if d.get("is_opinion_match"):
        badges.append("Hợp gu")
    if d.get("calories"):
        badges.append(f"{d['calories']} kcal")
    badges.append(f"Cách {r_info['distance_display']}")
    if "ATTP" in r_info["service_licenses"]:
        badges.append("Chuẩn ATTP")
    for lic_badge in r_info.get("license_badges", []):
        if lic_badge.get("code") != "ATTP" and lic_badge.get("label"):
            badges.append(str(lic_badge["label"]))
    overall_score = r_info.get("overall_rating")
    if overall_score is not None and overall_score >= 4.5:
        badges.append(f"⭐ Đánh giá cao ({overall_score})")

    if d.get("best_seller"):
        explanation = (
            f"{d['name']} là món bán chạy của quán, phù hợp khẩu vị và mục tiêu {period_info['name']} của bạn, "
            f"chỉ cách {r_info['distance_display']}."
        )
    else:
        explanation = (
            f"{d['name']} phù hợp khẩu vị và mục tiêu {period_info['name']} của bạn, "
            f"chỉ cách {r_info['distance_display']}."
        )
    return badges, explanation


def to_recommended_restaurant(item: ScoredRestaurantDict) -> RecommendedRestaurant:
    """Đóng gói dict ứng viên nội bộ thành `RecommendedRestaurant`."""
    r = item["restaurant"]
    d = item["featured_dish"]
    return RecommendedRestaurant(
        id=r["id"],
        name=r["name"],
        address=r["address"],
        latitude=r["latitude"],
        longitude=r["longitude"],
        phone=r["phone"],
        open_time=r["open_time"],
        close_time=r["close_time"],
        is_sponsor=r["is_sponsor"],
        rating=r.get("rating"),
        overall_rating=r.get("overall_rating"),
        admin_rating=r.get("admin_rating"),
        service_licenses=r["service_licenses"],
        license_badges=r.get("license_badges", []),
        distance_km=r["distance_km"],
        distance_display=r["distance_display"],
        image_url=public_restaurant_image(r.get("image_url")),
        recommendation=RecommendationDetail(
            score=item["score"],
            featured_dish=FeaturedDishInfo(
                id=d["id"],
                name=d["name"],
                price=d["price"],
                calories=d["calories"],
                image_url=d["image_url"],
                category_id=d["category_id"],
                dietary_tags=d["dietary_tags"],
                best_seller=bool(d.get("best_seller", False)),
            ),
            badges=list(item["badges"]),
            explanation=item["explanation"],
        ),
    )


def score_restaurants(
    db: Session,
    restaurant_dishes_map: Dict[int, RestaurantDishGroupDict],
    user_ctx: UserNutritionContextDict,
    weather_ctx: WeatherContextDict,
    prefs_ctx: UserPreferencesContextDict,
    period_info: MealPeriodInfoDict,
    algo_cfg: Optional[AlgoConfigLike] = None,
) -> List[ScoredRestaurantDict]:
    """Bước 6: Chấm điểm 5 trục cho từng món ăn và tổng hợp thành điểm quán ăn."""
    candidate_dish_ids = [
        d["id"]
        for r_data in restaurant_dishes_map.values()
        for d in r_data["dishes"]
    ]
    # Nạp hàng loạt mùa nguyên liệu chính để tránh N+1 query trong vòng lặp món
    main_seasons_map = get_main_ingredient_seasons_batch(db, candidate_dish_ids)

    user: Optional[User] = user_ctx["user"]
    ceilings_map = algo_cfg.budget_ceilings.model_dump() if algo_cfg else None
    budget_ceiling = resolve_budget_ceiling(
        user.budget_range if user else None,
        ceilings_map=ceilings_map or BUDGET_CEILING_MAP,
    )
    user_budget_type = normalize_text(user.budget_range if user else "").casefold()

    # Nếu là khách vãng lai / người mới chưa có dữ liệu sở thích thì dùng trọng số Cold Start (0% cá nhân)
    if algo_cfg is not None:
        w_obj = algo_cfg.weights_personalized if prefs_ctx["has_personal_data"] else algo_cfg.weights_cold_start
        w_time, w_nutrition, w_distance, w_personal, w_weather = (
            w_obj.time, w_obj.nutrition, w_obj.distance, w_obj.personal, w_obj.weather
        )
        weather_cat_pct = float(algo_cfg.weather_blend_category_pct)
        bonuses_cfg = algo_cfg.bonuses.model_dump()
        tag_keyword_rules = algo_cfg.tag_keyword_rules or DEFAULT_TAG_KEYWORD_RULES
    else:
        weights = SCORING_WEIGHTS_PERSONALIZED if prefs_ctx["has_personal_data"] else SCORING_WEIGHTS_COLD_START
        w_time, w_nutrition, w_distance, w_personal, w_weather = weights
        weather_cat_pct = 0.65
        bonuses_cfg = None
        tag_keyword_rules = DEFAULT_TAG_KEYWORD_RULES

    active_context_tags = weather_ctx["active_context_tags"]
    norm_context_tags = {
        normalize_text(t).lower()
        for t in (active_context_tags or [])
        if isinstance(t, str) and normalize_text(t)
    }

    composite_scorer = CompositeScorer([
        TimeScorer(weight=w_time),
        NutritionScorer(weight=w_nutrition),
        DistanceScorer(weight=w_distance),
        PersonalScorer(weight=w_personal),
        WeatherScorer(weight=w_weather),
    ])
    score_context: Dict[str, object] = {
        "match_code": period_info["match_code"],
        "target_meal_cal": user_ctx["target_meal_cal"],
        "effective_goal": user_ctx["effective_goal"],
        "favourite_dish_ids": prefs_ctx["favourite_dish_ids"],
        "explicit_category_ids": prefs_ctx["explicit_category_ids"],
        "implicit_category_ids": prefs_ctx["implicit_category_ids"],
        "user_dietary": user_ctx["user_dietary"],
        "weather_category_ids": weather_ctx["weather_category_ids"],
        "active_context_tags": active_context_tags,
        "norm_context_tags": norm_context_tags,
        "category_blend_pct": weather_cat_pct,
        "tag_keyword_rules": tag_keyword_rules,
    }
    user_dietary_set = {p for p in user_ctx["user_dietary"] if p}

    scored_restaurants: List[ScoredRestaurantDict] = []
    for r_data in restaurant_dishes_map.values():
        r_info = r_data["info"]
        dishes = r_data["dishes"]
        if not dishes:
            continue

        best_dish: Optional[DishCandidateDict] = None
        best_dish_score = -1.0
        best_badges: List[str] = []
        all_dish_scores: List[float] = []
        dish_evals: List[DishEvaluationDict] = []

        for d in dishes:
            d_with_dist: Dict[str, object] = {**d, "distance_km": r_info["distance_km"]}
            raw_dish_score, _ = composite_scorer.evaluate(d_with_dist, score_context)
            if "context_badge" in d_with_dist:
                d["context_badge"] = str(d_with_dist["context_badge"])

            is_fav_dish = d["id"] in prefs_ctx["favourite_dish_ids"]
            is_explicit_cat = d["category_id"] in prefs_ctx["explicit_category_ids"]
            dish_tags_cf = {normalize_text(t).casefold() for t in (d.get("dietary_tags") or [])}
            matched_dietary_pref = bool(user_dietary_set and (user_dietary_set & dish_tags_cf))

            budget_mult = compute_budget_multiplier(d["price"], budget_ceiling, user_budget_type)
            season_bonus, is_exact_season = compute_seasonal_bonus(
                main_seasons=main_seasons_map.get(d["id"], set()),
                current_season_id=weather_ctx["current_season_id"],
                category_id=d["category_id"],
                season_category_ids=weather_ctx["season_category_ids"],
                bonuses_cfg=bonuses_cfg,
            )
            d["is_exact_season"] = is_exact_season

            best_seller_pts = bonuses_cfg["best_seller"] if bonuses_cfg else BEST_SELLER_BONUS
            best_seller_bonus = best_seller_pts if d.get("best_seller") else 0.0
            cat_opinion_score = prefs_ctx["opinion_scores"].get(d["category_id"], 0) if d["category_id"] is not None else 0
            opinion_bonus = compute_opinion_bonus(cat_opinion_score)
            d["is_opinion_match"] = cat_opinion_score >= 100

            final_dish_score = clamp(
                raw_dish_score * budget_mult + season_bonus + best_seller_bonus + opinion_bonus,
                0.0,
                100.0,
            )
            all_dish_scores.append(final_dish_score)

            dish_evals.append({
                "dish": d,
                "dish_score": final_dish_score,
                "personal_match": bool(is_fav_dish or d["is_opinion_match"] or is_explicit_cat or matched_dietary_pref),
            })

            if final_dish_score > best_dish_score:
                best_dish_score = final_dish_score
                best_dish = d
                best_badges, _ = build_dish_badges_and_explanation(
                    d, r_info, period_info, weather_ctx["season_name"]
                )

        if not best_dish:
            continue

        # Chiều sâu thực đơn: 75% món tốt nhất + 25% trung bình Top 3 món của quán, cộng điểm uy tín
        top_dish_scores = sorted(all_dish_scores, reverse=True)[:3]
        menu_depth_score = sum(top_dish_scores) / len(top_dish_scores)
        trust_boost = compute_trust_boost(r_info, bonuses_cfg=bonuses_cfg)
        recent_penalty = -6.0 if r_info["id"] in user_ctx.get("recent_restaurant_ids", set()) else 0.0
        final_restaurant_score = clamp(
            0.75 * best_dish_score + 0.25 * menu_depth_score + trust_boost + recent_penalty,
            0.0,
            100.0,
        )
        _, explanation = build_dish_badges_and_explanation(
            best_dish, r_info, period_info, weather_ctx["season_name"]
        )

        for ev in dish_evals:
            ev["rest_score"] = round(
                clamp(0.75 * ev["dish_score"] + 0.25 * menu_depth_score + trust_boost, 0.0, 100.0),
                1,
            )
        dish_evals.sort(
            key=lambda ev: (
                -int(ev["personal_match"]),
                -ev.get("rest_score", 0.0),
                float(ev["dish"]["price"]),
                ev["dish"]["id"],
            )
        )

        scored_restaurants.append({
            "restaurant": r_info,
            "score": round(final_restaurant_score, 1),
            "featured_dish": best_dish,
            "badges": best_badges,
            "explanation": explanation,
            "category_id": best_dish["category_id"],
            "scored_dishes": dish_evals,
        })

    scored_restaurants.sort(key=lambda x: x["score"], reverse=True)
    return scored_restaurants


def select_diverse_contextual_items(
    scored_restaurants: List[ScoredRestaurantDict],
    target_min: int = 6,
) -> List[ScoredRestaurantDict]:
    """Lọc đa dạng 3 pha: tránh trùng tên món đặc trưng và tránh dồn nhiều quán cùng danh mục."""
    if not scored_restaurants:
        return []
    min_needed = max(1, int(target_min))
    chosen: List[ScoredRestaurantDict] = []
    chosen_r_ids: Set[int] = set()
    seen_dish_keys: Set[str] = set()
    cat_counts: Dict[int, int] = {}

    # Pha 1: <= 2 quán/danh mục & khác món; Pha 2: <= 3 quán/danh mục; Pha 3: lấy thêm nếu quá ít
    for max_cat, require_unique_dish in ((2, True), (3, True), (999, False)):
        if len(chosen) >= min_needed and max_cat > 2:
            break
        for item in scored_restaurants:
            r_id = int(item["restaurant"]["id"])
            if r_id in chosen_r_ids:
                continue
            cat_id = int(item.get("category_id") or 0)
            if cat_counts.get(cat_id, 0) >= max_cat:
                continue
            dish_key = normalize_dish_key((item.get("featured_dish") or {}).get("name"))
            if require_unique_dish and dish_key and dish_key in seen_dish_keys:
                continue
            chosen.append(item)
            chosen_r_ids.add(r_id)
            cat_counts[cat_id] = cat_counts.get(cat_id, 0) + 1
            if dish_key:
                seen_dish_keys.add(dish_key)
            if not require_unique_dish and len(chosen) >= min_needed:
                break
    return chosen


def select_feed_and_hero(
    scored_restaurants: List[ScoredRestaurantDict],
    explicit_category_ids: Set[int],
    implicit_category_ids: Set[int],
    seed: Optional[int],
) -> Tuple[Optional[ScoredRestaurantDict], List[ScoredRestaurantDict]]:
    """Bước 7: Lọc đa dạng, bốc ngẫu nhiên có trọng số Softmax và chèn quán Khám phá."""
    selector = SoftmaxRotationSelector[ScoredRestaurantDict](
        diverse_filter=select_diverse_contextual_items,
        hero_pool_limit=12,
        feed_pool_limit=15,
        temperature=18.0,
        target_min=6,
    )
    rng = random.Random(seed) if seed is not None else random.Random()
    return selector.select(
        scored_restaurants,
        explicit_category_ids=explicit_category_ids,
        implicit_category_ids=implicit_category_ids,
        rng=rng,
    )
