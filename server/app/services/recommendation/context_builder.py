"""Chuẩn bị thông tin người dùng, thời tiết/mùa và lọc dị ứng bổ sung."""
from datetime import datetime
from typing import Dict, List, Mapping, Optional, Sequence, Set

from sqlalchemy.orm import Session

from server.app.services.weather.encoder import (
    get_weather_label_name,
    normalize_to_db_condition,
    predict_weather_label,
)
from server.app.services.weather.food_rules import (
    classify_food_categories,
    describe_weather_context,
)
from server.app.models.user import User
from server.app.services.recommendation.repository import (
    get_active_context_bundle,
    load_active_ingredient_allergens,
    load_weather_category_ids,
    load_weather_label_by_code,
    run_optional_db_query,
)
from server.app.services.recommendation.scorers import get_season_affinity_categories
from server.app.services.recommendation.text_and_allergy import (
    calculate_tdee,
    clean_range_float,
    clean_weather_label,
    compile_allergen_name_matchers,
    compute_overall_rating,
    expand_allergies_with_rules,
    format_distance,
    is_valid_profile,
    normalize_text,
)
from server.app.services.recommendation.constants import (
    DEFAULT_ALLERGEN_RULES,
    LEGACY_WEATHER_SNAPSHOTS,
    SPICY_TOLERANCE_MAP,
)
from server.app.repositories.season_repository import SeasonRepository
from server.app.services.catalog.season_service import SeasonService
from server.app.typedefs.common import AllergenRuleInput
from server.app.typedefs.recommendation import (
    AlgoConfigLike,
    MealPeriodInfoDict,
    NearbyDishRowProtocol,
    RestaurantDishGroupDict,
    UserNutritionContextDict,
    WeatherContextDict,
)


def resolve_user_nutrition_and_safety(
    db: Session,
    user_id: Optional[int],
    period_info: MealPeriodInfoDict,
    algo_cfg: Optional[AlgoConfigLike] = None,
) -> UserNutritionContextDict:
    """Bước 1: Nạp hồ sơ người dùng, xử lý dị ứng động từ `algorithm_configs` + `ingredients` và tính Calo."""
    user: Optional[User] = None
    if isinstance(user_id, int) and not isinstance(user_id, bool) and 1 <= user_id <= 2_147_483_647:
        user = run_optional_db_query(db, lambda: db.get(User, user_id), None)
    guest_notice = (
        None
        if user
        else "Đăng nhập và cập nhật hồ sơ sức khỏe để nhận gợi ý chính xác theo thể trạng & tự động lọc dị ứng."
    )

    raw_allergies = (user.allergies if user else []) or []
    rules_list: Sequence[AllergenRuleInput] = (
        algo_cfg.allergen_rules if algo_cfg is not None else DEFAULT_ALLERGEN_RULES
    )
    expanded_allergies, canonical_allergies, unverified_allergies = expand_allergies_with_rules(
        raw_allergies, rules_list
    )
    rules_with_kw: Set[str] = set()
    for r in rules_list:
        if isinstance(r, Mapping):
            r_name = normalize_text(str(r.get("name") or "")).casefold()
            r_kw = r.get("name_keywords")
        else:
            r_name = normalize_text(r.name).casefold()
            r_kw = r.name_keywords
        if r_name and r_kw:
            rules_with_kw.add(r_name)

    # Đọc bảng `ingredients` để tự động nhận diện dị ứng/nguyên liệu mới mà không cần sửa code
    db_dynamic_name_terms: List[str] = []
    if raw_allergies:
        try:
            ing_rows = load_active_ingredient_allergens(db)
            db_ing_groups = {
                normalize_text(g).casefold()
                for _, g in ing_rows
                if g and normalize_text(g)
            }
            db_ing_names = {
                normalize_text(n).casefold()
                for n, _ in ing_rows
                if n and normalize_text(n)
            }
            if unverified_allergies:
                unverified_allergies = [
                    u for u in unverified_allergies
                    if normalize_text(u).casefold() not in db_ing_groups
                    and not any(normalize_text(u).casefold() in nm for nm in db_ing_names)
                ]

            canon_cf = {normalize_text(c).casefold() for c in canonical_allergies}
            # Bỏ qua từ ngắn < 2 ký tự và từ "sữa" vì dễ khớp nhầm với "sữa đậu nành"
            seen_terms: Set[str] = set()
            for c in canonical_allergies:
                c_cf = normalize_text(c).casefold()
                if c_cf not in rules_with_kw and len(c_cf) >= 2 and c_cf != "sữa" and c_cf not in seen_terms:
                    seen_terms.add(c_cf)
                    db_dynamic_name_terms.append(c)
            for ing_name, ing_group in ing_rows:
                if not ing_name or not ing_group:
                    continue
                grp_cf = normalize_text(ing_group).casefold()
                nm_clean = normalize_text(ing_name)
                nm_cf = nm_clean.casefold()
                if grp_cf in canon_cf and len(nm_cf) >= 2 and nm_cf != "sữa" and nm_cf not in seen_terms:
                    seen_terms.add(nm_cf)
                    db_dynamic_name_terms.append(nm_clean)
        except Exception:
            pass

    spicy_max = (
        SPICY_TOLERANCE_MAP.get(normalize_text(user.spicy_tolerance).casefold(), 3)
        if (user and user.spicy_tolerance)
        else None
    )

    user_dietary = [normalize_text(p).casefold() for p in (user.dietary_preferences if user else []) or []]
    is_vegan = any(p in ("vegan", "thuần chay") for p in user_dietary)
    is_vegetarian = is_vegan or any(p in ("vegetarian", "ăn chay", "chay") for p in user_dietary)

    # Nếu thiếu hồ sơ hoặc là khách vãng lai thì giữ mục tiêu mặc định và dùng calo chuẩn của bữa ăn
    effective_goal = "maintain"
    target_meal_cal = float(period_info["fallback_cal"])

    if is_valid_profile(user):
        assert user is not None and user.weight_kg is not None and user.height_cm is not None
        bmi = user.weight_kg / ((user.height_cm / 100.0) ** 2)
        goal_raw = normalize_text(user.target_goal).casefold()
        effective_goal = goal_raw if goal_raw in ("maintain", "lose_weight", "gain_muscle", "eat_healthy") else "maintain"

        # Bảo vệ người gầy (BMI < 18.5): không cho phép giảm thêm calo dù người dùng chọn giảm cân
        if bmi < 18.5 and effective_goal == "lose_weight":
            effective_goal = "maintain"

        tdee = calculate_tdee(user)
        if effective_goal == "lose_weight":
            tdee *= 0.85
        elif effective_goal == "gain_muscle":
            tdee *= 1.10
        target_meal_cal = tdee * period_info["ratio"]

    target_min_display = int(round(target_meal_cal * 0.85))
    target_max_display = int(round(target_meal_cal * 1.15))
    goal_text = f" ({user.activity_level})" if user and user.activity_level else ""

    return {
        "user": user,
        "guest_notice": guest_notice,
        "expanded_allergies": expanded_allergies,
        "canonical_allergies": canonical_allergies,
        "db_dynamic_name_terms": db_dynamic_name_terms,
        "unverified_allergies": unverified_allergies,
        "spicy_max": spicy_max,
        "is_vegetarian": is_vegetarian,
        "is_vegan": is_vegan,
        "user_dietary": user_dietary,
        "effective_goal": effective_goal,
        "target_meal_cal": target_meal_cal,
        "target_cal_display": f"{target_min_display} - {target_max_display} kcal{goal_text}",
    }


