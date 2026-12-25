"""Điều phối luồng gợi ý quán ăn theo ngữ cảnh (thời gian, vị trí, thời tiết, dinh dưỡng)."""
from typing import Optional

from sqlalchemy.orm import Session

from server.app.schemas.recommendation import (
    ContextInfo,
    ContextualRecommendationResponse,
    CuratedHubResponse,
    LuckyPickResponse,
)
from server.app.services.algorithm_config_service import AlgorithmConfigService
from server.app.services.recommendation.context_builder import (
    group_safe_dishes_by_restaurant,
    resolve_user_nutrition_and_safety,
    resolve_weather_and_season_context,
)
from server.app.services.recommendation.curated_hub import (
    build_curated_hub,
    build_lucky_pick,
)
from server.app.services.recommendation.ranking import (
    score_restaurants,
    select_feed_and_hero,
    to_recommended_restaurant,
)
from server.app.services.recommendation.repository import (
    fetch_nearby_dish_rows,
    get_active_context_bundle,
    get_active_context_tags,
    load_user_preferences,
    run_optional_db_query,
)
from server.app.services.recommendation.text_and_allergy import (
    current_vn_datetime,
    get_current_period_info,
)
from server.app.services.recommendation_constants import DISCLAIMER_TEXT
from server.app.services.service_license_service import ServiceLicenseService
from server.app.typedefs.recommendation import ContextualBundleDict

__all__ = [
    "RecommendationService",
    "get_active_context_bundle",
    "get_active_context_tags",
]


