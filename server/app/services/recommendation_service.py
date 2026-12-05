import math
import os
import random
import re
import unicodedata
from collections import defaultdict
from contextlib import nullcontext
from datetime import datetime, time
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple, TypeVar
from zoneinfo import ZoneInfo

_T = TypeVar("_T")

from sqlalchemy import and_, select, text
from sqlalchemy.orm import Session, joinedload

from server.app.core.url_validation import public_restaurant_image
from server.app.core.weather_encoder import (
    get_weather_label_name,
    normalize_to_db_condition,
    predict_weather_label,
)
from server.app.core.weather_food_rules import (
    classify_food_categories,
    describe_weather_context,
)
from server.app.models.category import Category
from server.app.models.context_rule import ContextRule
from server.app.models.favourite_dish import FavouriteDish
from server.app.models.ingredient import DishIngredient, Ingredient
from server.app.models.opinion import Opinion
from server.app.models.user import User
from server.app.models.user_history import UserHistory
from server.app.models.weather import Weather
from server.app.models.weather_label import CategoryWeatherLabel
from server.app.schemas.recommendation import (
    ContextInfo,
    ContextualRecommendationResponse,
    CuratedHubResponse,
    FeaturedDishInfo,
    LuckyPickResponse,
    RecommendationDetail,
    RecommendedRestaurant,
)
from server.app.services.algorithm_config_service import AlgorithmConfigService
from server.app.services.recommendation_constants import (
    BUDGET_BAND_MAP,
    BUDGET_CEILING_MAP,
    DEFAULT_ALLERGEN_RULES,
    DEFAULT_BUDGET_BAND,
    DEFAULT_TAG_KEYWORD_RULES,
    DISCLAIMER_TEXT,
    LEGACY_WEATHER_SNAPSHOTS,
    MEAL_PERIOD_CONFIG,
    PAL_MULTIPLIER_MAP,
    SCORING_WEIGHTS_COLD_START,
    SCORING_WEIGHTS_PERSONALIZED,
    SPICY_TOLERANCE_MAP,
    WEATHER_CONDITION_KEYWORD_GROUPS,
)
from server.app.services.season_service import SeasonService


# ==============================================================================
# PHẦN 1: HÀM TIỆN ÍCH NỀN TẢNG (CHUẨN HÓA, DỊ ỨNG, GIỜ ĂN, TDEE, NGỮ CẢNH)
# ==============================================================================


def normalize_text(text_val: Optional[str]) -> str:
    """Chuẩn hóa chuỗi về Unicode NFC và bỏ khoảng trắng thừa hai đầu."""
    if not text_val:
        return ""
    return unicodedata.normalize("NFC", str(text_val)).strip()


def expand_allergies_with_rules(
    user_allergies: Optional[Sequence[str]],
    allergen_rules: Optional[Sequence[Any]] = None,
) -> Tuple[List[str], List[str], List[str]]:
    """Chuẩn hóa dị ứng và mở rộng 2 pha từ danh sách `allergen_rules` động.

    Trả về `(expanded_allergies, canonical_allergies, unverified_allergies)`:
    - `canonical_allergies`: nhãn người dùng khai báo + nhãn chuẩn sau alias (không gồm nhóm cha pha 2).
    - `expanded_allergies`: bao gồm cả nhóm con (pha 1) và nhãn cha trực tiếp (pha 2).
    """
    if user_allergies is None:
        return [], [], []
    if isinstance(user_allergies, (str, bytes)) or not isinstance(user_allergies, (list, tuple, set)):
        raise TypeError("user_allergies must be a list, tuple, set of strings, or None")

    declared: Set[str] = set()
    for raw in user_allergies:
        if raw is None:
            continue
        if not isinstance(raw, str):
            raise TypeError(f"Allergy entry must be str, got {type(raw).__name__}")
        cleaned = normalize_text(raw)
        if cleaned:
            declared.add(cleaned)

    rules_src = allergen_rules if allergen_rules is not None else DEFAULT_ALLERGEN_RULES
    valid_set: Set[str] = set()
    alias_map: Dict[str, str] = {}
    groups_map: Dict[str, List[str]] = {}
    for r in rules_src:
        r_name = normalize_text(r.name if hasattr(r, "name") else r.get("name", ""))
        if not r_name:
            continue
        valid_set.add(r_name)
        r_aliases = r.aliases if hasattr(r, "aliases") else (r.get("aliases") or [])
        r_children = r.children if hasattr(r, "children") else (r.get("children") or [])
        for al in r_aliases:
            al_c = normalize_text(al)
            if al_c:
                valid_set.add(al_c)
                alias_map[al_c] = r_name
        cleaned_children = [normalize_text(ch) for ch in r_children if normalize_text(ch)]
        if cleaned_children:
            groups_map[r_name] = cleaned_children
            valid_set.update(cleaned_children)

    canonical_roots: Set[str] = set(declared)
    for item in declared:
        if item in alias_map:
            canonical_roots.add(alias_map[item])

    out: Set[str] = set(canonical_roots)
    # Pha 1: Nhãn cha -> bung toàn bộ nhãn con
    for group, members in groups_map.items():
        if group in canonical_roots:
            out.update(members)
    # Pha 2: Nhãn con riêng lẻ -> kéo nhãn cha trực tiếp
    for group, members in groups_map.items():
        if out & set(members):
            out.add(group)

    unverified = sorted(
        a for a in declared
        if a not in valid_set and alias_map.get(a, a) not in valid_set
    )
    return sorted(out), sorted(canonical_roots), unverified


def expand_allergies(user_allergies: Optional[Sequence[str]]) -> Tuple[List[str], List[str]]:
    """Wrapper tương thích ngược dùng hạt giống mặc định khi gọi độc lập không có DB."""
    expanded, _, unverified = expand_allergies_with_rules(user_allergies, DEFAULT_ALLERGEN_RULES)
    return expanded, unverified


def _compile_allergen_name_matchers(
    expanded_allergies: Sequence[str],
    allergen_rules: Optional[Sequence[Any]] = None,
    dynamic_name_terms: Optional[Sequence[str]] = None,
) -> List[Tuple[re.Pattern, Optional[re.Pattern]]]:
    """Biên dịch an toàn các cặp `(pos_regex, exclude_regex)` từ từ điển động và bảng `ingredients`."""
    matchers: List[Tuple[re.Pattern, Optional[re.Pattern]]] = []
    expanded_set = {normalize_text(a).casefold() for a in expanded_allergies if normalize_text(a)}

    rules = allergen_rules if allergen_rules is not None else DEFAULT_ALLERGEN_RULES
    for r in rules:
        r_name = normalize_text(r.name if hasattr(r, "name") else r.get("name", ""))
        if not r_name or r_name.casefold() not in expanded_set:
            continue
        kws = r.name_keywords if hasattr(r, "name_keywords") else (r.get("name_keywords") or [])
        excs = r.exclude_keywords if hasattr(r, "exclude_keywords") else (r.get("exclude_keywords") or [])
        clean_kws = sorted({re.escape(normalize_text(k)) for k in kws if normalize_text(k)}, key=len, reverse=True)
        if not clean_kws:
            continue
        pos_re = re.compile(r"\b(" + "|".join(clean_kws) + r")\b", re.IGNORECASE)
        clean_excs = sorted({re.escape(normalize_text(e)) for e in excs if normalize_text(e)}, key=len, reverse=True)
        exc_re = re.compile("|".join(clean_excs), re.IGNORECASE) if clean_excs else None
        matchers.append((pos_re, exc_re))

    if dynamic_name_terms:
        escaped_terms = sorted(
            {re.escape(normalize_text(t)) for t in dynamic_name_terms if normalize_text(t)},
            key=len,
            reverse=True,
        )
        if escaped_terms:
            matchers.append((re.compile(r"\b(" + "|".join(escaped_terms) + r")\b", re.IGNORECASE), None))

    return matchers