def resolve_weather_and_season_context(
    db: Session,
    now_local: datetime,
    period_info: MealPeriodInfoDict,
    temp: Optional[float],
    weather_code: Optional[str],
    humidity: Optional[float],
    precipitation: Optional[float],
    condition: Optional[str],
    weather_label: Optional[int],
) -> WeatherContextDict:
    """Bước 2: Xác định mùa hiện tại, nhãn thời tiết (0..14), danh mục hợp thời tiết & thẻ context_rules."""
    temp = clean_range_float(temp, -10.0, 50.0)
    humidity = clean_range_float(humidity, 0.0, 100.0)
    precipitation = clean_range_float(precipitation, 0.0, 500.0)

    current_season = None
    try:
        current_season = SeasonService(SeasonRepository(db)).get_season_by_date(
            now_local.month, now_local.day
        )
    except Exception:
        current_season = None
    season_name = current_season.name if current_season else None
    season_code = (current_season.code or "").strip().lower() if current_season else ""
    season_category_ids = get_season_affinity_categories(season_code)

    # Fallback về bộ giá trị mẫu cũ nếu chỉ truyền `weather_code` (hot/cold/rainy/mild)
    code_norm = weather_code.strip().casefold() if isinstance(weather_code, str) else ""
    snap = LEGACY_WEATHER_SNAPSHOTS.get(code_norm, {})

    eff_temp = temp if temp is not None else snap.get("temp")
    eff_humidity = humidity if humidity is not None else snap.get("humidity")
    eff_precip = precipitation if precipitation is not None else snap.get("precipitation", 0.0)
    eff_cond = condition if (isinstance(condition, str) and condition.strip()) else snap.get("condition")

    effective_weather_label: Optional[int] = clean_weather_label(weather_label)
    if effective_weather_label is None and code_norm:
        effective_weather_label = load_weather_label_by_code(db, code_norm)

    if effective_weather_label is None:
        db_cond = normalize_to_db_condition(condition=eff_cond, precipitation=eff_precip)
        try:
            predicted_lbl = predict_weather_label(
                temperature=eff_temp if eff_temp is not None else 24.0,
                humidity=eff_humidity if eff_humidity is not None else 70.0,
                precipitation=eff_precip,
                condition=db_cond,
                season=season_code or None,
                hour=now_local.hour,
            )
            effective_weather_label = clean_weather_label(predicted_lbl)
        except Exception:
            effective_weather_label = None
        if effective_weather_label is None:
            effective_weather_label = 10  # warm_pleasant fallback an toàn trong miền 0..14

    # Ưu tiên tuyệt đối cấu hình từ DB (`category_weather_labels`); chỉ fallback Rule Engine khi DB chưa có dữ liệu
    db_weather_cats = load_weather_category_ids(db, effective_weather_label)
    if db_weather_cats is not None:
        weather_category_ids = db_weather_cats
    else:
        weather_category_ids = set(
            classify_food_categories(
                temperature=eff_temp if eff_temp is not None else 24.0,
                hour=now_local.hour,
                precipitation=eff_precip,
                condition=eff_cond,
                season=season_code or None,
                humidity=eff_humidity,
            )
        )

    active_context_tags, _ = get_active_context_bundle(
        db=db,
        temp=eff_temp,
        period_name=period_info.get("name", ""),
        weather_condition=eff_cond,
    )

    return {
        "current_season_id": current_season.id if current_season else None,
        "season_name": season_name,
        "season_category_ids": season_category_ids,
        "weather_label": effective_weather_label,
        "weather_label_name": get_weather_label_name(effective_weather_label),
        "weather_category_ids": weather_category_ids,
        "weather_desc": describe_weather_context(
            temperature=eff_temp,
            humidity=eff_humidity,
            precipitation=eff_precip,
            condition=eff_cond,
        ),
        "active_context_tags": active_context_tags,
    }


