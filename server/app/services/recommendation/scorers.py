"""Các hàm chấm điểm 5 tiêu chí và lớp tổng hợp điểm cho quán ăn / món ăn."""
import math
from typing import Dict, List, Mapping, Optional, Sequence, Set, Tuple, Union

from server.app.services.recommendation.contracts import RecommendationScorer, ScoreContribution
from server.app.services.recommendation.text_and_allergy import clamp, normalize_text
from server.app.services.recommendation_constants import (
    BUDGET_BAND_MAP,
    BUDGET_CEILING_MAP,
    DEFAULT_BUDGET_BAND,
    DEFAULT_TAG_KEYWORD_RULES,
)
from server.app.typedefs.recommendation import (
    DishCandidateDict,
    RestaurantInfoDict,
)

SEASON_AFFINITY_MAP: Dict[str, Set[int]] = {
    "spring": {1, 4, 10},
    "summer": {8, 9, 10},
    "autumn": {1, 2, 4},
    "winter": {1, 5, 6},
}


def compute_time_score(meal_types: Sequence[str], match_code: str) -> float:
    """Điểm đúng bữa: khớp bữa = 100, cả ngày = 70, trái bữa = 20."""
    d_meal_types = [m.lower() for m in meal_types]
    if match_code in d_meal_types:
        return 100.0
    if "all_day" in d_meal_types:
        return 70.0
    return 20.0


def compute_nutrition_score(
    calories: Optional[int],
    target_meal_cal: float,
    effective_goal: str,
) -> float:
    """Điểm calo: giảm cân phạt nặng khi dư calo, tăng cơ phạt nặng khi thiếu calo."""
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


def compute_distance_score(distance_km: float) -> float:
    """Điểm khoảng cách: càng xa tụt càng nhanh (mũ 1.8), từ 15 km trở lên bằng 0."""
    if distance_km < 0.0:
        raise ValueError(f"distance_km must be >= 0, got {distance_km}")
    if distance_km >= 15.0:
        return 0.0
    return 100.0 * ((1.0 - (distance_km / 15.0)) ** 1.8)


def compute_personal_score(
    dish: DishCandidateDict,
    favourite_dish_ids: Set[int],
    explicit_category_ids: Set[int],
    implicit_category_ids: Set[int],
    user_dietary: List[str],
) -> Tuple[float, bool, bool, bool]:
    """Điểm gu cá nhân: món yêu thích (+40), nhóm chọn thích (+30) / hay xem (+20), hợp chế độ ăn (+15)."""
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


def match_dish_context_tags(
    dish: Union[DishCandidateDict, Mapping[str, object]],
    active_context_tags: Sequence[str],
    tag_keyword_rules: Optional[Dict[str, List[str]]] = None,
) -> Set[str]:
    """Tìm các từ khóa ngữ cảnh khớp với thẻ, tên món, giá, độ cay và từ điển từ khóa."""
    if not isinstance(dish, Mapping):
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

    raw_tags = dish.get("tags")
    raw_dietary = dish.get("dietary_tags")
    tag_lists: Tuple[Sequence[object], ...] = (
        raw_tags if isinstance(raw_tags, Sequence) and not isinstance(raw_tags, (str, bytes)) else (),
        raw_dietary if isinstance(raw_dietary, Sequence) and not isinstance(raw_dietary, (str, bytes)) else (),
    )
    explicit_tags = {
        normalize_text(t).lower()
        for src in tag_lists
        for t in src
        if isinstance(t, str) and normalize_text(t)
    }
    matched = explicit_tags.intersection(norm_context)

    raw_name = dish.get("name")
    dish_name_lower = normalize_text(str(raw_name) if raw_name is not None else "").lower()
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


