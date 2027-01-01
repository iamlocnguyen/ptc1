"""Chapter 3.5 contextual restaurant recommendation engine, quick clusters, and random dish picker."""
from datetime import datetime
import random
from typing import List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from server.app.cores.recommendation_config import (
    BUDGET_CEILINGS_VND,
    CATEGORY_SCORE_DEFAULT,
    DEFAULT_QUICK_BUDGET_VND,
    DEFAULT_RADIUS_KM,
    DEFAULT_RECOMMENDATION_PAGE_SIZE,
    LUCKY_NO_REPEAT_RECENT,
    LUCKY_TOP_POOL_SIZE,
)
from server.app.cores.url_validation import public_restaurant_image
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant, has_valid_attp_license
from server.app.repositories.recommendation_repository import RecommendationRepository
from server.app.dtos.recommendation import (
    ContextInfo,
    ContextualRecommendationResponse,
    CuratedHubResponse,
    FeaturedDishInfo,
    LuckyPickResponse,
    RecommendationDetail,
    RecommendedRestaurant,
)
from server.app.services.recommendation.filtering import filter_system_candidates
from server.app.services.recommendation.input_preparation import prepare_recommendation_input
from server.app.services.recommendation.scorers import (
    build_recommendation_reasons,
    compute_budget_adjustment,
    compute_dish_score,
    compute_distance_score,
    compute_nutrition_score,
    compute_personal_score,
    compute_restaurant_score,
    compute_time_score,
    compute_trust_score,
    compute_weather_score,
)

DISCLAIMER_TEXT = (
    "Thông tin dị ứng và thành phần dinh dưỡng chỉ mang tính tham khảo. "
    "Vui lòng xác nhận trực tiếp với quán trước khi dùng bữa nếu bạn có tiền sử dị ứng."
)
UNVERIFIED_ALLERGEN_WARNING = "Món chưa được xác minh nguyên liệu dị ứng — vui lòng hỏi trực tiếp quán."


def _format_distance(distance_km: float) -> str:
    if distance_km < 1.0:
        return f"{int(round(distance_km * 1000))} m"
    return f"{distance_km:.1f} km"


def _restaurant_sort_key(entry: dict) -> tuple:
    """Section 3.5.8 tie-break: S_restaurant DESC -> S_trust DESC -> distance ASC -> id ASC."""
    return (
        -round(entry["s_restaurant"], 6),
        -round(entry["s_trust"], 6),
        round(entry["distance_km"], 6),
        int(entry["restaurant"].id or 0),
    )


def _diversify_restaurants(scored: List[dict]) -> List[dict]:
    """Section 3.5.8: prevent more than 2 consecutive restaurants with the same representative dish category."""
    remaining = list(scored)
    result: List[dict] = []
    while remaining:
        blocked_cat: Optional[int] = None
        if len(result) >= 2:
            c1 = result[-1]["category_id"]
            c2 = result[-2]["category_id"]
            if c1 is not None and c1 == c2:
                blocked_cat = c1

        chosen_idx = 0
        if blocked_cat is not None:
            for idx, cand in enumerate(remaining):
                if cand["category_id"] != blocked_cat:
                    chosen_idx = idx
                    break
        result.append(remaining.pop(chosen_idx))
    return result