def group_safe_dishes_by_restaurant(
    rows: Sequence[NearbyDishRowProtocol],
    expanded_allergies: List[str],
    canonical_allergies: Optional[List[str]] = None,
    dynamic_name_terms: Optional[List[str]] = None,
    allergen_rules: Optional[Sequence[AllergenRuleInput]] = None,
) -> Dict[int, RestaurantDishGroupDict]:
    """Bước 5: Rà soát lại dị ứng theo từ khóa tên món, nguyên liệu và nhóm dị ứng."""
    name_matchers = compile_allergen_name_matchers(
        expanded_allergies=expanded_allergies,
        allergen_rules=allergen_rules,
        dynamic_name_terms=dynamic_name_terms,
    )
    allergies_lower = [a.lower() for a in expanded_allergies]
    canon_lower = [normalize_text(a).lower() for a in (canonical_allergies or []) if normalize_text(a)]

    restaurant_dishes_map: Dict[int, RestaurantDishGroupDict] = {}
    for row in rows:
        dish_name = row.dish_name or ""
        is_unsafe_name = False
        for pos_re, exc_re in name_matchers:
            target_name = exc_re.sub(" ", dish_name) if exc_re is not None else dish_name
            if pos_re.search(target_name):
                is_unsafe_name = True
                break
        if is_unsafe_name:
            continue

        dish_ings = getattr(row, "dish_ingredients", []) or []
        if any(
            alg in ing.lower() or ing.lower() in alg
            for ing in dish_ings
            for alg in allergies_lower
        ):
            continue

        dish_ing_allergens = getattr(row, "dish_ingredient_allergens", []) or []
        if canon_lower and any(
            ca == normalize_text(ig).lower()
            for ig in dish_ing_allergens
            for ca in canon_lower
        ):
            continue

        r_id = row.id
        if r_id not in restaurant_dishes_map:
            admin_rating_val = getattr(row, "admin_rating", None)
            rating_val = getattr(row, "rating", None)
            overall_rating_val = compute_overall_rating(admin_rating_val, rating_val)
            restaurant_dishes_map[r_id] = {
                "info": {
                    "id": row.id,
                    "name": row.name,
                    "address": row.address,
                    "phone": row.phone,
                    "latitude": row.latitude,
                    "longitude": row.longitude,
                    "open_time": row.open_time,
                    "close_time": row.close_time,
                    "is_sponsor": row.is_sponsor,
                    "rating": overall_rating_val,
                    "overall_rating": overall_rating_val,
                    "admin_rating": admin_rating_val,
                    "service_licenses": row.service_licenses or [],
                    "service_license_images": getattr(row, "service_license_images", None) or {},
                    "distance_km": float(row.distance_km),
                    "distance_display": format_distance(float(row.distance_km)),
                    "image_url": getattr(row, "image_url", None),
                },
                "dishes": [],
            }

        restaurant_dishes_map[r_id]["dishes"].append({
            "id": row.dish_id,
            "name": row.dish_name,
            "price": float(row.dish_price),
            "calories": row.dish_calories,
            "spicy_level": row.dish_spicy_level,
            "allergens": row.dish_allergens or [],
            "dietary_tags": row.dish_dietary_tags or [],
            "tags": getattr(row, "dish_tags", []) or [],
            "meal_types": row.dish_meal_types or [],
            "category_id": row.dish_category_id,
            "image_url": row.dish_image_url,
            "best_seller": bool(getattr(row, "dish_best_seller", False)),
        })

    return restaurant_dishes_map