def compute_weather_score(
    dish: Union[DishCandidateDict, Dict[str, object]],
    weather_category_ids: Set[int],
    active_context_tags: Sequence[str],
    norm_context_tags: Set[str],
    category_blend_pct: float = 0.65,
    tag_keyword_rules: Optional[Dict[str, List[str]]] = None,
) -> float:
    """Điểm thời tiết kết hợp giữa nhóm món hợp thời tiết và tỷ lệ khớp từ khóa ngữ cảnh."""
    raw_cat = dish.get("category_id")
    cat_is_match = isinstance(raw_cat, int) and raw_cat in weather_category_ids
    base_cat_score = 100.0 if cat_is_match else 40.0
    if not active_context_tags:
        return base_cat_score

    matched_tags = match_dish_context_tags(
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


def compute_budget_multiplier(
    price: float,
    budget_ceiling: Optional[float],
    user_budget_type: str,
) -> float:
    """Hệ số ngân sách: thưởng 1.05 nếu nằm trong trần tiết kiệm/vừa phải, kéo xuống tối thiểu 0.40 khi vượt trần."""
    if budget_ceiling is None:
        return 1.0
    if budget_ceiling <= 0:
        raise ValueError(f"budget_ceiling must be > 0, got {budget_ceiling}")
    if price <= budget_ceiling:
        return 1.05 if user_budget_type in ("budget", "moderate") else 1.0
    return max(0.40, 1.0 - 0.60 * ((price - budget_ceiling) / budget_ceiling))


def compute_seasonal_bonus(
    main_seasons: Set[int],
    current_season_id: Optional[int],
    category_id: Optional[int],
    season_category_ids: Set[int],
    bonuses_cfg: Optional[Dict[str, float]] = None,
) -> Tuple[float, bool]:
    """Điểm thưởng theo mùa: đúng mùa (+4.5), quanh năm (+1.5), theo danh mục (+2.0)."""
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


def compute_opinion_bonus(score: int) -> float:
    """Điểm thưởng theo mức quan tâm: dưới 100 là 0, từ 100 trở lên tăng dần từ 3.0 đến 6.0."""
    if score < 100:
        return 0.0
    return 3.0 + 3.0 * (1.0 - math.exp(-(score - 100) / 20.0))


def compute_trust_boost(
    r_info: RestaurantInfoDict,
    bonuses_cfg: Optional[Dict[str, float]] = None,
) -> float:
    """Điểm uy tín quán: cộng khi có ATTP, tài trợ, đánh giá cao; trừ khi đánh giá thấp."""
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


def resolve_budget_ceiling(
    budget_range: Optional[str],
    ceilings_map: Optional[Dict[str, float]] = None,
) -> Optional[float]:
    """Đổi mức ngân sách (tiết kiệm / vừa phải / cao cấp) sang trần giá VNĐ."""
    if budget_range is None:
        return None
    if not isinstance(budget_range, str):
        raise TypeError(f"budget_range must be str or None, got {type(budget_range).__name__}")
    key = normalize_text(budget_range).casefold()
    source = ceilings_map or BUDGET_CEILING_MAP
    return source.get(key) if key else None


def resolve_budget_band(budget_range: Optional[str]) -> Tuple[str, Tuple[float, float]]:
    """Lấy mã mức ngân sách và khoảng giá (thấp nhất, cao nhất)."""
    if budget_range is None:
        return ("default", DEFAULT_BUDGET_BAND)
    if not isinstance(budget_range, str):
        raise TypeError(f"budget_range must be str or None, got {type(budget_range).__name__}")
    key = normalize_text(budget_range).casefold()
    if not key or key not in BUDGET_BAND_MAP:
        return ("default", DEFAULT_BUDGET_BAND)
    return (key, BUDGET_BAND_MAP[key])


def is_valid_positive_price(price: object) -> bool:
    """Kiểm tra giá món là số dương hợp lệ."""
    return (
        isinstance(price, (int, float))
        and not isinstance(price, bool)
        and math.isfinite(float(price))
        and float(price) > 0.0
    )


def price_in_budget_band(price: float, band_key: str) -> bool:
    """Kiểm tra giá món có nằm trong khoảng giá chuẩn của mức ngân sách không."""
    if band_key == "budget":
        return 0.0 < price <= 40000.0
    if band_key == "moderate":
        return 40000.0 <= price <= 80000.0
    if band_key == "premium":
        return 80000.0 < price <= 300000.0
    return 0.0 < price <= 50000.0


def get_season_affinity_categories(season_code: Optional[str]) -> Set[int]:
    """Lấy danh sách mã nhóm món ưu tiên theo mùa."""
    if not season_code:
        return set()
    return set(SEASON_AFFINITY_MAP.get(str(season_code).strip().lower(), set()))


# Các bộ chấm điểm từng tiêu chí

class TimeScorer:
    """Chấm điểm món ăn có hợp khung giờ hiện tại không."""

    name = "time"

    def __init__(self, weight: float = 0.20) -> None:
        if weight < 0:
            raise ValueError("weight must be >= 0")
        self.weight = weight

    def score(self, candidate: Mapping[str, object], context: Mapping[str, object]) -> float:
        """Tính điểm đúng bữa."""
        raw_mt = candidate.get("meal_types")
        meal_types = [str(m) for m in raw_mt] if isinstance(raw_mt, Sequence) and not isinstance(raw_mt, (str, bytes)) else []
        return compute_time_score(meal_types, str(context.get("match_code") or ""))


class NutritionScorer:
    """Chấm điểm món ăn có hợp lượng calo mục tiêu không."""

    name = "nutrition"

    def __init__(self, weight: float = 0.25) -> None:
        if weight < 0:
            raise ValueError("weight must be >= 0")
        self.weight = weight

    def score(self, candidate: Mapping[str, object], context: Mapping[str, object]) -> float:
        """Tính điểm dinh dưỡng theo calo món và mục tiêu bữa."""
        raw_cal = candidate.get("calories")
        calories = raw_cal if isinstance(raw_cal, int) and not isinstance(raw_cal, bool) else None
        raw_target = context.get("target_meal_cal")
        target_cal = float(raw_target) if isinstance(raw_target, (int, float)) and not isinstance(raw_target, bool) else 0.0
        return compute_nutrition_score(
            calories,
            target_cal,
            str(context.get("effective_goal") or "maintain"),
        )


class DistanceScorer:
    """Chấm điểm theo khoảng cách tới quán (càng gần điểm càng cao)."""

    name = "distance"

    def __init__(self, weight: float = 0.20) -> None:
        if weight < 0:
            raise ValueError("weight must be >= 0")
        self.weight = weight

    def score(self, candidate: Mapping[str, object], context: Mapping[str, object]) -> float:
        """Tính điểm khoảng cách."""
        raw_dist = candidate.get("distance_km", 0.0)
        dist = float(raw_dist) if isinstance(raw_dist, (int, float)) and not isinstance(raw_dist, bool) else 0.0
        return compute_distance_score(dist)


class WeatherScorer:
    """Chấm điểm món ăn có hợp thời tiết hiện tại không."""

    name = "weather"

    def __init__(self, weight: float = 0.20) -> None:
        if weight < 0:
            raise ValueError("weight must be >= 0")
        self.weight = weight

    def score(self, candidate: Mapping[str, object], context: Mapping[str, object]) -> float:
        """Tính điểm thời tiết cho món ăn."""
        raw_w_cats = context.get("weather_category_ids")
        w_cats: Set[int] = {c for c in raw_w_cats if isinstance(c, int)} if isinstance(raw_w_cats, Set) else set()
        raw_active = context.get("active_context_tags")
        active_tags: List[str] = (
            [str(t) for t in raw_active]
            if isinstance(raw_active, Sequence) and not isinstance(raw_active, (str, bytes))
            else []
        )
        raw_norm = context.get("norm_context_tags")
        norm_tags: Set[str] = {str(t) for t in raw_norm} if isinstance(raw_norm, Set) else set()
        raw_blend = context.get("category_blend_pct", 0.65)
        blend_pct = float(raw_blend) if isinstance(raw_blend, (int, float)) and not isinstance(raw_blend, bool) else 0.65
        raw_rules = context.get("tag_keyword_rules")
        rules: Optional[Dict[str, List[str]]] = None
        if isinstance(raw_rules, Mapping):
            rules = {
                str(k): [str(kw) for kw in v]
                for k, v in raw_rules.items()
                if isinstance(v, Sequence) and not isinstance(v, (str, bytes))
            }
        dish_target: Dict[str, object] = candidate if isinstance(candidate, dict) else dict(candidate)
        return compute_weather_score(
            dish_target,
            w_cats,
            active_tags,
            norm_tags,
            category_blend_pct=blend_pct,
            tag_keyword_rules=rules,
        )


class PersonalScorer:
    """Chấm điểm theo gu cá nhân (món đã thả tim, nhóm món thích, chế độ ăn)."""

    name = "personal"

    def __init__(self, weight: float = 0.15) -> None:
        if weight < 0:
            raise ValueError("weight must be >= 0")
        self.weight = weight

    def score(self, candidate: Mapping[str, object], context: Mapping[str, object]) -> float:
        """Tính điểm gu cá nhân cho món ăn."""
        raw_fav = context.get("favourite_dish_ids")
        fav_ids: Set[int] = {x for x in raw_fav if isinstance(x, int)} if isinstance(raw_fav, Set) else set()
        raw_exp = context.get("explicit_category_ids")
        exp_ids: Set[int] = {x for x in raw_exp if isinstance(x, int)} if isinstance(raw_exp, Set) else set()
        raw_imp = context.get("implicit_category_ids")
        imp_ids: Set[int] = {x for x in raw_imp if isinstance(x, int)} if isinstance(raw_imp, Set) else set()
        raw_diet = context.get("user_dietary")
        user_dietary: List[str] = (
            [str(p) for p in raw_diet]
            if isinstance(raw_diet, Sequence) and not isinstance(raw_diet, (str, bytes))
            else []
        )
        pts, _, _, _ = compute_personal_score(dict(candidate), fav_ids, exp_ids, imp_ids, user_dietary)
        return pts


class CompositeScorer:
    """Gộp điểm từ danh sách các bộ chấm điểm thành phần."""

    def __init__(self, scorers: Sequence[RecommendationScorer]) -> None:
        self._scorers = list(scorers)

    def evaluate(
        self,
        candidate: Mapping[str, object],
        context: Mapping[str, object],
    ) -> Tuple[float, List[ScoreContribution]]:
        """Tính tổng điểm có trọng số và trả về điểm chi tiết của từng tiêu chí."""
        contributions: List[ScoreContribution] = []
        total = 0.0
        for scorer in self._scorers:
            raw = scorer.score(candidate, context)
            contrib = ScoreContribution(name=scorer.name, raw_score=raw, weight=scorer.weight)
            contributions.append(contrib)
            total += contrib.weighted_score
        return total, contributions