def _current_vn_datetime() -> datetime:
    """Lấy giờ Việt Nam; cho phép neo mốc giờ qua biến môi trường PTC1_DEMO_ISO_NOW khi demo/test."""
    fixed_iso = os.environ.get("PTC1_DEMO_ISO_NOW", "").strip()
    if fixed_iso:
        try:
            dt = datetime.fromisoformat(fixed_iso)
            vn_tz = ZoneInfo("Asia/Ho_Chi_Minh")
            return dt.astimezone(vn_tz) if dt.tzinfo is not None else dt.replace(tzinfo=vn_tz)
        except ValueError:
            pass
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))


def get_current_period_info(now_time: time) -> dict:
    """Xác định 1 trong 6 khung bữa ăn trong ngày (kèm tỷ lệ TDEE và mức calo fallback)."""
    t = now_time.hour * 60 + now_time.minute
    for key, match_code, name, time_range, s_min, e_min, ratio, fb_cal in MEAL_PERIOD_CONFIG:
        # Bữa đêm vắt qua nửa đêm (23:00 -> 06:00) nên kiểm tra bằng OR thay vì khoảng liên tục
        is_match = (t >= 23 * 60 or t < 6 * 60) if key == "late_night" else (s_min <= t < e_min)
        if is_match:
            return {
                "key": key,
                "match_code": match_code,
                "name": name,
                "time_range": time_range,
                "ratio": ratio,
                "fallback_cal": fb_cal,
            }
    return {
        "key": "snack",
        "match_code": "snack",
        "name": "Bữa xế",
        "time_range": "14:00 - 17:00",
        "ratio": 0.10,
        "fallback_cal": 250,
    }


def is_valid_profile(user: Optional[User]) -> bool:
    """Kiểm tra hồ sơ có đủ 4 chỉ số cơ bản hợp lệ (chiều cao, cân nặng, tuổi, giới tính) để tính TDEE."""
    if not user or not (user.height_cm and user.weight_kg and user.birth_year and user.gender):
        return False
    age = _current_vn_datetime().year - user.birth_year
    if not (100.0 <= user.height_cm <= 230.0):
        return False
    if not (25.0 <= user.weight_kg <= 250.0):
        return False
    if not (10 <= age <= 100):
        return False
    return normalize_text(user.gender).casefold() in ("male", "female", "nam", "nữ", "nu")


def calculate_tdee(user: User) -> float:
    """Tính tổng năng lượng tiêu thụ mỗi ngày (TDEE) theo công thức Mifflin-St Jeor."""
    age = _current_vn_datetime().year - user.birth_year
    gender_norm = normalize_text(user.gender).casefold()
    gender_offset = 5 if gender_norm in ("male", "nam") else -161
    bmr = 10 * user.weight_kg + 6.25 * user.height_cm - 5 * age + gender_offset
    pal = PAL_MULTIPLIER_MAP.get(normalize_text(user.activity_level).casefold(), 1.375)
    return bmr * pal


def clamp(val: float, low: float = 0.0, high: float = 100.0) -> float:
    """Giới hạn giá trị nằm trong đoạn [low, high]."""
    return max(low, min(high, val))


def format_distance(dist_km: float) -> str:
    """Định dạng khoảng cách thân thiện (< 1 km hiển thị mét, >= 1 km hiển thị km)."""
    if dist_km < 1.0:
        return f"{int(round(dist_km * 1000))}m"
    return f"{dist_km:.1f} km"


def compute_overall_rating(admin_rating: Optional[float], rating: Optional[float]) -> Optional[float]:
    """Tính điểm tổng hợp: 60% Thẩm định Admin + 40% Đánh giá cộng đồng (lấy nguồn có sẵn nếu thiếu 1 bên)."""
    if admin_rating is not None and rating is not None:
        return round(0.6 * float(admin_rating) + 0.4 * float(rating), 1)
    if admin_rating is not None:
        return round(float(admin_rating), 1)
    if rating is not None:
        return round(float(rating), 1)
    return None


def _matches_weather_condition(rule_weather: str, current_cond: str) -> bool:
    """So khớp điều kiện thời tiết trong luật context_rules với thời tiết hiện tại theo nhóm từ khóa."""
    rw = normalize_text(rule_weather).lower()
    cw = normalize_text(current_cond).lower()
    if not rw or not cw:
        return False
    if cw in rw or "bất kỳ" in rw:
        return True
    return any(any(k in cw for k in grp) and any(k in rw for k in grp) for grp in WEATHER_CONDITION_KEYWORD_GROUPS)


def _clean_range_float(val: Any, low: float, high: float) -> Optional[float]:
    """Chuẩn hóa số thực hữu hạn trong đoạn [low, high]; loại bool, NaN/Inf và giá trị ngoài miền."""
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num) or not (low <= num <= high):
        return None
    return num


def _clean_weather_label(val: Any) -> Optional[int]:
    """Chuẩn hóa nhãn thời tiết hợp lệ (0..14), loại bool hoặc giá trị ngoài miền."""
    if val is None or isinstance(val, bool):
        return None
    try:
        lbl = int(val)
    except (TypeError, ValueError):
        return None
    return lbl if 0 <= lbl <= 14 else None


def _run_optional_db_query(db: Session, fn: Callable[[], _T], default: _T) -> _T:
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
            if cond_str and _matches_weather_condition(r.weather_condition or "", cond_str):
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


def _resolve_context_rule_category_ids(db: Session, raw_cat_strings: Sequence[str]) -> Set[int]:
    """Ánh xạ chuỗi `suggested_categories` (vd `'Phở, Bún & Món nước, Lẩu & Nướng'`) sang `Category.id` trong DB."""
    if not raw_cat_strings:
        return set()
    try:
        cats = db.execute(select(Category.id, Category.name).where(Category.is_active == True)).all()
    except Exception:
        return set()
    if not cats:
        return set()

    # Sắp xếp tên danh mục dài -> ngắn để tránh tên ngắn khớp cắt ngang tên dài (hoặc tên có dấu phẩy bên trong)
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


# ==============================================================================
# PHẦN 2: TRUY VẤN KHÔNG GIAN POSTGIS & LỌC CỨNG SQL (TẦNG 1)
# ==============================================================================


