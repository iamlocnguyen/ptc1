"""Luồng chính của thuật toán gợi ý quán ăn theo ngữ cảnh (Chương 3.5)."""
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
    """Quy tắc sắp xếp quán (mục 3.5.8): điểm quán giảm -> uy tín giảm -> gần hơn -> id nhỏ hơn."""
    return (
        -round(entry["s_restaurant"], 6),
        -round(entry["s_trust"], 6),
        round(entry["distance_km"], 6),
        int(entry["restaurant"].id or 0),
    )


def _diversify_restaurants(scored: List[dict]) -> List[dict]:
    """Đa dạng hóa danh sách (mục 3.5.8): tránh quá 2 quán liên tiếp có món đại diện cùng danh mục."""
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
    """Triển khai đầy đủ lọc, chấm điểm, xếp hạng, đa dạng hóa và gợi ý nhanh (Chương 3.5)."""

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
        """Chạy Bước 1 (chuẩn bị) -> Bước 2 (lọc) -> Bước 3 (chấm điểm) -> Bước 4 (xếp hạng, đa dạng hóa)."""
        # Bước 1: Chuẩn bị và gom dữ liệu người dùng + hệ thống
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
        user_data = prepared.user_data
        system_data = prepared.system_data

        # Bước 2: Lọc quán đóng cửa, món dị ứng và món sai chế độ ăn bắt buộc
        filtered = filter_system_candidates(prepared)

        # Bước 3: Chấm điểm từng quán và các món hợp lệ
        scored_restaurants: List[dict] = []
        all_valid_dishes: List[dict] = []

        for candidate in filtered.candidates:
            restaurant = candidate.restaurant
            distance_km = candidate.distance_km
            restaurant_id = int(restaurant.id or 0)

            # Bước 3a: Tính điểm khoảng cách và điểm uy tín quán (ATTP + đánh giá Bayesian + tài trợ)
            distance_score = compute_distance_score(distance_km)
            review_count, avg_rating = system_data.review_stats.get(restaurant_id, (0, None))
            has_valid_attp = has_valid_attp_license(restaurant.licenses, today=system_data.today_vn)
            trust_score, adjusted_rating = compute_trust_score(
                has_valid_attp=has_valid_attp,
                visible_review_count=review_count,
                visible_avg_rating=avg_rating,
                admin_rating=float(restaurant.admin_rating) if restaurant.admin_rating is not None else None,
                is_sponsor=bool(restaurant.is_sponsor),
            )

            # Bước 3b: Chấm từng món hợp lệ của quán theo 5 tiêu chí + điều chỉnh ngân sách
            scored_dishes: List[dict] = []
            for dish in candidate.valid_dishes:
                dish_id = int(dish.id or 0)
                dish_dietary_ids = system_data.dish_dietary_ids_map.get(dish_id, set())

                time_score = compute_time_score(
                    system_data.dish_meal_codes.get(dish_id, set()),
                    system_data.meal_code,
                )
                nutrition_score = compute_nutrition_score(
                    dish.calories,
                    user_data.target_calories,
                    user_data.target_goal,
                )
                category_score = (
                    user_data.cat_scores.get(int(dish.category_id), CATEGORY_SCORE_DEFAULT)
                    if dish.category_id is not None
                    else CATEGORY_SCORE_DEFAULT
                )
                personal_score = compute_personal_score(
                    category_score=category_score,
                    is_favourite_dish=dish_id in user_data.fav_dish_ids,
                    is_favourite_restaurant=restaurant_id in user_data.fav_rest_ids,
                    matches_non_strict_dietary=bool(user_data.non_strict_dietary_ids & dish_dietary_ids),
                    viewed_within_7_days=(
                        dish_id in user_data.recent_dish_ids or restaurant_id in user_data.recent_rest_ids
                    ),
                )
                weather_score = compute_weather_score(
                    dish_category_id=int(dish.category_id) if dish.category_id is not None else None,
                    dish_tag_ids=system_data.dish_tag_ids_map.get(dish_id, set()),
                    rule_category_ids=system_data.rule_category_ids,
                    rule_tag_ids=system_data.rule_tag_ids,
                )
                budget_adjustment = compute_budget_adjustment(float(dish.price), user_data.budget_range)

                dish_score = compute_dish_score(
                    s_time=time_score,
                    s_nutrition=nutrition_score,
                    s_distance=distance_score,
                    s_personal=personal_score,
                    s_weather=weather_score,
                    weights=user_data.weights,
                    b_budget=budget_adjustment,
                )

                # Chọn tối đa 2 lý do gợi ý nổi bật và tính điểm quán (0.85 * món + 0.15 * uy tín)
                criteria_scores = {
                    "time": time_score,
                    "nutrition": nutrition_score,
                    "distance": distance_score,
                    "personal": personal_score,
                    "weather": weather_score,
                }
                reasons = build_recommendation_reasons(
                    criteria_scores,
                    user_data.weights,
                    user_data.has_body_profile,
                )
                dish_result = {
                    "dish": dish,
                    "restaurant": restaurant,
                    "distance_km": distance_km,
                    "s_dish": dish_score,
                    "s_trust": trust_score,
                    "s_weather": weather_score,
                    "s_restaurant": compute_restaurant_score(dish_score, trust_score),
                    "r_adj": adjusted_rating,
                    "has_attp": has_valid_attp,
                    "reasons": reasons,
                }
                scored_dishes.append(dish_result)
                all_valid_dishes.append(dish_result)

            # Bước 3c: Chọn món đại diện cho quán (điểm món cao nhất -> giá thấp hơn -> id nhỏ hơn)
            scored_dishes.sort(
                key=lambda item: (-round(item["s_dish"], 6), float(item["dish"].price), int(item["dish"].id or 0))
            )
            best_dish = scored_dishes[0]
            scored_restaurants.append(
                {
                    "restaurant": restaurant,
                    "featured": best_dish,
                    "s_restaurant": best_dish["s_restaurant"],
                    "s_trust": trust_score,
                    "s_dish": best_dish["s_dish"],
                    "distance_km": distance_km,
                    "category_id": int(best_dish["dish"].category_id) if best_dish["dish"].category_id is not None else None,
                    "valid_dishes": scored_dishes,
                }
            )

        # Bước 4: Sắp xếp quán theo điểm rồi đa dạng hóa (tránh quá 2 quán liên tiếp cùng danh mục)
        scored_restaurants.sort(key=_restaurant_sort_key)
        diversified_restaurants = _diversify_restaurants(scored_restaurants)

        # Bước 5: Tạo thông báo ngữ cảnh và cảnh báo (chưa lọc dị ứng, vị trí mặc định, ngoài 5 km)
        guest_notice = None
        if user_data.user is None or not user_data.allergy_filtered:
            guest_notice = "Kết quả chưa được lọc dị ứng. Đăng nhập và khai báo dị ứng để được lọc an toàn hơn."
        if user_data.using_default_location:
            default_location_msg = "Đang sử dụng vị trí tham chiếu mặc định (Giảng đường Nguyễn Đăng, Học viện Nông nghiệp Việt Nam)."
            guest_notice = f"{guest_notice} {default_location_msg}" if guest_notice else default_location_msg
        if system_data.out_of_service_area:
            out_of_area_msg = "Khu vực hiện tại chưa được hỗ trợ (không có quán trong bán kính 5 km). Bạn có thể xem gợi ý quanh vị trí mặc định."
            guest_notice = f"{guest_notice} {out_of_area_msg}" if guest_notice else out_of_area_msg

        context_info = ContextInfo(
            meal_period=system_data.meal_name,
            meal_time_range=system_data.meal_range,
            weather_desc=f"{system_data.weather_label_name} ({round(system_data.temperature, 1)}°C)",
            weather_label=system_data.weather_label_id,
            weather_label_code=system_data.weather_label_code,
            weather_label_name=system_data.weather_label_name,
            active_context_tags=system_data.active_rule_names,
            target_calories_display=f"~{int(round(user_data.target_calories))} kcal",
            unverified_allergies=[],
            allergy_filtered=user_data.allergy_filtered,
            using_default_location=user_data.using_default_location,
            out_of_service_area=system_data.out_of_service_area,
            guest_notice=guest_notice,
            disclaimer=DISCLAIMER_TEXT,
        )
        return context_info, diversified_restaurants, all_valid_dishes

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
        """Trả về danh sách quán gợi ý đã đa dạng hóa và phân trang (mục 3.5.8)."""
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
        """Trả về 3 cụm gợi ý nhanh: 'Gần bạn', 'Vừa túi tiền', 'Hợp thời tiết' (mục 3.5.7)."""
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
        """Chọn ngẫu nhiên 1 món trong top 20 món điểm cao nhất, tránh lặp 3 món gần nhất (mục 3.5.7)."""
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