class RecommendationService:
    """Implements the full Chapter 3.5 filtering, scoring, ranking, diversification, and quick-pick logic."""

    @staticmethod
    def _evaluate_candidates(
        db: Session,
        lat: Optional[float],
        lon: Optional[float],
        radius_km: float = DEFAULT_RADIUS_KM,
        user_id: Optional[int] = None,
        temp_override: Optional[float] = None,
        weather_code_override: Optional[str] = None,
        now_utc: Optional[datetime] = None,
    ) -> Tuple[ContextInfo, List[dict], List[dict]]:
        """Run Step 1 (preparation), Step 2 (filtering), and Chapter 3.5 dish & restaurant scoring.

        Returns:
            `(context_info, diversified_restaurants, all_valid_dish_entries)`
        """
        # Step 1: Prepare and aggregate User + System input data
        prepared = prepare_recommendation_input(
            db,
            lat=lat,
            lon=lon,
            radius_km=radius_km,
            user_id=user_id,
            temp_override=temp_override,
            weather_code_override=weather_code_override,
            now_utc=now_utc,
        )
        u = prepared.user_data
        s = prepared.system_data

        # Step 2: Filter system-side restaurants and dishes using user constraints and current time
        filtered = filter_system_candidates(prepared)

        # Step 3: Score eligible dishes and aggregate restaurant scores
        scored_restaurants: List[dict] = []
        all_valid_dishes: List[dict] = []

        for cand in filtered.candidates:
            rest = cand.restaurant
            dist_km = cand.distance_km
            rid = int(rest.id or 0)

            s_dist = compute_distance_score(dist_km)
            vis_cnt, vis_avg = s.review_stats.get(rid, (0, None))
            has_attp = has_valid_attp_license(rest.licenses, today=s.today_vn)
            s_trust, r_adj = compute_trust_score(
                has_valid_attp=has_attp,
                visible_review_count=vis_cnt,
                visible_avg_rating=vis_avg,
                admin_rating=float(rest.admin_rating) if rest.admin_rating is not None else None,
                is_sponsor=bool(rest.is_sponsor),
            )

            valid_dish_evals: List[dict] = []
            for d in cand.valid_dishes:
                did = int(d.id or 0)
                d_dietary = s.dish_dietary_ids_map.get(did, set())

                s_time = compute_time_score(s.dish_meal_codes.get(did, set()), s.meal_code)
                s_nutr = compute_nutrition_score(d.calories, u.target_calories, u.target_goal)
                cat_score = (
                    u.cat_scores.get(int(d.category_id), CATEGORY_SCORE_DEFAULT)
                    if d.category_id is not None
                    else CATEGORY_SCORE_DEFAULT
                )
                s_pers = compute_personal_score(
                    category_score=cat_score,
                    is_favourite_dish=did in u.fav_dish_ids,
                    is_favourite_restaurant=rid in u.fav_rest_ids,
                    matches_non_strict_dietary=bool(u.non_strict_dietary_ids & d_dietary),
                    viewed_within_7_days=(did in u.recent_dish_ids or rid in u.recent_rest_ids),
                )
                s_weath = compute_weather_score(
                    dish_category_id=int(d.category_id) if d.category_id is not None else None,
                    dish_tag_ids=s.dish_tag_ids_map.get(did, set()),
                    rule_category_ids=s.rule_category_ids,
                    rule_tag_ids=s.rule_tag_ids,
                )

                b_budget = compute_budget_adjustment(float(d.price), u.budget_range)

                s_dish = compute_dish_score(
                    s_time=s_time,
                    s_nutrition=s_nutr,
                    s_distance=s_dist,
                    s_personal=s_pers,
                    s_weather=s_weath,
                    weights=u.weights,
                    b_budget=b_budget,
                )

                criteria_scores = {
                    "time": s_time,
                    "nutrition": s_nutr,
                    "distance": s_dist,
                    "personal": s_pers,
                    "weather": s_weath,
                }
                reasons = build_recommendation_reasons(criteria_scores, u.weights, u.has_body_profile)
                eval_entry = {
                    "dish": d,
                    "restaurant": rest,
                    "distance_km": dist_km,
                    "s_dish": s_dish,
                    "s_trust": s_trust,
                    "s_weather": s_weath,
                    "s_restaurant": compute_restaurant_score(s_dish, s_trust),
                    "r_adj": r_adj,
                    "has_attp": has_attp,
                    "reasons": reasons,
                }
                valid_dish_evals.append(eval_entry)
                all_valid_dishes.append(eval_entry)

            # Representative dish: highest S_dish, tie-break lower price -> lower dish.id (Section 3.5.8)
            valid_dish_evals.sort(key=lambda e: (-round(e["s_dish"], 6), float(e["dish"].price), int(e["dish"].id or 0)))
            best = valid_dish_evals[0]
            scored_restaurants.append(
                {
                    "restaurant": rest,
                    "featured": best,
                    "s_restaurant": best["s_restaurant"],
                    "s_trust": s_trust,
                    "s_dish": best["s_dish"],
                    "distance_km": dist_km,
                    "category_id": int(best["dish"].category_id) if best["dish"].category_id is not None else None,
                    "valid_dishes": valid_dish_evals,
                }
            )

        # Deterministic sort (Section 3.5.8): S_restaurant DESC -> S_trust DESC -> distance ASC -> id ASC
        scored_restaurants.sort(key=_restaurant_sort_key)
        diversified = _diversify_restaurants(scored_restaurants)

        guest_notice = None
        if u.user is None or not u.allergy_filtered:
            guest_notice = "Kết quả chưa được lọc dị ứng. Đăng nhập và khai báo dị ứng để được lọc an toàn hơn."
        if u.using_default_location:
            loc_msg = "Đang sử dụng vị trí tham chiếu mặc định (Giảng đường Nguyễn Đăng, Học viện Nông nghiệp Việt Nam)."
            guest_notice = f"{guest_notice} {loc_msg}" if guest_notice else loc_msg
        if s.out_of_service_area:
            area_msg = "Khu vực hiện tại chưa được hỗ trợ (không có quán trong bán kính 5 km). Bạn có thể xem gợi ý quanh vị trí mặc định."
            guest_notice = f"{guest_notice} {area_msg}" if guest_notice else area_msg

        context_info = ContextInfo(
            meal_period=s.meal_name,
            meal_time_range=s.meal_range,
            weather_desc=f"{s.weather_label_name} ({round(s.temperature, 1)}°C)",
            weather_label=s.weather_label_id,
            weather_label_code=s.weather_label_code,
            weather_label_name=s.weather_label_name,
            active_context_tags=s.active_rule_names,
            target_calories_display=f"~{int(round(u.target_calories))} kcal",
            unverified_allergies=[],
            allergy_filtered=u.allergy_filtered,
            using_default_location=u.using_default_location,
            out_of_service_area=s.out_of_service_area,
            guest_notice=guest_notice,
            disclaimer=DISCLAIMER_TEXT,
        )
        return context_info, diversified, all_valid_dishes

    @staticmethod
    def _to_recommended_restaurant(entry: dict) -> RecommendedRestaurant:
        rest: Restaurant = entry["restaurant"]
        feat = entry["featured"]
        d: Dish = feat["dish"]
        dist_km: float = entry["distance_km"]
        reasons: List[str] = feat["reasons"]
        badges: List[str] = list(reasons)
        if feat["has_attp"]:
            badges.append("Chuẩn ATTP")
        if rest.is_sponsor:
            badges.append("Tài trợ")
        if d.calories is not None:
            badges.append(f"{d.calories} kcal")

        open_label = None
        if rest.open_time is None or rest.close_time is None:
            open_label = "Chưa rõ giờ mở cửa"

        return RecommendedRestaurant(
            id=int(rest.id or 0),
            name=rest.name,
            address=rest.address,
            latitude=rest.latitude,
            longitude=rest.longitude,
            phone=rest.phone,
            open_time=rest.open_time,
            close_time=rest.close_time,
            open_hours_label=open_label,
            is_sponsor=bool(rest.is_sponsor),
            rating=round(feat["r_adj"], 2),
            overall_rating=round(feat["r_adj"], 2),
            admin_rating=float(rest.admin_rating) if rest.admin_rating is not None else None,
            licenses=rest.licenses or [],
            license_badges=rest.license_badges,
            distance_km=round(dist_km, 2),
            distance_display=_format_distance(dist_km),
            image_url=public_restaurant_image(rest.image_url),
            recommendation=RecommendationDetail(
                score=round(entry["s_restaurant"], 2),
                dish_score=round(entry["s_dish"], 2),
                trust_score=round(entry["s_trust"], 2),
                featured_dish=FeaturedDishInfo(
                    id=int(d.id or 0),
                    name=d.name,
                    price=float(d.price),
                    calories=d.calories,
                    image_url=d.image_url,
                    category_id=int(d.category_id) if d.category_id is not None else None,
                    dietary_types=[],
                    allergen_verified=bool(d.allergen_verified),
                    allergen_warning=None if d.allergen_verified else UNVERIFIED_ALLERGEN_WARNING,
                ),
                badges=badges,
                reasons=reasons,
                explanation=" · ".join(reasons),
            ),
        )

    @staticmethod
    def get_contextual_recommendations(
        db: Session,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        radius_km: float = DEFAULT_RADIUS_KM,
        user_id: Optional[int] = None,
        temp: Optional[float] = None,
        weather_code: Optional[str] = None,
        humidity: Optional[float] = None,
        precipitation: Optional[float] = None,
        condition: Optional[str] = None,
        weather_label: Optional[int] = None,
        seed: Optional[int] = None,
        page: int = 1,
        page_size: int = DEFAULT_RECOMMENDATION_PAGE_SIZE,
    ) -> ContextualRecommendationResponse:
        """Return paginated, diversified contextual restaurant recommendations (Section 3.5.8)."""
        ctx, diversified, _ = RecommendationService._evaluate_candidates(
            db=db,
            lat=lat,
            lon=lon,
            radius_km=radius_km,
            user_id=user_id,
            temp_override=temp,
            weather_code_override=weather_code,
        )
        total = len(diversified)
        start = (max(1, page) - 1) * max(1, page_size)
        paged = diversified[start : start + page_size]
        items = [RecommendationService._to_recommended_restaurant(e) for e in paged]
        hero = items[0] if items else None
        return ContextualRecommendationResponse(
            context=ctx,
            hero_restaurant=hero,
            recommended_restaurants=items,
            page=max(1, page),
            page_size=max(1, page_size),
            total=total,
        )

    @staticmethod
    def get_curated_hub(
        db: Session,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        radius_km: float = DEFAULT_RADIUS_KM,
        user_id: Optional[int] = None,
        temp: Optional[float] = None,
        weather_code: Optional[str] = None,
        humidity: Optional[float] = None,
        precipitation: Optional[float] = None,
        condition: Optional[str] = None,
        weather_label: Optional[int] = None,
        seed: Optional[int] = None,
        budget_meal_max: Optional[int] = None,
    ) -> CuratedHubResponse:
        """Return the 3 quick clusters from Section 3.5.7 ('Gần bạn', 'Vừa túi tiền', 'Hợp thời tiết')
        plus backward-compatible fields for Mobile ExploreScreen.
        """
        ctx, diversified, _ = RecommendationService._evaluate_candidates(
            db=db,
            lat=lat,
            lon=lon,
            radius_km=radius_km,
            user_id=user_id,
            temp_override=temp,
            weather_code_override=weather_code,
        )
        user = RecommendationRepository(db).find_user_by_id(user_id) if user_id is not None else None

        # Cluster 1: "Gần bạn" (distance <= 1 km)
        nearby = [
            RecommendationService._to_recommended_restaurant(e)
            for e in diversified
            if e["distance_km"] <= 1.0
        ][:10]

        # Cluster 2: "Vừa túi tiền" (price <= user ceiling; default 30,000 VND; UNLIMITED = no cap)
        budget_cap: Optional[float] = float(budget_meal_max) if budget_meal_max is not None else None
        if budget_cap is None:
            if user and user.budget_range:
                if user.budget_range.upper() == "UNLIMITED":
                    budget_cap = None
                else:
                    budget_cap = BUDGET_CEILINGS_VND.get(user.budget_range.upper(), DEFAULT_QUICK_BUDGET_VND)
            else:
                budget_cap = DEFAULT_QUICK_BUDGET_VND

        budget_entries: List[dict] = []
        for e in diversified:
            matching_dishes = [
                dv for dv in e["valid_dishes"]
                if budget_cap is None or float(dv["dish"].price) <= budget_cap
            ]
            if matching_dishes:
                chosen = matching_dishes[0]
                budget_entries.append({
                    **e,
                    "featured": chosen,
                    "s_dish": chosen["s_dish"],
                    "s_restaurant": chosen["s_restaurant"],
                })
        budget_entries.sort(key=_restaurant_sort_key)
        budget_picks = [RecommendationService._to_recommended_restaurant(e) for e in budget_entries[:10]]

        # Cluster 3: "Hợp thời tiết" (S_weather >= 75)
        weather_entries: List[dict] = []
        for e in diversified:
            w_dishes = [dv for dv in e["valid_dishes"] if dv["s_weather"] >= 75.0]
            if w_dishes:
                chosen = w_dishes[0]
                weather_entries.append({
                    **e,
                    "featured": chosen,
                    "s_dish": chosen["s_dish"],
                    "s_restaurant": chosen["s_restaurant"],
                })
        weather_entries.sort(key=_restaurant_sort_key)
        weather_picks = [RecommendationService._to_recommended_restaurant(e) for e in weather_entries[:10]]

        critic_picks = [
            RecommendationService._to_recommended_restaurant(e)
            for e in diversified
            if e["featured"]["has_attp"]
        ][:10]

        return CuratedHubResponse(
            context=ctx,
            top3_quick_picks=nearby[:3] if nearby else [RecommendationService._to_recommended_restaurant(e) for e in diversified[:3]],
            nutrition_picks=weather_picks,
            critic_picks=critic_picks,
            budget_picks=budget_picks,
            nearby_picks=nearby,
            weather_picks=weather_picks,
        )

    @staticmethod
    def get_lucky_pick(
        db: Session,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        radius_km: float = DEFAULT_RADIUS_KM,
        user_id: Optional[int] = None,
        temp: Optional[float] = None,
        weather_code: Optional[str] = None,
        humidity: Optional[float] = None,
        precipitation: Optional[float] = None,
        condition: Optional[str] = None,
        weather_label: Optional[int] = None,
        seed: Optional[int] = None,
        exclude_restaurant_id: Optional[int] = None,
        exclude_dish_ids: Optional[Sequence[int]] = None,
    ) -> LuckyPickResponse:
        """Section 3.5.7: pick randomly from top 20 valid dishes by S_dish, avoiding the last 3 dishes."""
        ctx, _, all_valid_dishes = RecommendationService._evaluate_candidates(
            db=db,
            lat=lat,
            lon=lon,
            radius_km=radius_km,
            user_id=user_id,
            temp_override=temp,
            weather_code_override=weather_code,
        )
        if not all_valid_dishes:
            return LuckyPickResponse(
                context=ctx,
                restaurant=None,
                quote="Hiện chưa tìm thấy món ăn phù hợp điều kiện lọc quanh bạn.",
            )

        all_valid_dishes.sort(
            key=lambda e: (-round(e["s_dish"], 6), float(e["dish"].price), int(e["dish"].id or 0))
        )
        top_pool = all_valid_dishes[:LUCKY_TOP_POOL_SIZE]

        recent_excluded = set(int(x) for x in list(exclude_dish_ids or [])[-LUCKY_NO_REPEAT_RECENT:])
        filtered_pool = [
            e for e in top_pool
            if int(e["dish"].id or 0) not in recent_excluded
            and (exclude_restaurant_id is None or int(e["restaurant"].id or 0) != exclude_restaurant_id)
        ]
        pool = filtered_pool if filtered_pool else top_pool
        rng = random.Random(seed) if seed is not None else random.Random()
        picked = rng.choice(pool)

        entry = {
            "restaurant": picked["restaurant"],
            "featured": picked,
            "s_restaurant": picked["s_restaurant"],
            "s_trust": picked["s_trust"],
            "s_dish": picked["s_dish"],
            "distance_km": picked["distance_km"],
            "category_id": int(picked["dish"].category_id) if picked["dish"].category_id is not None else None,
        }
        return LuckyPickResponse(
            context=ctx,
            restaurant=RecommendationService._to_recommended_restaurant(entry),
            quote=f"Gợi ý ngẫu nhiên: {picked['dish'].name} tại {picked['restaurant'].name}!",
        )