def _build_nearby_dishes_sql(enforce_open_hours: bool) -> Any:
    """Dựng câu SQL PostGIS tìm tối đa 80 quán gần nhất và các món đạt chuẩn an toàn.

    Khi `enforce_open_hours=True`, chỉ giữ quán đang mở và còn >= 30 phút trước khi đóng.
    Khi không có quán nào (vd nửa đêm), hệ thống gọi bản fallback với `enforce_open_hours=False`.
    """
    open_hours_clause = """
              AND (
                  (r.open_time IS NULL AND r.close_time IS NULL) OR (r.open_time = r.close_time)
                  OR (
                      (
                          (r.open_time < r.close_time AND CAST(:now_time AS time) BETWEEN r.open_time AND r.close_time)
                          OR (r.open_time > r.close_time AND (CAST(:now_time AS time) >= r.open_time OR CAST(:now_time AS time) <= r.close_time))
                      )
                      AND ((EXTRACT(EPOCH FROM (r.close_time - CAST(:now_time AS time))) / 60)::int + 1440) % 1440 >= 30
                  )
              )""" if enforce_open_hours else ""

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
                   r.open_time, r.close_time, r.is_sponsor, r.service_licenses, r.rating, r.admin_rating, r.image_url,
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
               nr.open_time, nr.close_time, nr.is_sponsor, nr.service_licenses, nr.rating, nr.admin_rating, nr.distance_km, nr.image_url,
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


_SQL_NEARBY_OPEN = _build_nearby_dishes_sql(enforce_open_hours=True)
_SQL_NEARBY_FALLBACK = _build_nearby_dishes_sql(enforce_open_hours=False)


# ==============================================================================
# PHẦN 3: DỊCH VỤ GỢI Ý CARS (SẮP XẾP TỪ TRÊN XUỐNG DƯỚI THEO LUỒNG XỬ LÝ)
# ==============================================================================


