"""Truy vấn cơ sở dữ liệu (SQL/ORM/PostGIS) cho pipeline gợi ý CARS."""
from collections import defaultdict
from contextlib import nullcontext
from datetime import time
import math
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple, TypeVar, cast

from sqlalchemy import TextClause, and_, select, text
from sqlalchemy.orm import Session, joinedload

from server.app.models.category import Category
from server.app.models.context_rule import ContextRule
from server.app.models.favourite_dish import FavouriteDish
from server.app.models.ingredient import DishIngredient, Ingredient
from server.app.models.opinion import Opinion
from server.app.models.user import User
from server.app.models.user_history import UserHistory
from server.app.models.weather import Weather
from server.app.models.weather_label import CategoryWeatherLabel
from server.app.services.recommendation.text_and_allergy import (
    clean_weather_label,
    matches_weather_condition,
    normalize_text,
)
from server.app.typedefs.recommendation import (
    DishSafetyFilterParamsDict,
    NearbyDishRowProtocol,
    UserPreferencesContextDict,
)

_T = TypeVar("_T")


def run_optional_db_query(db: Session, fn: Callable[[], _T], default: _T) -> _T:
    """Thực thi truy vấn DB phụ trợ trong savepoint an toàn để lỗi không làm gãy transaction ngoài."""
    try:
        ctx = db.begin_nested() if hasattr(db, "begin_nested") else nullcontext()
        with ctx:
            return fn()
    except Exception:
        return default


def get_active_context_bundle(
    db: Session,
    temp: Optional[float],
    period_name: str,
    weather_condition: Optional[str] = None,
) -> Tuple[List[str], List[str]]:
    """Chọn luật phù hợp nhất trong `context_rules`, trả về `(suggested_tags, suggested_categories_raw)`."""
    try:
        t = float(temp) if (temp is not None and not isinstance(temp, bool) and math.isfinite(float(temp))) else 24.0
        ctx = db.begin_nested() if hasattr(db, "begin_nested") else nullcontext()
        with ctx:
            rules = db.execute(
                select(ContextRule).options(joinedload(ContextRule.meal_type_ref)).where(ContextRule.is_active == True)
            ).scalars().all()
        temp_rules = [r for r in rules if r.min_temp <= t <= r.max_temp]
        if not temp_rules:
            return [], []

        p_lower = normalize_text(period_name).lower()
        meal_core = p_lower.replace("bữa ", "").strip()
        cond_str = weather_condition.strip() if isinstance(weather_condition, str) else ""

        scored_rules: List[Tuple[int, ContextRule]] = []
        for r in temp_rules:
            score = 0
            r_meal = normalize_text(r.meal_period).lower()
            if p_lower and (p_lower in r_meal or "cả ngày" in r_meal or (meal_core and meal_core in r_meal)):
                score += 2
            if cond_str and matches_weather_condition(r.weather_condition or "", cond_str):
                score += 2
            # Ưu tiên luật thời tiết/buổi ăn cụ thể hơn luật chung mùng 1/ngày rằm
            if r.rule_code == "RULE_15_CHAY_THANH_TINH_MUNG_1":
                score -= 1
            scored_rules.append((score, r))

        best_score = max(sc for sc, _ in scored_rules)
        top_rules = [r for sc, r in scored_rules if sc == best_score]
        if not top_rules:
            return [], []

        tags: List[str] = []
        seen_tags: Set[str] = set()
        raw_cat_strings: List[str] = []
        for r in top_rules:
            for t_item in (r.suggested_tags or []):
                t_norm = normalize_text(t_item)
                if t_norm and t_norm.lower() not in seen_tags:
                    seen_tags.add(t_norm.lower())
                    tags.append(t_norm)
            if r.suggested_categories and r.suggested_categories.strip():
                raw_cat_strings.append(r.suggested_categories.strip())

        return tags, raw_cat_strings
    except Exception:
        pass
    return [], []


def get_active_context_tags(
    db: Session,
    temp: Optional[float],
    period_name: str,
    weather_condition: Optional[str] = None,
) -> List[str]:
    """Lấy danh sách `suggested_tags` từ luật phù hợp nhất trong `context_rules`."""
    tags, _ = get_active_context_bundle(db=db, temp=temp, period_name=period_name, weather_condition=weather_condition)
    return tags


