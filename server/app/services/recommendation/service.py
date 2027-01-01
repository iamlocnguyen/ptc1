"""Chapter 3.5 contextual restaurant recommendation engine, quick clusters, and random dish picker."""
from datetime import date, datetime, time, timedelta, timezone
import random
from typing import Dict, List, Optional, Sequence, Set, Tuple

from sqlalchemy.orm import Session

from server.app.cores.recommendation_config import (
    BUDGET_CEILINGS_VND,
    CATEGORY_SCORE_DEFAULT,
    DEFAULT_LOCATION_LAT,
    DEFAULT_LOCATION_LON,
    DEFAULT_QUICK_BUDGET_VND,
    DEFAULT_RADIUS_KM,
    DEFAULT_RECOMMENDATION_PAGE_SIZE,
    LUCKY_NO_REPEAT_RECENT,
    LUCKY_TOP_POOL_SIZE,
    MAX_RADIUS_KM,
    MEAL_TYPE_SPECS,
    MIN_RADIUS_KM,
    WEIGHTS_COLD_START,
    WEIGHTS_PERSONALIZED,
)
from server.app.cores.url_validation import public_restaurant_image
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant, has_valid_attp_license
from server.app.models.season import Season
from server.app.models.user import User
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
from server.app.services.recommendation.scorers import (
    build_recommendation_reasons,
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
from server.app.services.weather.service import WeatherService

VN_TZ = timezone(timedelta(hours=7))

DISCLAIMER_TEXT = (
    "Thông tin dị ứng và thành phần dinh dưỡng chỉ mang tính tham khảo. "
    "Vui lòng xác nhận trực tiếp với quán trước khi dùng bữa nếu bạn có tiền sử dị ứng."
)
UNVERIFIED_ALLERGEN_WARNING = "Món chưa được xác minh nguyên liệu dị ứng — vui lòng hỏi trực tiếp quán."


def _format_distance(distance_km: float) -> str:
    if distance_km < 1.0:
        return f"{int(round(distance_km * 1000))} m"
    return f"{distance_km:.1f} km"


def _resolve_meal_period(now_vn: datetime) -> Tuple[str, str, str, float, bool]:
    """Return `(code, name, range_str, cal_ratio, is_main_meal)` for `now_vn` (Asia/Ho_Chi_Minh)."""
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


def _is_restaurant_open(open_time: Optional[time], close_time: Optional[time], now_t: time) -> bool:
    """Section 3.5.2 & 3.5.8: missing hours = keep; equal hours = 24h; close < open = overnight."""
    if open_time is None or close_time is None:
        return True
    if open_time == close_time:
        return True
    if close_time < open_time:
        return now_t >= open_time or now_t < close_time
    return open_time <= now_t < close_time


def _resolve_current_season(repo: RecommendationRepository, month: int) -> Optional[Season]:
    """Section 3.5.8: match month against `seasons` handling winter wrap-around (11..1)."""
    for s in repo.list_seasons():
        if s.code == "ALL_YEAR" or s.start_month is None or s.end_month is None:
            continue
        if s.start_month <= s.end_month:
            if s.start_month <= month <= s.end_month:
                return s
        else:
            if month >= s.start_month or month <= s.end_month:
                return s
    return None


def _match_highest_priority_context_rule(
    repo: RecommendationRepository,
    weather_label_id: Optional[int],
    meal_type_id: Optional[int],
    temperature: Optional[float],
) -> Tuple[Set[int], Set[int], List[str]]:
    """Section 3.5.8: pick the single highest-priority active rule whose declared conditions all match."""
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
        """Run Steps 1..5 filtering and Chapter 3.5 dish & restaurant scoring.

        Returns:
            `(context_info, diversified_restaurants, all_valid_dish_entries)`
        """
        using_default_location = lat is None or lon is None
        eff_lat = float(lat) if lat is not None else DEFAULT_LOCATION_LAT
        eff_lon = float(lon) if lon is not None else DEFAULT_LOCATION_LON
        eff_radius_km = max(MIN_RADIUS_KM, min(MAX_RADIUS_KM, float(radius_km)))

        ref_utc = now_utc or datetime.now(timezone.utc)
        now_vn = ref_utc.astimezone(VN_TZ)
        today_vn = now_vn.date()

        repo = RecommendationRepository(db)
        meal_code, meal_name, meal_range, meal_ratio, is_main_meal = _resolve_meal_period(now_vn)
        meal_type_row = repo.find_meal_type_by_code(meal_code)
        meal_type_id = int(meal_type_row.id) if meal_type_row and meal_type_row.id is not None else None

        current_season = _resolve_current_season(repo, now_vn.month)
        current_season_id = int(current_season.id) if current_season and current_season.id is not None else None
        season_name = current_season.name if current_season else None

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

        rule_cat_ids, rule_tag_ids, active_rule_names = _match_highest_priority_context_rule(
            repo, wl_id, meal_type_id, eff_temp
        )

        # User profile & preferences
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
            user_allergen_ids = uctx["user_allergen_ids"]  # type: ignore[assignment]
            user_allergy_ing_ids = uctx["user_allergy_ing_ids"]  # type: ignore[assignment]
            strict_dietary_ids = uctx["strict_dietary_ids"]  # type: ignore[assignment]
            non_strict_dietary_ids = uctx["non_strict_dietary_ids"]  # type: ignore[assignment]
            fav_dish_ids = uctx["fav_dish_ids"]  # type: ignore[assignment]
            fav_rest_ids = uctx["fav_rest_ids"]  # type: ignore[assignment]
            cat_scores = uctx["cat_scores"]  # type: ignore[assignment]
            recent_dish_ids = uctx["recent_dish_ids"]  # type: ignore[assignment]
            recent_rest_ids = uctx["recent_rest_ids"]  # type: ignore[assignment]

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

        weights = WEIGHTS_PERSONALIZED if has_personal_data else WEIGHTS_COLD_START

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

        # Step 1: PostGIS spatial filter within radius R (1..5 km)
        rest_rows = repo.list_active_restaurants_within(eff_lat, eff_lon, eff_radius_km)

        out_of_service_area = False
        if not rest_rows:
            out_of_service_area = not repo.has_active_restaurant_within(eff_lat, eff_lon, MAX_RADIUS_KM)

        # Step 2: Filter out closed restaurants (Asia/Ho_Chi_Minh)
        open_restaurants: List[Tuple[Restaurant, float]] = [
            (r, float(dm) / 1000.0)
            for r, dm in rest_rows
            if _is_restaurant_open(r.open_time, r.close_time, now_vn.time())
        ]
        rest_ids = [int(r.id) for r, _ in open_restaurants if r.id is not None]

        # Batch load dishes, meal types, tags, dietary types, ingredients, seasons, allergens, visible reviews
        fmaps = repo.load_dish_feature_maps(rest_ids)
        dishes_by_rest: Dict[int, List[Dish]] = fmaps["dishes_by_rest"]  # type: ignore[assignment]
        dish_meal_codes: Dict[int, Set[str]] = fmaps["dish_meal_codes"]  # type: ignore[assignment]
        dish_tag_ids_map: Dict[int, Set[int]] = fmaps["dish_tag_ids_map"]  # type: ignore[assignment]
        dish_dietary_ids_map: Dict[int, Set[int]] = fmaps["dish_dietary_ids_map"]  # type: ignore[assignment]
        dish_ing_ids_map: Dict[int, Set[int]] = fmaps["dish_ing_ids_map"]  # type: ignore[assignment]
        dish_main_ing_ids_map: Dict[int, Set[int]] = fmaps["dish_main_ing_ids_map"]  # type: ignore[assignment]
        ing_allergen_ids_map: Dict[int, Set[int]] = fmaps["ing_allergen_ids_map"]  # type: ignore[assignment]
        ing_season_ids_map: Dict[int, Set[int]] = fmaps["ing_season_ids_map"]  # type: ignore[assignment]
        review_stats: Dict[int, Tuple[int, Optional[float]]] = fmaps["review_stats"]  # type: ignore[assignment]

        # Steps 3..5: Filter dishes (allergies + strict dietary) and score
        scored_restaurants: List[dict] = []
        all_valid_dishes: List[dict] = []

        for rest, dist_km in open_restaurants:
            rid = int(rest.id or 0)
            cand_dishes = dishes_by_rest.get(rid, [])
            if not cand_dishes:
                continue

            s_dist = compute_distance_score(dist_km)
            vis_cnt, vis_avg = review_stats.get(rid, (0, None))
            has_attp = has_valid_attp_license(rest.licenses, today=today_vn)
            s_trust, r_adj = compute_trust_score(
                has_valid_attp=has_attp,
                visible_review_count=vis_cnt,
                visible_avg_rating=vis_avg,
                admin_rating=float(rest.admin_rating) if rest.admin_rating is not None else None,
                is_sponsor=bool(rest.is_sponsor),
            )

            valid_dish_evals: List[dict] = []
            for d in cand_dishes:
                did = int(d.id or 0)
                d_ings = dish_ing_ids_map.get(did, set())

                # Step 3: Allergy exclusion (both specific ingredients & allergen groups)
                if user_allergy_ing_ids and (d_ings & user_allergy_ing_ids):
                    continue
                if user_allergen_ids:
                    dish_allergens: Set[int] = set()
                    for iid in d_ings:
                        dish_allergens.update(ing_allergen_ids_map.get(iid, set()))
                    if dish_allergens & user_allergen_ids:
                        continue

                # Step 4: Strict dietary exclusion (dish must match ALL user strict dietary types)
                d_dietary = dish_dietary_ids_map.get(did, set())
                if strict_dietary_ids and not strict_dietary_ids.issubset(d_dietary):
                    continue

                s_time = compute_time_score(dish_meal_codes.get(did, set()), meal_code)
                s_nutr = compute_nutrition_score(d.calories, target_cal, user.target_goal if user else None)
                cat_score = cat_scores.get(int(d.category_id), CATEGORY_SCORE_DEFAULT) if d.category_id is not None else CATEGORY_SCORE_DEFAULT
                s_pers = compute_personal_score(
                    category_score=cat_score,
                    is_favourite_dish=did in fav_dish_ids,
                    is_favourite_restaurant=rid in fav_rest_ids,
                    matches_non_strict_dietary=bool(non_strict_dietary_ids & d_dietary),
                    viewed_within_7_days=(did in recent_dish_ids or rid in recent_rest_ids),
                )
                s_weath = compute_weather_score(
                    dish_category_id=int(d.category_id) if d.category_id is not None else None,
                    dish_tag_ids=dish_tag_ids_map.get(did, set()),
                    rule_category_ids=rule_cat_ids,
                    rule_tag_ids=rule_tag_ids,
                )

                b_budget = compute_budget_adjustment(float(d.price), user.budget_range if user else None)
                has_in_season_main = False
                if current_season_id is not None:
                    for main_iid in dish_main_ing_ids_map.get(did, set()):
                        if current_season_id in ing_season_ids_map.get(main_iid, set()):
                            has_in_season_main = True
                            break
                b_season = compute_season_bonus(has_in_season_main)

                s_dish = compute_dish_score(
                    s_time=s_time,
                    s_nutrition=s_nutr,
                    s_distance=s_dist,
                    s_personal=s_pers,
                    s_weather=s_weath,
                    weights=weights,
                    b_budget=b_budget,
                    b_season=b_season,
                )

                criteria_scores = {
                    "time": s_time,
                    "nutrition": s_nutr,
                    "distance": s_dist,
                    "personal": s_pers,
                    "weather": s_weath,
                }
                reasons = build_recommendation_reasons(criteria_scores, weights, has_body_profile)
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
                    "has_in_season_main": has_in_season_main,
                }
                valid_dish_evals.append(eval_entry)
                all_valid_dishes.append(eval_entry)

            if not valid_dish_evals:
                continue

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
        scored_restaurants.sort(
            key=lambda x: (
                -round(x["s_restaurant"], 6),
                -round(x["s_trust"], 6),
                round(x["distance_km"], 6),
                int(x["restaurant"].id or 0),
            )
        )
        diversified = _diversify_restaurants(scored_restaurants)

        allergy_filtered = bool(user_allergen_ids or user_allergy_ing_ids)
        guest_notice = None
        if user is None or not allergy_filtered:
            guest_notice = "Kết quả chưa được lọc dị ứng. Đăng nhập và khai báo dị ứng để được lọc an toàn hơn."
        if using_default_location:
            loc_msg = "Đang sử dụng vị trí tham chiếu mặc định (Giảng đường Nguyễn Đăng, Học viện Nông nghiệp Việt Nam)."
            guest_notice = f"{guest_notice} {loc_msg}" if guest_notice else loc_msg
        if out_of_service_area:
            area_msg = "Khu vực hiện tại chưa được hỗ trợ (không có quán trong bán kính 5 km). Bạn có thể xem gợi ý quanh vị trí mặc định."
            guest_notice = f"{guest_notice} {area_msg}" if guest_notice else area_msg

        context_info = ContextInfo(
            meal_period=meal_name,
            meal_time_range=meal_range,
            weather_desc=f"{wl_name} ({round(eff_temp, 1)}°C)",
            weather_label=wl_id,
            weather_label_code=wl_code,
            weather_label_name=wl_name,
            season_name=season_name,
            active_context_tags=active_rule_names,
            target_calories_display=f"~{int(round(target_cal))} kcal",
            unverified_allergies=[],
            allergy_filtered=allergy_filtered,
            using_default_location=using_default_location,
            out_of_service_area=out_of_service_area,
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
        if feat["has_in_season_main"]:
            badges.append("Đúng mùa")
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

        budget_picks: List[RecommendedRestaurant] = []
        for e in diversified:
            matching_dishes = [
                dv for dv in e["valid_dishes"]
                if budget_cap is None or float(dv["dish"].price) <= budget_cap
            ]
            if matching_dishes:
                copy_e = {**e, "featured": matching_dishes[0], "s_dish": matching_dishes[0]["s_dish"]}
                budget_picks.append(RecommendationService._to_recommended_restaurant(copy_e))
        budget_picks = budget_picks[:10]

        # Cluster 3: "Hợp thời tiết" (S_weather >= 75)
        weather_picks: List[RecommendedRestaurant] = []
        for e in diversified:
            w_dishes = [dv for dv in e["valid_dishes"] if dv["s_weather"] >= 75.0]
            if w_dishes:
                copy_e = {**e, "featured": w_dishes[0], "s_dish": w_dishes[0]["s_dish"]}
                weather_picks.append(RecommendationService._to_recommended_restaurant(copy_e))
        weather_picks = weather_picks[:10]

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