class RecommendationService:
    BEST_SELLER_BONUS: float = 4.5
    BUDGET_CEILING_MAP: Dict[str, float] = BUDGET_CEILING_MAP
    BUDGET_BAND_MAP: Dict[str, Tuple[float, float]] = BUDGET_BAND_MAP
    DEFAULT_BUDGET_BAND: Tuple[float, float] = DEFAULT_BUDGET_BAND

    # Ánh xạ 4 mùa theo danh mục ưu tiên (dùng dự phòng khi nguyên liệu không gắn mùa riêng)
    SEASON_AFFINITY_MAP: Dict[str, Set[int]] = {
        "spring": {1, 4, 10},
        "summer": {8, 9, 10},
        "autumn": {1, 2, 4},
        "winter": {1, 5, 6},
    }

    # ------------------------------------------------------------------
    # A. CÁC HÀM ĐẦU VÀO CHÍNH (PUBLIC ENTRYPOINTS)
    # ------------------------------------------------------------------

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
        """API 1: Trả về 1 quán nổi bật (Hero) và danh sách quán gợi ý theo ngữ cảnh đa chiều."""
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
        seed: Optional[int] = None,
    ) -> CuratedHubResponse:
        """API 2: Chia kết quả CARS thành 4 cụm riêng biệt (Top 3, Calo, Thẩm định, Tiết kiệm)."""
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
            seed=seed,
        )
        rec: ContextualRecommendationResponse = bundle["contextual_response"]
        hub_user: Optional[User] = bundle["user"]

        feed_candidates: List[RecommendedRestaurant] = (
            ([rec.hero_restaurant] if rec.hero_restaurant else []) + list(rec.recommended_restaurants)
        )
        feed_ids = {r.id for r in feed_candidates}
        all_candidates: List[RecommendedRestaurant] = feed_candidates + [
            RecommendationService._to_recommended_restaurant(it)
            for it in bundle["scored_restaurants"]
            if it["restaurant"]["id"] not in feed_ids
        ]

        # Cụm 1: Top 3 chốt đơn cấp tốc
        top3_picks = RecommendationService._pick_diverse_curated(all_candidates, 3)
        used_r: Set[int] = {r.id for r in top3_picks}
        used_d: Set[str] = {
            k for k in (
                RecommendationService._normalize_dish_key(r.recommendation.featured_dish.name)
                for r in top3_picks
            ) if k
        }

        # Cụm 2: Chuẩn Thể Trạng & Calo (ưu tiên món nằm trong trần ngân sách người dùng)
        algo_cfg = bundle.get("algo_cfg")
        hub_ceilings = algo_cfg.budget_ceilings.model_dump() if algo_cfg else None
        hub_budget_ceiling = RecommendationService.resolve_budget_ceiling(
            hub_user.budget_range if hub_user else None,
            ceilings_map=hub_ceilings,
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
        nutrition_picks = RecommendationService._pick_diverse_curated(
            nutrition_candidates or all_candidates,
            5 if nutrition_candidates else 4,
            used_restaurant_ids=used_r,
            used_dish_keys=used_d,
        )
        used_r.update(r.id for r in nutrition_picks)
        used_d.update(
            k for k in (
                RecommendationService._normalize_dish_key(r.recommendation.featured_dish.name)
                for r in nutrition_picks
            ) if k
        )

        # Cụm 3: Thẩm Định Viên Khuyên Thử (admin_rating >= 4.0, có ATTP, hoặc rating >= 4.5)
        critic_candidates = [
            r for r in all_candidates
            if (r.admin_rating is not None and r.admin_rating >= 4.0)
            or "ATTP" in r.service_licenses
            or (r.rating is not None and r.rating >= 4.5)
        ]
        critic_candidates.sort(
            key=lambda r: (
                r.admin_rating or 0.0,
                1 if "ATTP" in r.service_licenses else 0,
                r.overall_rating or r.rating or 0.0,
            ),
            reverse=True,
        )
        critic_picks = RecommendationService._pick_diverse_curated(
            critic_candidates or all_candidates,
            5 if critic_candidates else 4,
            used_restaurant_ids=used_r,
            used_dish_keys=used_d,
        )
        used_r.update(r.id for r in critic_picks)
        used_d.update(
            k for k in (
                RecommendationService._normalize_dish_key(r.recommendation.featured_dish.name)
                for r in critic_picks
            ) if k
        )

        # Cụm 4: Bữa Ăn Tiết Kiệm bám sát dải ngân sách & gu người dùng
        budget_picks = RecommendationService._select_budget_picks(
            scored_restaurants=bundle["scored_restaurants"],
            user=hub_user,
            used_restaurant_ids=used_r,
            used_dish_keys=used_d,
            period_info=bundle["period_info"],
            season_name=bundle["season_name"],
            limit=5,
            ceilings_map=hub_ceilings,
        )

        return CuratedHubResponse(
            context=rec.context,
            top3_quick_picks=top3_picks,
            nutrition_picks=nutrition_picks,
            critic_picks=critic_picks,
            budget_picks=budget_picks,
        )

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
            seed=seed,
        )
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

    # ------------------------------------------------------------------
    # B. BỘ ĐIỀU PHỐI PIPELINE 3 TẦNG CARS
    # ------------------------------------------------------------------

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
    ) -> Dict[str, Any]:
        """Điều phối toàn bộ 7 bước gợi ý CARS, dùng chung cho `/contextual` và `/curated-hub`."""
        now_local = _current_vn_datetime()
        now_time = now_local.time()
        period_info = get_current_period_info(now_time)

        # Bước 1–3: Nạp cấu hình thuật toán, ngữ cảnh người dùng, thời tiết/mùa và sở thích
        algo_cfg = AlgorithmConfigService.get_active_config(db)
        user_ctx = RecommendationService._resolve_user_nutrition_and_safety(
            db, user_id, period_info, algo_cfg=algo_cfg
        )
        weather_ctx = RecommendationService._resolve_weather_and_season_context(
            db, now_local, period_info, temp, weather_code, humidity, precipitation, condition, weather_label
        )
        prefs_ctx = RecommendationService._load_user_preferences(db, user_ctx["user"], user_ctx["user_dietary"])

        # Bước 4 (Tầng 1): Truy vấn không gian PostGIS & lọc cứng SQL
        rows = RecommendationService._fetch_nearby_dish_rows(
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

        # Bước 5–6 (Tầng 2): Lọc dị ứng bổ sung 2 lớp & chấm điểm đa tiêu chí
        restaurant_dishes_map = RecommendationService._group_safe_dishes_by_restaurant(
            rows,
            user_ctx["expanded_allergies"],
            canonical_allergies=user_ctx["canonical_allergies"],
            dynamic_name_terms=user_ctx["db_dynamic_name_terms"],
            allergen_rules=algo_cfg.allergen_rules,
        )
        scored_restaurants = RecommendationService._score_restaurants(
            db, restaurant_dishes_map, user_ctx, weather_ctx, prefs_ctx, period_info, algo_cfg=algo_cfg
        )

        # Bước 7 (Tầng 3): Đa dạng hóa, bốc Hero Softmax & chèn quán Khám phá
        hero_item, remaining_restaurants = RecommendationService._select_feed_and_hero(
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
            hero_restaurant=RecommendationService._to_recommended_restaurant(hero_item) if hero_item else None,
            recommended_restaurants=[RecommendationService._to_recommended_restaurant(it) for it in remaining_restaurants],
        )
        return {
            "contextual_response": contextual_response,
            "user": user_ctx["user"],
            "scored_restaurants": scored_restaurants,
            "period_info": period_info,
            "season_name": weather_ctx["season_name"],
            "algo_cfg": algo_cfg,
        }

    # ------------------------------------------------------------------
    # C. CHUẨN BỊ NGỮ CẢNH & TẦNG 1 (BƯỚC 1 -> BƯỚC 4)
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_user_nutrition_and_safety(
        db: Session,
        user_id: Optional[int],
        period_info: Dict[str, Any],
        algo_cfg: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Bước 1: Nạp hồ sơ người dùng, xử lý dị ứng động từ `algorithm_configs` + `ingredients` và tính Calo."""
        user: Optional[User] = None
        if isinstance(user_id, int) and not isinstance(user_id, bool) and 1 <= user_id <= 2_147_483_647:
            user = _run_optional_db_query(db, lambda: db.get(User, user_id), None)
        guest_notice = (
            None
            if user
            else "Đăng nhập và cập nhật hồ sơ sức khỏe để nhận gợi ý chính xác theo thể trạng & tự động lọc dị ứng."
        )

        raw_allergies = (user.allergies if user else []) or []
        rules_list = algo_cfg.allergen_rules if algo_cfg is not None else DEFAULT_ALLERGEN_RULES
        expanded_allergies, canonical_allergies, unverified_allergies = expand_allergies_with_rules(
            raw_allergies, rules_list
        )
        rules_with_kw = {
            normalize_text(r.name if hasattr(r, "name") else r.get("name", "")).casefold()
            for r in rules_list
            if (r.name_keywords if hasattr(r, "name_keywords") else r.get("name_keywords"))
        }

        # Đọc bảng `ingredients` để tự động nhận diện dị ứng/nguyên liệu mới mà không cần sửa code
        db_dynamic_name_terms: List[str] = []
        if raw_allergies:
            try:
                ing_rows = _run_optional_db_query(
                    db,
                    lambda: db.execute(
                        select(Ingredient.name, Ingredient.allergen_group).where(Ingredient.is_active == True)
                    ).all(),
                    [],
                )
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

        # Nếu thiếu hồ sơ hoặc là Khách -> giữ mục tiêu mặc định & dùng Calo chuẩn của bữa ăn
        effective_goal = "maintain"
        target_meal_cal = float(period_info["fallback_cal"])

        if is_valid_profile(user):
            assert user is not None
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

    @staticmethod
    def _resolve_weather_and_season_context(
        db: Session,
        now_local: datetime,
        period_info: Dict[str, Any],
        temp: Optional[float],
        weather_code: Optional[str],
        humidity: Optional[float],
        precipitation: Optional[float],
        condition: Optional[str],
        weather_label: Optional[int],
    ) -> Dict[str, Any]:
        """Bước 2: Xác định mùa hiện tại, nhãn thời tiết (0..14), danh mục hợp thời tiết & thẻ context_rules."""
        temp = _clean_range_float(temp, -10.0, 50.0)
        humidity = _clean_range_float(humidity, 0.0, 100.0)
        precipitation = _clean_range_float(precipitation, 0.0, 500.0)

        current_season = None
        try:
            current_season = SeasonService.get_season_by_date(db, now_local.month, now_local.day)
        except Exception:
            current_season = None
        season_name = current_season.name if current_season else None
        season_code = (current_season.code or "").strip().lower() if current_season else ""
        season_category_ids = RecommendationService.get_season_affinity_categories(season_code)

        # Fallback về bộ giá trị mẫu cũ nếu chỉ truyền `weather_code` (hot/cold/rainy/mild)
        code_norm = weather_code.strip().casefold() if isinstance(weather_code, str) else ""
        snap = LEGACY_WEATHER_SNAPSHOTS.get(code_norm, {})

        eff_temp = temp if temp is not None else snap.get("temp")
        eff_humidity = humidity if humidity is not None else snap.get("humidity")
        eff_precip = precipitation if precipitation is not None else snap.get("precipitation", 0.0)
        eff_cond = condition if (isinstance(condition, str) and condition.strip()) else snap.get("condition")

        effective_weather_label: Optional[int] = _clean_weather_label(weather_label)
        if effective_weather_label is None and code_norm:
            weather_row = _run_optional_db_query(
                db,
                lambda: db.scalar(select(Weather).where(Weather.code == code_norm)),
                None,
            )
            if weather_row:
                effective_weather_label = _clean_weather_label(weather_row.label)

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
                effective_weather_label = _clean_weather_label(predicted_lbl)
            except Exception:
                effective_weather_label = None
            if effective_weather_label is None:
                effective_weather_label = 10  # warm_pleasant fallback an toàn trong miền 0..14

        # Ưu tiên tuyệt đối cấu hình từ DB (`category_weather_labels`); chỉ fallback Rule Engine khi DB chưa có bất kỳ cấu hình nhãn nào
        def _query_weather_categories() -> Optional[Set[int]]:
            db_label_category_ids = list(
                db.scalars(
                    select(CategoryWeatherLabel.category_id).where(
                        CategoryWeatherLabel.weather_label_id == effective_weather_label
                    )
                ).all()
            )
            if db_label_category_ids:
                return set(db_label_category_ids)
            if db.scalar(select(CategoryWeatherLabel.category_id).limit(1)) is not None:
                return set()
            return None

        db_weather_cats = _run_optional_db_query(db, _query_weather_categories, None)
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

    @staticmethod
    def _load_user_preferences(db: Session, user: Optional[User], user_dietary: List[str]) -> Dict[str, Any]:
        """Bước 3: Tải món ăn đã thả tim và điểm quan tâm thể loại từ bảng `opinion`."""
        favourite_dish_ids: Set[int] = set()
        explicit_category_ids: Set[int] = set()
        implicit_category_ids: Set[int] = set()
        opinion_scores: Dict[int, int] = {}
        recent_restaurant_ids: Set[int] = set()

        if user:
            favourite_dish_ids = set(
                _run_optional_db_query(
                    db,
                    lambda: db.scalars(select(FavouriteDish.dish_id).where(FavouriteDish.user_id == user.id)).all(),
                    [],
                )
            )
            recent_restaurant_ids = set(
                _run_optional_db_query(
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
            opinion_rows = _run_optional_db_query(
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

    @staticmethod
    def _fetch_nearby_dish_rows(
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
    ) -> Sequence[Any]:
        """Bước 4 (Tầng 1): Truy vấn quán gần nhất bằng PostGIS và lọc cứng an toàn ngay trong SQL."""
        canon_lower = [normalize_text(a).lower() for a in (canonical_allergies or []) if normalize_text(a)]
        base_params = {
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

        def execute_with_radius(radius_m: float) -> Sequence[Any]:
            params = {**base_params, "search_radius": radius_m}
            rows = db.execute(_SQL_NEARBY_OPEN, params).fetchall()
            return rows if rows else db.execute(_SQL_NEARBY_FALLBACK, params).fetchall()

        # Khách vãng lai mặc định 5 km; tự động nới lên 15 km nếu ít hơn 4 quán tài trợ
        initial_radius = 5000.0 if is_guest else 15000.0
        rows = execute_with_radius(initial_radius)
        if is_guest and len({r.id for r in rows}) < 4:
            rows = execute_with_radius(15000.0)
        return rows

    # ------------------------------------------------------------------
    # D. TẦNG 2: LỌC AN TOÀN BỔ SUNG & CHẤM ĐIỂM ĐA TIÊU CHÍ (BƯỚC 5–6)
    # ------------------------------------------------------------------

    @staticmethod
    def _group_safe_dishes_by_restaurant(
        rows: Sequence[Any],
        expanded_allergies: List[str],
        canonical_allergies: Optional[List[str]] = None,
        dynamic_name_terms: Optional[List[str]] = None,
        allergen_rules: Optional[Sequence[Any]] = None,
    ) -> Dict[int, Dict[str, Any]]:
        """Bước 5: Lọc dị ứng lớp 2 (từ điển động + tên nguyên liệu DB) & lớp 3 (tên + `allergen_group`)."""
        name_matchers = _compile_allergen_name_matchers(
            expanded_allergies=expanded_allergies,
            allergen_rules=allergen_rules,
            dynamic_name_terms=dynamic_name_terms,
        )
        allergies_lower = [a.lower() for a in expanded_allergies]
        canon_lower = [normalize_text(a).lower() for a in (canonical_allergies or []) if normalize_text(a)]

        restaurant_dishes_map: Dict[int, Dict[str, Any]] = {}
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

    @staticmethod
    def _score_restaurants(
        db: Session,
        restaurant_dishes_map: Dict[int, Dict[str, Any]],
        user_ctx: Dict[str, Any],
        weather_ctx: Dict[str, Any],
        prefs_ctx: Dict[str, Any],
        period_info: Dict[str, Any],
        algo_cfg: Optional[Any] = None,
    ) -> List[Dict[str, Any]]:
        """Bước 6: Chấm điểm 5 trục cho từng món ăn và tổng hợp thành điểm quán ăn."""
        candidate_dish_ids = [
            d["id"]
            for r_data in restaurant_dishes_map.values()
            for d in r_data["dishes"]
        ]
        # Nạp hàng loạt mùa nguyên liệu chính để tránh N+1 query trong vòng lặp món
        main_seasons_map = RecommendationService.get_main_ingredient_seasons_batch(db, candidate_dish_ids)

        user: Optional[User] = user_ctx["user"]
        ceilings_map = algo_cfg.budget_ceilings.model_dump() if algo_cfg else None
        budget_ceiling = RecommendationService.resolve_budget_ceiling(
            user.budget_range if user else None,
            ceilings_map=ceilings_map,
        )
        user_budget_type = normalize_text(user.budget_range if user else "").casefold()

        # Nếu là Khách / người mới chưa có dữ liệu sở thích -> dùng trọng số Cold Start (0% cá nhân)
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

        scored_restaurants: List[Dict[str, Any]] = []
        for r_data in restaurant_dishes_map.values():
            r_info = r_data["info"]
            dishes = r_data["dishes"]
            if not dishes:
                continue

            s_distance = RecommendationService._compute_distance_score(r_info["distance_km"])
            best_dish = None
            best_dish_score = -1.0
            best_badges: List[str] = []
            all_dish_scores: List[float] = []
            dish_evals: List[Dict[str, Any]] = []

            for d in dishes:
                s_time = RecommendationService._compute_time_score(d["meal_types"], period_info["match_code"])
                s_nutrition = RecommendationService._compute_nutrition_score(
                    d["calories"], user_ctx["target_meal_cal"], user_ctx["effective_goal"]
                )
                s_personal, is_fav_dish, is_explicit_cat, matched_dietary_pref = (
                    RecommendationService._compute_personal_score(
                        d,
                        prefs_ctx["favourite_dish_ids"],
                        prefs_ctx["explicit_category_ids"],
                        prefs_ctx["implicit_category_ids"],
                        user_ctx["user_dietary"],
                    )
                )
                s_weather = RecommendationService._compute_weather_score(
                    d, weather_ctx["weather_category_ids"], active_context_tags, norm_context_tags,
                    category_blend_pct=weather_cat_pct,
                    tag_keyword_rules=tag_keyword_rules,
                )

                raw_dish_score = (
                    w_time * s_time
                    + w_nutrition * s_nutrition
                    + w_distance * s_distance
                    + w_personal * s_personal
                    + w_weather * s_weather
                )
                budget_mult = RecommendationService._compute_budget_multiplier(
                    d["price"], budget_ceiling, user_budget_type
                )
                season_bonus, is_exact_season = RecommendationService.compute_seasonal_bonus(
                    main_seasons=main_seasons_map.get(d["id"], set()),
                    current_season_id=weather_ctx["current_season_id"],
                    category_id=d["category_id"],
                    season_category_ids=weather_ctx["season_category_ids"],
                    bonuses_cfg=bonuses_cfg,
                )
                d["is_exact_season"] = is_exact_season

                best_seller_pts = bonuses_cfg["best_seller"] if bonuses_cfg else RecommendationService.BEST_SELLER_BONUS
                best_seller_bonus = best_seller_pts if d.get("best_seller") else 0.0
                cat_opinion_score = prefs_ctx["opinion_scores"].get(d["category_id"], 0) if d["category_id"] is not None else 0
                opinion_bonus = RecommendationService.compute_opinion_bonus(cat_opinion_score)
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
                    best_badges, _ = RecommendationService._build_dish_badges_and_explanation(
                        d, r_info, period_info, weather_ctx["season_name"]
                    )

            if not best_dish:
                continue

            # Chiều sâu thực đơn: 75% món tốt nhất + 25% trung bình Top 3 món của quán, cộng điểm uy tín
            top_dish_scores = sorted(all_dish_scores, reverse=True)[:3]
            menu_depth_score = sum(top_dish_scores) / len(top_dish_scores)
            trust_boost = RecommendationService._compute_trust_boost(r_info, bonuses_cfg=bonuses_cfg)
            recent_penalty = -6.0 if r_info["id"] in user_ctx.get("recent_restaurant_ids", set()) else 0.0
            final_restaurant_score = clamp(
                0.75 * best_dish_score + 0.25 * menu_depth_score + trust_boost + recent_penalty,
                0.0,
                100.0,
            )
            _, explanation = RecommendationService._build_dish_badges_and_explanation(
                best_dish, r_info, period_info, weather_ctx["season_name"]
            )

            for ev in dish_evals:
                ev["rest_score"] = round(
                    clamp(0.75 * ev["dish_score"] + 0.25 * menu_depth_score + trust_boost, 0.0, 100.0),
                    1,
                )
            dish_evals.sort(
                key=lambda ev: (-int(ev["personal_match"]), -ev["rest_score"], float(ev["dish"]["price"]), ev["dish"]["id"])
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

    # --- Các hàm tính điểm thành phần (tách nhỏ để dễ kiểm tra độc lập) ---

    @staticmethod
    def _compute_time_score(meal_types: Sequence[str], match_code: str) -> float:
        """Điểm khớp bữa ăn: đúng bữa = 100, cả ngày = 70, lệch bữa = 20."""
        d_meal_types = [m.lower() for m in meal_types]
        if match_code in d_meal_types:
            return 100.0
        if "all_day" in d_meal_types:
            return 70.0
        return 20.0

    @staticmethod
    def _compute_nutrition_score(
        calories: Optional[int],
        target_meal_cal: float,
        effective_goal: str,
    ) -> float:
        """Điểm Calo bất đối xứng: giảm cân phạt nặng khi dư, tăng cơ phạt nặng khi thiếu."""
        if calories is None or target_meal_cal <= 0:
            return 55.0 if effective_goal in ("lose_weight", "gain_muscle") else 70.0
        delta = (float(calories) - target_meal_cal) / target_meal_cal
        if effective_goal == "lose_weight":
            penalty = 80.0 * abs(delta) if delta <= 0 else 180.0 * delta
        elif effective_goal == "gain_muscle":
            penalty = 160.0 * abs(delta) if delta < 0 else 60.0 * delta
        else:
            penalty = 120.0 * abs(delta)
        return clamp(100.0 - penalty)

    @staticmethod
    def _compute_distance_score(distance_km: float) -> float:
        """Điểm khoảng cách phi tuyến (mũ 1.8): tụt nhanh khi xa, từ 15 km trở lên bằng 0."""
        if distance_km >= 15.0:
            return 0.0
        return 100.0 * ((1.0 - (distance_km / 15.0)) ** 1.8)

    @staticmethod
    def _compute_personal_score(
        dish: Dict[str, Any],
        favourite_dish_ids: Set[int],
        explicit_category_ids: Set[int],
        implicit_category_ids: Set[int],
        user_dietary: List[str],
    ) -> Tuple[float, bool, bool, bool]:
        """Điểm sở thích cá nhân: thả tim (+40), danh mục chọn (+30) hoặc học ngầm (+20), thẻ ăn (+15)."""
        raw = 0.0
        is_fav_dish = dish["id"] in favourite_dish_ids
        is_explicit_cat = dish["category_id"] in explicit_category_ids
        if is_fav_dish:
            raw += 40.0
        if is_explicit_cat:
            raw += 30.0
        elif dish["category_id"] in implicit_category_ids:
            raw += 20.0

        dish_tags_clean = [normalize_text(t).casefold() for t in dish["dietary_tags"]]
        matched_dietary_pref = False
        ignored_dietary = ("vegan", "thuần chay", "vegetarian", "ăn chay", "chay")
        for u_pref in user_dietary:
            if u_pref not in ignored_dietary and u_pref in dish_tags_clean:
                raw += 15.0
                matched_dietary_pref = True
                break
        return min(100.0, raw), is_fav_dish, is_explicit_cat, matched_dietary_pref

    @staticmethod
    def _compute_weather_score(
        dish: Dict[str, Any],
        weather_category_ids: Set[int],
        active_context_tags: Sequence[str],
        norm_context_tags: Set[str],
        category_blend_pct: float = 0.65,
        tag_keyword_rules: Optional[Dict[str, List[str]]] = None,
    ) -> float:
        """Điểm thời tiết: trộn `category_blend_pct` khớp danh mục + `(1 - pct)` khớp từ khóa `context_rules`."""
        cat_is_match = dish["category_id"] in weather_category_ids
        base_cat_score = 100.0 if cat_is_match else 40.0
        if not active_context_tags:
            return base_cat_score

        matched_tags = RecommendationService.match_dish_context_tags(
            dish, active_context_tags, tag_keyword_rules=tag_keyword_rules
        )
        if not matched_tags or not norm_context_tags:
            return base_cat_score

        overlap_ratio = min(1.0, len(matched_tags) / min(3, len(norm_context_tags)))
        if (cat_is_match and len(matched_tags) >= 1) or len(matched_tags) >= 2:
            dish["context_badge"] = "Hợp thời tiết"
        cat_w = clamp(category_blend_pct, 0.0, 1.0)
        tag_w = 1.0 - cat_w
        return clamp(base_cat_score * cat_w + (overlap_ratio * 100.0) * tag_w, 10.0, 100.0)

    @staticmethod
    def match_dish_context_tags(
        dish: Dict[str, Any],
        active_context_tags: Sequence[str],
        tag_keyword_rules: Optional[Dict[str, List[str]]] = None,
    ) -> Set[str]:
        """Đối chiếu từ khóa ngữ cảnh với thẻ `tags`, `dietary_tags`, tên món và từ điển động `tag_keyword_rules`."""
        if not isinstance(dish, dict):
            raise TypeError("dish must be a dict")
        if not active_context_tags:
            return set()

        norm_context = {
            normalize_text(t).lower()
            for t in active_context_tags
            if isinstance(t, str) and normalize_text(t)
        }
        if not norm_context:
            return set()

        explicit_tags = {
            normalize_text(t).lower()
            for src in (dish.get("tags") or [], dish.get("dietary_tags") or [])
            for t in src
            if isinstance(t, str) and normalize_text(t)
        }
        matched = explicit_tags.intersection(norm_context)

        dish_name_lower = normalize_text(dish.get("name") or "").lower()
        price_val = dish.get("price")
        numeric_price = float(price_val) if isinstance(price_val, (int, float)) and not isinstance(price_val, bool) else None
        rules_map = tag_keyword_rules if tag_keyword_rules is not None else DEFAULT_TAG_KEYWORD_RULES
        spicy_val = dish.get("spicy_level")

        for ctx_tag in norm_context:
            if ctx_tag in matched:
                continue
            if dish_name_lower and ctx_tag in dish_name_lower:
                matched.add(ctx_tag)
            elif ctx_tag == "bình dân" and numeric_price is not None and 0 < numeric_price <= 55000.0:
                matched.add(ctx_tag)
            elif ctx_tag == "cay" and isinstance(spicy_val, int) and not isinstance(spicy_val, bool) and spicy_val >= 2:
                matched.add(ctx_tag)
            elif dish_name_lower:
                kws = rules_map.get(ctx_tag) or []
                if any(str(kw).lower() in dish_name_lower for kw in kws):
                    matched.add(ctx_tag)
        return matched

    @staticmethod
    def _compute_budget_multiplier(
        price: float,
        budget_ceiling: Optional[float],
        user_budget_type: str,
    ) -> float:
        """Hệ số ngân sách: thưởng nhẹ 1.05 nếu nằm trong gói tiết kiệm/vừa, vượt trần giảm tối đa xuống 0.40."""
        if budget_ceiling is None:
            return 1.0
        if price <= budget_ceiling:
            return 1.05 if user_budget_type in ("budget", "moderate") else 1.0
        return max(0.40, 1.0 - 0.60 * ((price - budget_ceiling) / budget_ceiling))

    @staticmethod
    def get_main_ingredient_seasons_batch(db: Session, dish_ids: List[int]) -> Dict[int, Set[int]]:
        """Truy vấn batch `weather_season_id` của nguyên liệu chính (`is_main=TRUE`) cho danh sách món."""
        if not dish_ids:
            return {}
        rows = _run_optional_db_query(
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

    @staticmethod
    def compute_seasonal_bonus(
        main_seasons: Set[int],
        current_season_id: Optional[int],
        category_id: Optional[int],
        season_category_ids: Set[int],
        bonuses_cfg: Optional[Dict[str, float]] = None,
    ) -> Tuple[float, bool]:
        """Thưởng mùa nguyên liệu chính: đúng mùa (+4.5), quanh năm (+1.5), fallback danh mục (+2.0)."""
        b_exact = bonuses_cfg.get("season_exact", 4.5) if bonuses_cfg else 4.5
        b_all_year = bonuses_cfg.get("season_all_year", 1.5) if bonuses_cfg else 1.5
        b_fallback = bonuses_cfg.get("season_category_fallback", 2.0) if bonuses_cfg else 2.0
        if current_season_id is not None and current_season_id in main_seasons:
            return b_exact, True
        if 5 in main_seasons:
            return b_all_year, False
        if not main_seasons and category_id is not None and category_id in season_category_ids:
            return b_fallback, False
        return 0.0, False

    @staticmethod
    def compute_opinion_bonus(score: int) -> float:
        """Thưởng theo điểm tích lũy `opinion.score`: < 100 -> 0.0; >= 100 -> 3.0 tiệm cận 6.0."""
        if score < 100:
            return 0.0
        return 3.0 + 3.0 * (1.0 - math.exp(-(score - 100) / 20.0))

    @staticmethod
    def _compute_trust_boost(
        r_info: Dict[str, Any],
        bonuses_cfg: Optional[Dict[str, float]] = None,
    ) -> float:
        """Cộng/trừ điểm uy tín cấp quán: ATTP, tài trợ, rating >= 4.5 hoặc < 3.0."""
        b_attp = bonuses_cfg["attp"] if bonuses_cfg else 5.0
        b_sponsor = bonuses_cfg["sponsor"] if bonuses_cfg else 3.0
        b_high = bonuses_cfg["high_rating"] if bonuses_cfg else 4.0
        b_low_pen = bonuses_cfg["low_rating_penalty"] if bonuses_cfg else 5.0

        boost = 0.0
        if "ATTP" in r_info["service_licenses"]:
            boost += b_attp
        if r_info["is_sponsor"]:
            boost += b_sponsor
        overall_score = r_info.get("overall_rating")
        if overall_score is not None:
            if overall_score >= 4.5:
                boost += b_high
            elif overall_score < 3.0:
                boost -= b_low_pen
        return boost

    # ------------------------------------------------------------------
    # E. TẦNG 3: ĐA DẠNG HÓA, SOFTMAX HERO, KHÁM PHÁ & CURATED HUB (BƯỚC 7)
    # ------------------------------------------------------------------

    @staticmethod
    def _softmax_sample_order(
        items: List[Dict[str, Any]],
        rng: random.Random,
        pool_limit: int = 10,
        temperature: float = 12.0,
    ) -> List[Dict[str, Any]]:
        """Xáo trộn có trọng số Softmax (không hoàn lại) trong nhóm Top đầu để tránh lặp cố định."""
        if len(items) <= 1 or pool_limit <= 1:
            return list(items)
        pool = list(items[:pool_limit])
        tail = list(items[pool_limit:])
        ordered: List[Dict[str, Any]] = []
        while pool:
            if len(pool) == 1:
                ordered.append(pool.pop())
                break
            scores = [it["score"] for it in pool]
            max_score = max(scores)
            weights = [math.exp((s - max_score) / temperature) for s in scores]
            picked = rng.choices(pool, weights=weights, k=1)[0]
            ordered.append(picked)
            pool.remove(picked)
        return ordered + tail

    @staticmethod
    def _select_feed_and_hero(
        scored_restaurants: List[Dict[str, Any]],
        explicit_category_ids: Set[int],
        implicit_category_ids: Set[int],
        seed: Optional[int],
    ) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
        """Bước 7: Lọc đa dạng, bốc ngẫu nhiên có trọng số Softmax (T=12) trong Top 8/10 và chèn quán Khám phá."""
        remaining_restaurants = RecommendationService._select_diverse_contextual_items(
            scored_restaurants, target_min=6
        )

        hero_item = None
        if remaining_restaurants:
            rng = random.Random(seed) if seed is not None else random.Random()
            top_pool = remaining_restaurants[: min(8, len(remaining_restaurants))]
            if len(top_pool) == 1:
                hero_item = top_pool[0]
            else:
                scores = [it["score"] for it in top_pool]
                max_score = max(scores)
                exp_weights = [math.exp((s - max_score) / 12.0) for s in scores]
                hero_item = rng.choices(top_pool, weights=exp_weights, k=1)[0]
            remaining_restaurants.remove(hero_item)
            remaining_restaurants = RecommendationService._softmax_sample_order(
                remaining_restaurants,
                rng=rng,
                pool_limit=10,
                temperature=12.0,
            )

        # Chèn 1 quán thuộc danh mục người dùng chưa từng tương tác (có ATTP) vào vị trí thứ 3
        known_category_ids = explicit_category_ids | implicit_category_ids
        shown_ids = ({hero_item["restaurant"]["id"]} if hero_item else set()) | {
            r["restaurant"]["id"] for r in remaining_restaurants
        }
        existing_dish_keys = {
            k for k in (
                RecommendationService._normalize_dish_key((it.get("featured_dish") or {}).get("name"))
                for it in ([hero_item] if hero_item else []) + remaining_restaurants
            ) if k
        }

        for item in scored_restaurants:
            if item["restaurant"]["id"] in shown_ids:
                continue
            exp_dish_key = RecommendationService._normalize_dish_key((item.get("featured_dish") or {}).get("name"))
            if exp_dish_key and exp_dish_key in existing_dish_keys:
                continue
            cat = item["category_id"]
            if cat and cat not in known_category_ids and "ATTP" in item["restaurant"]["service_licenses"]:
                item["badges"].append("✨ Khám phá hương vị mới")
                if len(remaining_restaurants) >= 3:
                    remaining_restaurants.insert(2, item)
                else:
                    remaining_restaurants.append(item)
                break

        return hero_item, remaining_restaurants

    @staticmethod
    def _select_diverse_contextual_items(
        scored_restaurants: List[Dict[str, Any]],
        target_min: int = 6,
    ) -> List[Dict[str, Any]]:
        """Lọc đa dạng 3 pha: tránh trùng tên món đặc trưng và tránh dồn nhiều quán cùng danh mục."""
        if not scored_restaurants:
            return []
        min_needed = max(1, int(target_min))
        chosen: List[Dict[str, Any]] = []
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
                dish_key = RecommendationService._normalize_dish_key(
                    (item.get("featured_dish") or {}).get("name")
                )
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

    @staticmethod
    def _pick_diverse_curated(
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
                dish_key = RecommendationService._normalize_dish_key(item.recommendation.featured_dish.name)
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

    @staticmethod
    def _select_budget_picks(
        scored_restaurants: List[Dict[str, Any]],
        user: Optional[User],
        used_restaurant_ids: Set[int],
        used_dish_keys: Set[str],
        period_info: Dict[str, Any],
        season_name: Optional[str],
        limit: int = 5,
        ceilings_map: Optional[Dict[str, float]] = None,
    ) -> List[RecommendedRestaurant]:
        """Chọn tối đa `limit` quán cho cụm Bữa Ăn Tiết Kiệm với fallback 3 tầng không vượt trần giá."""
        if limit <= 0 or not scored_restaurants:
            return []

        active_ceilings = ceilings_map or RecommendationService.BUDGET_CEILING_MAP
        budget_max = float(active_ceilings.get("budget", 40000.0))
        moderate_max = float(active_ceilings.get("moderate", 80000.0))
        premium_max = float(active_ceilings.get("premium", 300000.0))

        band_key, _ = RecommendationService.resolve_budget_band(user.budget_range if user else None)
        band_lo = 0.0 if band_key in ("budget", "default") else (budget_max if band_key == "moderate" else moderate_max + 0.01)
        chosen: List[RecommendedRestaurant] = []
        chosen_r_ids: Set[int] = set()
        seen_r: Set[int] = set(used_restaurant_ids)
        seen_d: Set[str] = set(used_dish_keys)

        def run_pass(price_predicate: Any, sort_key_fn: Any, require_unique_r: bool, require_unique_d: bool) -> None:
            if len(chosen) >= limit:
                return
            candidates: List[Tuple[Tuple[Any, ...], Dict[str, Any], Dict[str, Any]]] = []
            for item in scored_restaurants:
                r_info = item["restaurant"]
                r_id = r_info["id"]
                if r_id in chosen_r_ids or (require_unique_r and r_id in seen_r):
                    continue

                eligible_dishes = []
                for ev in item.get("scored_dishes", []):
                    raw_price = ev["dish"].get("price")
                    if not RecommendationService._is_valid_positive_price(raw_price):
                        continue
                    if not price_predicate(float(raw_price)):
                        continue
                    dish_key = RecommendationService._normalize_dish_key(ev["dish"].get("name"))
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
                dish_key = RecommendationService._normalize_dish_key(best_ev["dish"].get("name"))
                if r_id in chosen_r_ids or (require_unique_d and dish_key and dish_key in seen_d):
                    continue

                badges, explanation = RecommendationService._build_dish_badges_and_explanation(
                    best_ev["dish"], r_info, period_info, season_name
                )
                chosen.append(
                    RecommendationService._to_recommended_restaurant({
                        "restaurant": r_info,
                        "score": best_ev["rest_score"],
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

        primary_pred = _in_active_band
        primary_sort = lambda ev, r_info: (
            -int(ev["personal_match"]), -ev["rest_score"], float(ev["dish"]["price"]),
            r_info["distance_km"], r_info["id"], ev["dish"]["id"],
        )
        downward_sort = lambda ev, r_info: (
            -int(ev["personal_match"]), -ev["rest_score"], max(0.0, band_lo - float(ev["dish"]["price"])),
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

    # ------------------------------------------------------------------
    # F. PHỤ TRỢ: NGÂN SÁCH, MÙA, HUY HIỆU & ĐÓNG GÓI SCHEMA
    # ------------------------------------------------------------------

    @staticmethod
    def resolve_budget_ceiling(
        budget_range: Optional[str],
        ceilings_map: Optional[Dict[str, float]] = None,
    ) -> Optional[float]:
        """Ánh xạ mã ngân sách (`budget`/`moderate`/`premium`) sang giá trần VNĐ."""
        if budget_range is None:
            return None
        if not isinstance(budget_range, str):
            raise TypeError(f"budget_range must be str or None, got {type(budget_range).__name__}")
        key = normalize_text(budget_range).casefold()
        source = ceilings_map or RecommendationService.BUDGET_CEILING_MAP
        return source.get(key) if key else None

    @staticmethod
    def resolve_budget_band(budget_range: Optional[str]) -> Tuple[str, Tuple[float, float]]:
        """Chuẩn hóa mã ngân sách sang `(band_key, (min_price, max_price))` cho cụm Tiết kiệm."""
        if budget_range is None:
            return ("default", RecommendationService.DEFAULT_BUDGET_BAND)
        if not isinstance(budget_range, str):
            raise TypeError(f"budget_range must be str or None, got {type(budget_range).__name__}")
        key = normalize_text(budget_range).casefold()
        if not key or key not in RecommendationService.BUDGET_BAND_MAP:
            return ("default", RecommendationService.DEFAULT_BUDGET_BAND)
        return (key, RecommendationService.BUDGET_BAND_MAP[key])

    @staticmethod
    def _is_valid_positive_price(price: Any) -> bool:
        """Kiểm tra giá món ăn hợp lệ dương hữu hạn (loại None, bool, NaN/Inf, <= 0)."""
        return (
            isinstance(price, (int, float))
            and not isinstance(price, bool)
            and math.isfinite(float(price))
            and float(price) > 0.0
        )

    @staticmethod
    def _price_in_budget_band(price: float, band_key: str) -> bool:
        """Kiểm tra mức giá có nằm trong dải ngân sách chuẩn của `band_key`."""
        if band_key == "budget":
            return 0.0 < price <= 40000.0
        if band_key == "moderate":
            return 40000.0 <= price <= 80000.0
        if band_key == "premium":
            return 80000.0 < price <= 300000.0
        return 0.0 < price <= 50000.0

    @staticmethod
    def get_season_affinity_categories(season_code: Optional[str]) -> Set[int]:
        """Trả về tập `category_id` ưu tiên theo mã mùa."""
        if not season_code:
            return set()
        return set(RecommendationService.SEASON_AFFINITY_MAP.get(str(season_code).strip().lower(), set()))

    @staticmethod
    def _normalize_dish_key(name: Optional[str]) -> str:
        """Chuẩn hóa tên món ăn để phát hiện trùng lặp qua Unicode NFC & khoảng trắng."""
        if not name:
            return ""
        return " ".join(unicodedata.normalize("NFC", str(name)).split()).casefold()

    @staticmethod
    def _build_dish_badges_and_explanation(
        d: Dict[str, Any],
        r_info: Dict[str, Any],
        period_info: Dict[str, Any],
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

    @staticmethod
    def _to_recommended_restaurant(item: Dict[str, Any]) -> RecommendedRestaurant:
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