def resolve_context_rule_category_ids(db: Session, raw_cat_strings: Sequence[str]) -> Set[int]:
    """Ánh xạ chuỗi `suggested_categories` (vd `'Phở, Bún & Món nước, Lẩu & Nướng'`) sang `Category.id` trong DB."""
    if not raw_cat_strings:
        return set()
    try:
        cats = db.execute(select(Category.id, Category.name).where(Category.is_active == True)).all()
    except Exception:
        return set()
    if not cats:
        return set()

    # Sắp xếp tên danh mục dài trước ngắn để tránh tên ngắn khớp nhầm vào tên dài
    sorted_cats = sorted(
        [(int(cid), normalize_text(cname).casefold()) for cid, cname in cats if cname],
        key=lambda item: len(item[1]),
        reverse=True,
    )
    matched_ids: Set[int] = set()
    for raw in raw_cat_strings:
        haystack = normalize_text(raw).casefold()
        for cid, cname_cf in sorted_cats:
            if cname_cf in haystack:
                matched_ids.add(cid)
                haystack = haystack.replace(cname_cf, " ")
        # Fallback cho tên viết tắt cũ như "Phở & Bún"
        remaining_tokens = [tok.strip() for tok in haystack.split(",") if tok.strip()]
        for tok in remaining_tokens:
            if "phở" in tok or "bún" in tok:
                for cid, cname_cf in sorted_cats:
                    if "phở" in cname_cf:
                        matched_ids.add(cid)
                        break
    return matched_ids


def build_nearby_dishes_sql() -> TextClause:
    """Dựng câu SQL PostGIS tìm tối đa 80 quán đang mở gần nhất và các món đạt chuẩn an toàn.

    Chỉ giữ quán đang mở (`is_open` không phải FALSE và đang trong khung giờ mở, còn >= 30 phút trước khi đóng).
    """
    open_hours_clause = """
              AND (r.is_open IS NULL OR r.is_open = TRUE)
              AND (
                  (r.open_time IS NULL AND r.close_time IS NULL) OR (r.open_time = r.close_time)
                  OR (
                      (
                          (r.open_time < r.close_time AND CAST(:now_time AS time) BETWEEN r.open_time AND r.close_time)
                          OR (r.open_time > r.close_time AND (CAST(:now_time AS time) >= r.open_time OR CAST(:now_time AS time) <= r.close_time))
                      )
                      AND ((EXTRACT(EPOCH FROM (r.close_time - CAST(:now_time AS time))) / 60)::int + 1440) % 1440 >= 30
                  )
              )"""

    dish_safety_filters = """
        {alias}.is_available = TRUE
          AND (CAST(:spicy_max AS int) IS NULL OR {alias}.spicy_level <= CAST(:spicy_max AS int))
          AND (
              :is_vegetarian = FALSE
              OR ('Món chay' = ANY({alias}.dietary_tags))
          )
          AND (
              :is_vegan = FALSE
              OR (NOT ({alias}.allergens && ARRAY['Sữa', 'Bơ (sữa)', 'Phô mai', 'Trứng']))
          )
          AND (
              :expanded_allergies_count = 0
              OR (
                  ({alias}.allergens IS NOT NULL AND NOT ({alias}.allergens && CAST(:expanded_allergies AS text[])))
                  AND (
                      :canonical_allergies_count = 0
                      OR NOT EXISTS (
                          SELECT 1
                          FROM dish_ingredients di_alg
                          JOIN ingredients i_alg ON i_alg.id = di_alg.ingredient_id
                          WHERE di_alg.dish_id = {alias}.id
                            AND i_alg.allergen_group IS NOT NULL
                            AND lower(i_alg.allergen_group) = ANY(CAST(:canonical_allergies_lower AS text[]))
                      )
                  )
              )
          )"""

    return text(f"""
        WITH nearby_restaurants AS (
            SELECT r.id, r.name, r.address, r.phone, r.latitude, r.longitude,
                   r.open_time, r.close_time, r.is_sponsor, r.service_licenses, r.service_license_images, r.rating, r.admin_rating, r.image_url,
                   ST_Distance(r.location, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography) / 1000.0 AS distance_km
            FROM restaurants r
            WHERE r.is_active = TRUE
              AND ST_DWithin(r.location, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography, :search_radius)
              AND (:is_guest = FALSE OR r.is_sponsor = TRUE){open_hours_clause}
              AND EXISTS (
                  SELECT 1 FROM dishes d2
                  WHERE d2.restaurant_id = r.id
                    AND {dish_safety_filters.format(alias="d2")}
              )
            ORDER BY distance_km ASC
            LIMIT 80
        )
        SELECT nr.id, nr.name, nr.address, nr.phone, nr.latitude, nr.longitude,
               nr.open_time, nr.close_time, nr.is_sponsor, nr.service_licenses, nr.service_license_images, nr.rating, nr.admin_rating, nr.distance_km, nr.image_url,
               d.id as dish_id, d.name as dish_name, d.price as dish_price,
               d.calories as dish_calories, d.spicy_level as dish_spicy_level,
               d.allergens as dish_allergens, d.dietary_tags as dish_dietary_tags,
               COALESCE((SELECT array_agg(mt.code) FROM dish_meal_types dmt JOIN meal_types mt ON mt.id = dmt.meal_type_id WHERE dmt.dish_id = d.id), ARRAY['all_day']::text[]) as dish_meal_types,
               d.category_id as dish_category_id,
               d.image_url as dish_image_url,
               COALESCE((SELECT array_agg(i.name) FROM dish_ingredients di JOIN ingredients i ON i.id = di.ingredient_id WHERE di.dish_id = d.id), '{{}}'::text[]) as dish_ingredients,
               COALESCE((SELECT array_agg(DISTINCT i.allergen_group) FROM dish_ingredients di JOIN ingredients i ON i.id = di.ingredient_id WHERE di.dish_id = d.id AND i.allergen_group IS NOT NULL AND i.allergen_group <> ''), '{{}}'::text[]) as dish_ingredient_allergens,
               d.tags as dish_tags,
               d.best_seller as dish_best_seller
        FROM nearby_restaurants nr
        JOIN dishes d ON nr.id = d.restaurant_id
        WHERE {dish_safety_filters.format(alias="d")};
    """)