class RecommendationService:
    """Điều phối luồng gợi ý cho 3 API: danh sách gợi ý, cụm trang chủ và bốc thăm ngẫu nhiên."""

    @staticmethod
    def get_contextual_recommendations(
        db: Session,
        lat: float,
        lon: float,
        user_id: Optional[int] = None,
        temp: Optional[float] = None,
        weather_code: Optional[str] = None,
        humidity: Optional[float] = None,
        precipitation: Optional[float] = None,
        condition: Optional[str] = None,
        weather_label: Optional[int] = None,
        seed: Optional[int] = None,
    ) -> ContextualRecommendationResponse:
        """API 1: Trả về 1 quán nổi bật và danh sách quán gợi ý theo ngữ cảnh."""
        return RecommendationService._compute_contextual_bundle(
            db=db,
            lat=lat,
            lon=lon,
            user_id=user_id,
            temp=temp,
            weather_code=weather_code,
            humidity=humidity,
            precipitation=precipitation,
            condition=condition,
            weather_label=weather_label,
            seed=seed,
        )["contextual_response"]

    @staticmethod
    def get_curated_hub(
        db: Session,
        lat: float,
        lon: float,
        user_id: Optional[int] = None,
        temp: Optional[float] = None,
        weather_code: Optional[str] = None,
        humidity: Optional[float] = None,
        precipitation: Optional[float] = None,
        condition: Optional[str] = None,
        weather_label: Optional[int] = None,
        seed: Optional[int] = None,
        budget_meal_max: Optional[float] = None,
    ) -> CuratedHubResponse:
        """API 2: Chia kết quả gợi ý thành 4 cụm (Top 3, Calo, Thẩm định, Tiết kiệm)."""
        bundle = RecommendationService._compute_contextual_bundle(
            db=db,
            lat=lat,
            lon=lon,
            user_id=user_id,
            temp=temp,
            weather_code=weather_code,
            humidity=humidity,
            precipitation=precipitation,
            condition=condition,
            weather_label=weather_label,
            seed=seed,
        )
        return build_curated_hub(bundle, seed=seed, budget_meal_max=budget_meal_max)

    @staticmethod
    def get_lucky_pick(
        db: Session,
        lat: float,
        lon: float,
        user_id: Optional[int] = None,
        temp: Optional[float] = None,
        weather_code: Optional[str] = None,
        humidity: Optional[float] = None,
        precipitation: Optional[float] = None,
        condition: Optional[str] = None,
        weather_label: Optional[int] = None,
        seed: Optional[int] = None,
        exclude_restaurant_id: Optional[int] = None,
    ) -> LuckyPickResponse:
        """API 3: Bốc thăm ngẫu nhiên 1 quán từ nhóm quán an toàn đứng đầu (tránh lặp quán vừa bốc)."""
        rec = RecommendationService.get_contextual_recommendations(
            db=db,
            lat=lat,
            lon=lon,
            user_id=user_id,
            temp=temp,
            weather_code=weather_code,
            humidity=humidity,
            precipitation=precipitation,
            condition=condition,
            weather_label=weather_label,
            seed=seed,
        )
        return build_lucky_pick(rec, seed=seed, exclude_restaurant_id=exclude_restaurant_id)

    @staticmethod
    def _compute_contextual_bundle(
        db: Session,
        lat: float,
        lon: float,
        user_id: Optional[int] = None,
        temp: Optional[float] = None,
        weather_code: Optional[str] = None,
        humidity: Optional[float] = None,
        precipitation: Optional[float] = None,
        condition: Optional[str] = None,
        weather_label: Optional[int] = None,
        seed: Optional[int] = None,
    ) -> ContextualBundleDict:
        """Chạy đủ 7 bước gợi ý, dùng chung cho API gợi ý và cụm trang chủ."""
        now_local = current_vn_datetime()
        now_time = now_local.time()
        period_info = get_current_period_info(now_time)

        # Bước 1: Nạp cấu hình thuật toán, thông tin người dùng, calo mục tiêu & danh sách dị ứng
        algo_cfg = AlgorithmConfigService.get_active_config(db)
        user_ctx = resolve_user_nutrition_and_safety(db, user_id, period_info, algo_cfg=algo_cfg)
        # Bước 2: Xác định mùa, nhãn thời tiết (0..14) và các nhóm món / từ khóa hợp thời tiết
        weather_ctx = resolve_weather_and_season_context(
            db, now_local, period_info, temp, weather_code, humidity, precipitation, condition, weather_label
        )
        # Bước 3: Nạp lịch sử món yêu thích & nhóm món người dùng quan tâm
        prefs_ctx = load_user_preferences(db, user_ctx["user"], user_ctx["user_dietary"])

        # Bước 4 (Tầng 1): Lọc cứng trong SQL (bán kính, giờ mở cửa, hết hàng, độ cay, ăn chay, dị ứng)
        rows = fetch_nearby_dish_rows(
            db=db,
            lat=lat,
            lon=lon,
            now_time=now_time,
            is_guest=(user_ctx["user"] is None),
            spicy_max=user_ctx["spicy_max"],
            is_vegetarian=user_ctx["is_vegetarian"],
            is_vegan=user_ctx["is_vegan"],
            expanded_allergies=user_ctx["expanded_allergies"],
            canonical_allergies=user_ctx["canonical_allergies"],
        )

        # Bước 5 (Tầng 2): Rà soát lại dị ứng theo tên món / nguyên liệu và gom món theo quán
        restaurant_dishes_map = group_safe_dishes_by_restaurant(
            rows,
            user_ctx["expanded_allergies"],
            canonical_allergies=user_ctx["canonical_allergies"],
            dynamic_name_terms=user_ctx["db_dynamic_name_terms"],
            allergen_rules=algo_cfg.allergen_rules,
        )
        license_catalog = run_optional_db_query(
            db,
            lambda: ServiceLicenseService.get_catalog_map(db),
            {},
        )
        for entry in restaurant_dishes_map.values():
            info = entry["info"]
            info["license_badges"] = ServiceLicenseService.resolve_badges(
                info.get("service_licenses"),
                license_catalog,
                proof_images=info.get("service_license_images") or {},
            )
        # Bước 6 (Tầng 2): Chấm điểm 5 tiêu chí, nhân hệ số ngân sách, cộng điểm thưởng & uy tín quán
        scored_restaurants = score_restaurants(
            db, restaurant_dishes_map, user_ctx, weather_ctx, prefs_ctx, period_info, algo_cfg=algo_cfg
        )

        # Bước 7 (Tầng 3): Tách trùng danh mục/món, bốc Hero bằng Softmax & chèn quán khám phá mới
        hero_item, remaining_restaurants = select_feed_and_hero(
            scored_restaurants,
            prefs_ctx["explicit_category_ids"],
            prefs_ctx["implicit_category_ids"],
            seed,
        )

        contextual_response = ContextualRecommendationResponse(
            context=ContextInfo(
                meal_period=period_info["name"],
                meal_time_range=period_info["time_range"],
                weather_desc=weather_ctx["weather_desc"],
                weather_label=weather_ctx["weather_label"],
                weather_label_name=weather_ctx["weather_label_name"],
                season_name=weather_ctx["season_name"],
                active_context_tags=weather_ctx["active_context_tags"],
                target_calories_display=user_ctx["target_cal_display"],
                unverified_allergies=user_ctx["unverified_allergies"],
                guest_notice=user_ctx["guest_notice"],
                disclaimer=DISCLAIMER_TEXT,
            ),
            hero_restaurant=to_recommended_restaurant(hero_item) if hero_item else None,
            recommended_restaurants=[to_recommended_restaurant(it) for it in remaining_restaurants],
        )
        return {
            "contextual_response": contextual_response,
            "user": user_ctx["user"],
            "scored_restaurants": scored_restaurants,
            "period_info": period_info,
            "season_name": weather_ctx["season_name"],
            "algo_cfg": algo_cfg,
        }