_SQL_NEARBY_OPEN = build_nearby_dishes_sql()


def fetch_nearby_dish_rows(
    db: Session,
    lat: float,
    lon: float,
    now_time: time,
    is_guest: bool,
    spicy_max: Optional[int],
    is_vegetarian: bool,
    is_vegan: bool,
    expanded_allergies: List[str],
    canonical_allergies: Optional[List[str]] = None,
) -> Sequence[NearbyDishRowProtocol]:
    """Bước 4 (Tầng 1): Truy vấn quán gần nhất bằng PostGIS và lọc cứng an toàn ngay trong SQL."""
    canon_lower = [normalize_text(a).lower() for a in (canonical_allergies or []) if normalize_text(a)]
    base_params: DishSafetyFilterParamsDict = {
        "lon": lon,
        "lat": lat,
        "now_time": now_time.strftime("%H:%M:%S"),
        "spicy_max": spicy_max,
        "is_vegetarian": is_vegetarian,
        "is_vegan": is_vegan,
        "is_guest": is_guest,
        "expanded_allergies_count": len(expanded_allergies),
        "expanded_allergies": expanded_allergies,
        "canonical_allergies_count": len(canon_lower),
        "canonical_allergies_lower": canon_lower,
    }

    def execute_with_radius(radius_m: float) -> Sequence[NearbyDishRowProtocol]:
        params: DishSafetyFilterParamsDict = {**base_params, "search_radius": radius_m}
        return cast(Sequence[NearbyDishRowProtocol], db.execute(_SQL_NEARBY_OPEN, params).fetchall())

    # Khách vãng lai mặc định 5 km; tự động nới lên 15 km nếu ít hơn 4 quán tài trợ
    initial_radius = 5000.0 if is_guest else 15000.0
    rows = execute_with_radius(initial_radius)
    if is_guest and len({r.id for r in rows}) < 4:
        rows = execute_with_radius(15000.0)
    return rows


def load_user_preferences(
    db: Session,
    user: Optional[User],
    user_dietary: List[str],
) -> UserPreferencesContextDict:
    """Bước 3: Tải món ăn đã thả tim, lịch sử ghé quán và điểm quan tâm thể loại từ bảng `opinion`."""
    favourite_dish_ids: Set[int] = set()
    explicit_category_ids: Set[int] = set()
    implicit_category_ids: Set[int] = set()
    opinion_scores: Dict[int, int] = {}
    recent_restaurant_ids: Set[int] = set()

    if user:
        favourite_dish_ids = set(
            run_optional_db_query(
                db,
                lambda: db.scalars(select(FavouriteDish.dish_id).where(FavouriteDish.user_id == user.id)).all(),
                [],
            )
        )
        recent_restaurant_ids = set(
            run_optional_db_query(
                db,
                lambda: db.scalars(
                    select(UserHistory.restaurant_id)
                    .where(UserHistory.user_id == user.id)
                    .order_by(UserHistory.created_at.desc())
                    .limit(10)
                ).all(),
                [],
            )
        )
        opinion_rows = run_optional_db_query(
            db,
            lambda: db.scalars(select(Opinion).where(Opinion.user_id == user.id)).all(),
            [],
        )
        for opt in opinion_rows:
            opinion_scores[opt.category_id] = max(opinion_scores.get(opt.category_id, 0), opt.score or 0)
            if not opt.hide or (opt.score or 0) >= 100:
                explicit_category_ids.add(opt.category_id)
            elif opt.category_id not in explicit_category_ids:
                implicit_category_ids.add(opt.category_id)

    has_personal_data = bool(
        favourite_dish_ids or explicit_category_ids or implicit_category_ids or user_dietary
    )
    return {
        "favourite_dish_ids": favourite_dish_ids,
        "explicit_category_ids": explicit_category_ids,
        "implicit_category_ids": implicit_category_ids,
        "opinion_scores": opinion_scores,
        "recent_restaurant_ids": recent_restaurant_ids,
        "has_personal_data": has_personal_data,
    }


def get_main_ingredient_seasons_batch(db: Session, dish_ids: List[int]) -> Dict[int, Set[int]]:
    """Truy vấn batch `weather_season_id` của nguyên liệu chính (`is_main=TRUE`) cho danh sách món."""
    if not dish_ids:
        return {}
    rows = run_optional_db_query(
        db,
        lambda: db.execute(
            select(DishIngredient.dish_id, Ingredient.weather_season_id)
            .join(Ingredient, DishIngredient.ingredient_id == Ingredient.id)
            .where(
                and_(
                    DishIngredient.dish_id.in_(dish_ids),
                    DishIngredient.is_main.is_(True),
                    Ingredient.weather_season_id.is_not(None),
                )
            )
            .distinct()
        ).all(),
        [],
    )
    result: Dict[int, Set[int]] = defaultdict(set)
    for did, sid in rows:
        if sid is not None:
            result[int(did)].add(int(sid))
    return dict(result)


def load_active_ingredient_allergens(db: Session) -> Sequence[Tuple[Optional[str], Optional[str]]]:
    """Lấy danh sách `(name, allergen_group)` của nguyên liệu đang kích hoạt để đối chiếu dị ứng động."""
    return run_optional_db_query(
        db,
        lambda: db.execute(
            select(Ingredient.name, Ingredient.allergen_group).where(Ingredient.is_active == True)
        ).all(),
        [],
    )


def load_weather_label_by_code(db: Session, code_norm: str) -> Optional[int]:
    """Tra cứu `weather.label` từ mã thời tiết cũ (`hot`, `cold`, `rainy`, `mild`)."""
    weather_row = run_optional_db_query(
        db,
        lambda: db.scalar(select(Weather).where(Weather.code == code_norm)),
        None,
    )
    return clean_weather_label(weather_row.label) if weather_row else None


def load_weather_category_ids(db: Session, weather_label: int) -> Optional[Set[int]]:
    """Đọc ánh xạ `category_weather_labels` từ DB; trả về `None` nếu bảng chưa có dữ liệu."""
    def _query() -> Optional[Set[int]]:
        db_label_category_ids = list(
            db.scalars(
                select(CategoryWeatherLabel.category_id).where(
                    CategoryWeatherLabel.weather_label_id == weather_label
                )
            ).all()
        )
        if db_label_category_ids:
            return set(db_label_category_ids)
        if db.scalar(select(CategoryWeatherLabel.category_id).limit(1)) is not None:
            return set()
        return None

    return run_optional_db_query(db, _query, None)
