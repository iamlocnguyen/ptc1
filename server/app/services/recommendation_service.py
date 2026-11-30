import os
import re
import random
import math
import unicodedata
from collections import defaultdict
from datetime import datetime, time
from typing import List, Optional, Tuple, Dict, Any, Set, Sequence
from zoneinfo import ZoneInfo
from sqlalchemy import text, select, and_
from sqlalchemy.orm import Session

from server.app.models.user import User
from server.app.models.favourite_dish import FavouriteDish
from server.app.models.opinion import Opinion
from server.app.models.ingredient import DishIngredient, Ingredient
from server.app.models.weather import Weather
from server.app.models.category import Category
from server.app.models.context_rule import ContextRule
from server.app.services.season_service import SeasonService
from server.app.core.weather_food_rules import (
    classify_food_categories,
    describe_weather_context,
)
from server.app.schemas.recommendation import (
    ContextInfo,
    FeaturedDishInfo,
    RecommendationDetail,
    RecommendedRestaurant,
    ContextualRecommendationResponse,
    LuckyPickResponse,
    CuratedHubResponse,
)

from server.app.services.recommendation_constants import (
    MEAL_PERIOD_CONFIG,
    VALID_ALLERGENS,
    ALLERGEN_ALIASES,
    ALLERGEN_GROUPS,
    NAME_ALLERGEN_REGEX,
    DISCLAIMER_TEXT,
)


def normalize_text(text_val: Optional[str]) -> str:
    if not text_val:
        return ""
    return unicodedata.normalize("NFC", str(text_val)).strip()


def expand_allergies(user_allergies: Optional[Sequence[str]]) -> Tuple[List[str], List[str]]:
    """Chuẩn hóa NFC, ánh xạ alias UI và bung dị ứng 2 pha không lặp.

    Mục đích:
        Đồng bộ các nhãn dị ứng người dùng chọn từ UI Mobile (vd `"Sữa bò"`, `"Bột mì"`)
        sang nhãn chuẩn của CARS (`"Sữa"`, `"Gluten"`) trước khi bung nhóm cha-con, đảm bảo
        cả 3 lớp lọc (SQL `allergens`, `NAME_ALLERGEN_REGEX`, `dish_ingredients`) đều kích hoạt.
    Tham số:
        user_allergies: Danh sách chuỗi dị ứng của người dùng (cho phép `None` hoặc rỗng).
    Trả về:
        Tuple `(expanded_allergies, unverified_allergies)` đã loại trùng và sắp xếp ổn định.
    Lỗi:
        TypeError: Khi `user_allergies` không phải chuỗi danh sách hợp lệ (vd truyền `str`/`int`)
                   hoặc chứa phần tử không phải chuỗi (`int`, `bool`, `dict`...).
    """
    if user_allergies is None:
        return [], []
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

    # Giữ cả nhãn gốc (vd "Sữa bò") lẫn nhãn chuẩn sau alias (vd "Sữa") để khớp mọi bản ghi DB cũ/mới
    canonical_roots: Set[str] = set(declared)
    for item in declared:
        if item in ALLERGEN_ALIASES:
            canonical_roots.add(ALLERGEN_ALIASES[item])

    out: Set[str] = set(canonical_roots)
    # Pha 1: Nhãn cha (kể cả qua alias như "Sữa bò" -> "Sữa") bung toàn bộ nhãn con của nhóm
    for group, members in ALLERGEN_GROUPS.items():
        if group in canonical_roots:
            out.update(members)
    # Pha 2: Nhãn con riêng lẻ (vd chỉ chọn "Phô mai") chỉ kéo thêm nhãn cha trực tiếp, tránh chặn lan sang anh em khác
    for group, members in ALLERGEN_GROUPS.items():
        if out & set(members):
            out.add(group)

    unverified = sorted(
        a for a in declared
        if a not in VALID_ALLERGENS and ALLERGEN_ALIASES.get(a, a) not in VALID_ALLERGENS
    )
    return sorted(out), unverified


def get_current_period_info(now_time: time) -> dict:
    t = now_time.hour * 60 + now_time.minute
    for key, match_code, name, time_range, s_min, e_min, ratio, fb_cal in MEAL_PERIOD_CONFIG:
        if key == "late_night":
            if t >= 23 * 60 or t < 6 * 60:
                return {
                    "key": key, "match_code": match_code, "name": name,
                    "time_range": time_range, "ratio": ratio, "fallback_cal": fb_cal
                }
        else:
            if s_min <= t < e_min:
                return {
                    "key": key, "match_code": match_code, "name": name,
                    "time_range": time_range, "ratio": ratio, "fallback_cal": fb_cal
                }
    return {
        "key": "snack", "match_code": "snack", "name": "Bữa xế",
        "time_range": "14:00 - 17:00", "ratio": 0.10, "fallback_cal": 250
    }


def _current_vn_datetime() -> datetime:
    """Trả về thời gian thực tại Việt Nam; hỗ trợ neo mốc giờ xác định khi chạy môi trường demo/test cô lập."""
    fixed_iso = os.environ.get("PTC1_DEMO_ISO_NOW", "").strip()
    if fixed_iso:
        try:
            dt = datetime.fromisoformat(fixed_iso)
            vn_tz = ZoneInfo("Asia/Ho_Chi_Minh")
            return dt.astimezone(vn_tz) if dt.tzinfo is not None else dt.replace(tzinfo=vn_tz)
        except ValueError:
            pass
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))


def is_valid_profile(user: Optional[User]) -> bool:
    if not user:
        return False
    if not (user.height_cm and user.weight_kg and user.birth_year and user.gender):
        return False
    now_year = _current_vn_datetime().year
    age = now_year - user.birth_year
    if not (100.0 <= user.height_cm <= 230.0):
        return False
    if not (25.0 <= user.weight_kg <= 250.0):
        return False
    if not (10 <= age <= 100):
        return False
    gender_norm = normalize_text(user.gender).casefold()
    if gender_norm not in ("male", "female", "nam", "nữ", "nu"):
        return False
    return True


def calculate_tdee(user: User) -> float:
    now_year = _current_vn_datetime().year
    age = now_year - user.birth_year
    gender_norm = normalize_text(user.gender).casefold()

    if gender_norm in ("male", "nam"):
        bmr = 10 * user.weight_kg + 6.25 * user.height_cm - 5 * age + 5
    else:
        bmr = 10 * user.weight_kg + 6.25 * user.height_cm - 5 * age - 161

    pal_map = {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "active": 1.725,
        "very_active": 1.9,
    }
    pal = pal_map.get(normalize_text(user.activity_level).casefold(), 1.375)
    return bmr * pal


def clamp(val: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, val))


def format_distance(dist_km: float) -> str:
    if dist_km < 1.0:
        return f"{int(round(dist_km * 1000))}m"
    return f"{dist_km:.1f} km"


def compute_overall_rating(admin_rating: Optional[float], rating: Optional[float]) -> Optional[float]:
    """
    Tính điểm tổng hợp (overall_rating) kết hợp giữa admin_rating và rating:
    - Trọng số 60% Thẩm định Admin + 40% Đánh giá cộng đồng khi có cả hai.
    - Khi chỉ có 1 trong 2: Lấy điểm của nguồn có sẵn.
    - Khi không có điểm nào: Trả về None.
    """
    if admin_rating is not None and rating is not None:
        return round(0.6 * float(admin_rating) + 0.4 * float(rating), 1)
    if admin_rating is not None:
        return round(float(admin_rating), 1)
    if rating is not None:
        return round(float(rating), 1)
    return None


def _matches_weather_condition(rule_weather: str, current_cond: str) -> bool:
    """Kiểm tra trạng thái thời tiết hiện tại có khớp với điều kiện của luật hay không."""
    rw = normalize_text(rule_weather).lower()
    cw = normalize_text(current_cond).lower()
    if not rw or not cw:
        return False
    if cw in rw or "bất kỳ" in rw:
        return True
    keyword_groups = (
        ("mưa", "rain", "drizzle", "shower", "storm", "thunder"),
        ("nắng", "sunny", "clear", "oi"),
        ("nồm", "ẩm", "humid", "sương"),
        ("mát", "cloud", "cool", "gió"),
        ("lạnh", "rét", "cold", "freez"),
    )
    return any(any(k in cw for k in grp) and any(k in rw for k in grp) for grp in keyword_groups)


def get_active_context_tags(
    db: Session,
    temp: Optional[float],
    period_name: str,
    weather_condition: Optional[str] = None,
) -> List[str]:
    """Lấy danh sách suggested_tags từ bảng context_rules khớp với nhiệt độ, buổi ăn và thời tiết."""
    try:
        t = float(temp) if temp is not None else 24.0
        from sqlalchemy.orm import joinedload
        rules = db.execute(
            select(ContextRule).options(joinedload(ContextRule.meal_type_ref)).where(ContextRule.is_active == True)
        ).scalars().all()
        if not rules:
            return []

        temp_rules = [r for r in rules if r.min_temp <= t <= r.max_temp]
        if not temp_rules:
            return []

        p_lower = normalize_text(period_name).lower()
        meal_core = p_lower.replace("bữa ", "").strip()
        cond_str = weather_condition.strip() if isinstance(weather_condition, str) else ""

        best_rule = None
        best_score = -1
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
            if score > best_score:
                best_score = score
                best_rule = r

        if best_rule is not None:
            return best_rule.suggested_tags or []
    except Exception:
        pass
    return []



class RecommendationService:
    # Điểm thưởng có kiểm soát cho món best_seller sau khi lọc cứng & chấm điểm ngữ cảnh CARS
    BEST_SELLER_BONUS: float = 4.5

    # Trần ngân sách chuẩn hóa khớp 100% với 3 mức trên OnboardingSurveyDialog:
    # budget ("Dưới 40k"), moderate ("40k - 80k"), premium ("Trên 80k")
    BUDGET_CEILING_MAP: Dict[str, float] = {
        "budget": 40000.0,
        "moderate": 80000.0,
        "premium": 300000.0,
    }
    BUDGET_BAND_MAP: Dict[str, Tuple[float, float]] = {
        "budget": (0.0, 40000.0),
        "moderate": (40000.0, 80000.0),
        "premium": (80000.01, 300000.0),
    }
    DEFAULT_BUDGET_BAND: Tuple[float, float] = (0.0, 50000.0)

    @staticmethod
    def resolve_budget_ceiling(budget_range: Optional[str]) -> Optional[float]:
        """Ánh xạ mã ngân sách người dùng sang mức giá trần (VNĐ) chuẩn hóa toàn hệ thống.

        Mục đích:
            Đảm bảo một nguồn sự thật duy nhất giữa khảo sát Onboarding trên Mobile và cả hai
            luồng gợi ý (`get_contextual_recommendations`, `get_curated_hub`).
        Tham số:
            budget_range: Chuỗi mã ngân sách (`"budget"`, `"moderate"`, `"premium"`) hoặc `None`.
        Trả về:
            Giá trần kiểu `float` (VNĐ), hoặc `None` nếu người dùng chưa cấu hình / mã không khớp.
        Lỗi:
            TypeError: Khi `budget_range` truyền vào không phải `str` hoặc `None` (ví dụ `bool`, `int`).
        """
        if budget_range is None:
            return None
        if not isinstance(budget_range, str):
            raise TypeError(f"budget_range must be str or None, got {type(budget_range).__name__}")
        key = normalize_text(budget_range).casefold()
        if not key:
            return None
        return RecommendationService.BUDGET_CEILING_MAP.get(key)

    @staticmethod
    def resolve_budget_band(budget_range: Optional[str]) -> Tuple[str, Tuple[float, float]]:
        """Chuẩn hóa mã `budget_range` sang `(band_key, (min_price, max_price))` cho cụm Bữa Ăn Tiết Kiệm.

        Mục đích:
            Dùng chung một bảng biên giá cho luồng cá nhân hóa cụm `budget_picks`:
            `budget` (`<= 40k`), `moderate` (`40k..80k`), `premium` (`> 80k..300k`),
            và `default` (`<= 50k`) khi `None`, chuỗi rỗng hoặc mã lạ.
        Lỗi:
            TypeError: Khi `budget_range` không phải `str` hoặc `None`.
        """
        if budget_range is None:
            return ("default", RecommendationService.DEFAULT_BUDGET_BAND)
        if not isinstance(budget_range, str):
            raise TypeError(f"budget_range must be str or None, got {type(budget_range).__name__}")
        key = normalize_text(budget_range).casefold()
        if not key or key not in RecommendationService.BUDGET_BAND_MAP:
            return ("default", RecommendationService.DEFAULT_BUDGET_BAND)
        return (key, RecommendationService.BUDGET_BAND_MAP[key])

    @staticmethod
    def match_dish_context_tags(dish: Dict[str, Any], active_context_tags: Sequence[str]) -> Set[str]:
        """Đối chiếu từ khóa ngữ cảnh `active_context_tags` với thẻ `tags`, `dietary_tags` và tên món ăn.

        Mục đích:
            Kể cả khi bản ghi món ăn trong DB chưa gắn thủ công mảng `dishes.tags`, hệ thống vẫn nhận diện
            chính xác đặc tính nhiệt/chế biến từ `dietary_tags` và tên món thực tế (ví dụ món nước phở/bún/canh
            khớp `'nước'`/`'nóng'`, món nướng/lẩu/đậm đà khớp trực tiếp từ khóa luật ngữ cảnh CARS).
        Tham số:
            dish: Dict thông tin món ăn ứng viên (`name`, `tags`, `dietary_tags`).
            active_context_tags: Danh sách từ khóa ngữ cảnh đang kích hoạt từ `context_rules`.
        Trả về:
            Tập hợp các từ khóa ngữ cảnh (lowercase NFC) mà món ăn thực sự thỏa mãn.
        Lỗi:
            TypeError: Khi `dish` không phải `dict`.
        """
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

        soup_indicators = ("phở", "bún", "miến", "mì nước", "mì vằn thắn", "canh", "súp", "cháo", "hủ tiếu", "lẩu")
        warm_indicators = (*soup_indicators, "nóng", "hấp", "nướng", "rim", "kho", "hầm", "sốt", "chảo")
        light_indicators = ("hấp", "luộc", "cuốn", "canh", "chay", "thanh mát", "tươi", "salad", "nộm", "gỏi", "bún")
        filling_indicators = ("cơm", "xôi", "bánh mì", "phở", "bún", "mì", "suất")
        cool_sweet_indicators = ("chè", "trà", "cà phê", "sinh tố", "nước ép", "sữa chua", "kem", "đá", "mát")
        snack_indicators = ("ăn vặt", "bánh tráng", "nem", "ốc", "há cảo", "xíu mại", "ram", "khoai", "chéo")

        for ctx_tag in norm_context:
            if ctx_tag in matched:
                continue
            if dish_name_lower and ctx_tag in dish_name_lower:
                matched.add(ctx_tag)
            elif ctx_tag == "nước" and dish_name_lower and any(kw in dish_name_lower for kw in soup_indicators):
                matched.add(ctx_tag)
            elif ctx_tag in ("nóng", "ấm bụng", "ấm") and dish_name_lower and any(kw in dish_name_lower for kw in warm_indicators):
                matched.add(ctx_tag)
            elif ctx_tag == "thanh đạm" and dish_name_lower and any(kw in dish_name_lower for kw in light_indicators):
                matched.add(ctx_tag)
            elif ctx_tag == "no lâu" and dish_name_lower and any(kw in dish_name_lower for kw in filling_indicators):
                matched.add(ctx_tag)
            elif ctx_tag in ("lạnh", "giải nhiệt", "ngọt") and dish_name_lower and any(kw in dish_name_lower for kw in cool_sweet_indicators):
                matched.add(ctx_tag)
            elif ctx_tag == "ăn vặt" and dish_name_lower and any(kw in dish_name_lower for kw in snack_indicators):
                matched.add(ctx_tag)
            elif ctx_tag == "bình dân" and numeric_price is not None and 0 < numeric_price <= 55000.0:
                matched.add(ctx_tag)
        return matched

    @staticmethod
    def _select_diverse_contextual_items(
        scored_restaurants: List[Dict[str, Any]],
        target_min: int = 6,
    ) -> List[Dict[str, Any]]:
        """Chọn danh sách quán gợi ý đa dạng hóa cả danh mục (`category_id`) lẫn món đặc trưng (`featured_dish`).

        Mục đích:
            Ngăn chặn hiện tượng 2 quán thuộc cùng chủ đề thực đơn (có cùng tên món chủ lực như
            `Sườn non heo rim mắm tỏi đậm đà`) xuất hiện sát nhau trên Trang chủ, đồng thời vẫn tự động
            nới lỏng an toàn nếu tập dữ liệu nhỏ (`< target_min`).
        Tham số:
            scored_restaurants: Danh sách dict quán đã sắp xếp giảm dần theo `score`.
            target_min: Số lượng quán tối thiểu cần đạt trước khi dừng nới lỏng (>= 1).
        Trả về:
            Danh sách dict quán đã lọc đa dạng, bảo toàn thứ tự điểm số trong từng pha.
        """
        if not scored_restaurants:
            return []
        min_needed = max(1, int(target_min))
        chosen: List[Dict[str, Any]] = []
        chosen_r_ids: Set[int] = set()
        seen_dish_keys: Set[str] = set()
        cat_counts: Dict[int, int] = {}

        # Pha 1: Tối đa 2 quán / danh mục VÀ không trùng tên món đặc trưng
        # Pha 2: Nới lên 3 quán / danh mục nhưng VẪN giữ không trùng tên món đặc trưng
        # Pha 3: Fallback thêm các quán còn lại nếu tổng số ứng viên quá ít (< min_needed)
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

    # Ánh xạ 4 mùa chuẩn khớp 10 danh mục gốc của CategoryService.seed_default_categories:
    # 1=Phở/Bún, 2=Cơm/Xôi, 3=Bánh mì, 4=Bánh truyền thống & Món cuốn, 5=Lẩu & Nướng,
    # 6=Ốc & Quán lai rai, 7=Đồ ăn vặt, 8=Chè & Tráng miệng, 9=Cà phê & Đồ uống, 10=Chay & Thực dưỡng
    SEASON_AFFINITY_MAP: Dict[str, Set[int]] = {
        "spring": {1, 4, 10},   # Phở/Bún, Bánh truyền thống & Món cuốn, Chay/Thanh đạm
        "summer": {8, 9, 10},   # Chè/Tráng miệng, Cà phê & Thức uống giải khát, Chay/Thanh đạm
        "autumn": {1, 2, 4},    # Phở/Bún, Cơm/Xôi, Bánh truyền thống & Món cuốn
        "winter": {1, 5, 6},    # Món nước nóng, Lẩu & Nướng, Ốc & Quán lai rai
    }

    @staticmethod
    def get_season_affinity_categories(season_code: Optional[str]) -> Set[int]:
        """Trả về tập category_id ưu tiên theo mã mùa (chuẩn hóa khoảng trắng & hoa/thường, fallback an toàn)."""
        if not season_code:
            return set()
        normalized = str(season_code).strip().lower()
        return set(RecommendationService.SEASON_AFFINITY_MAP.get(normalized, set()))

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
        """Kiểm tra mức giá nằm trong dải ngân sách chuẩn của `band_key`."""
        if band_key == "budget":
            return 0.0 < price <= 40000.0
        if band_key == "moderate":
            return 40000.0 <= price <= 80000.0
        if band_key == "premium":
            return 80000.0 < price <= 300000.0
        return 0.0 < price <= 50000.0

    @staticmethod
    def _build_dish_badges_and_explanation(
        d: Dict[str, Any],
        r_info: Dict[str, Any],
        period_info: Dict[str, Any],
        season_name: Optional[str],
    ) -> Tuple[List[str], str]:
        """Sinh huy hiệu và lời giải thích đồng bộ cho một món ăn bất kỳ của quán."""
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
        """Chuyển đổi dict ứng viên nội bộ thành bản sao `RecommendedRestaurant` mới."""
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
            image_url=r.get("image_url"),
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
        """Chạy truy vấn không gian & chấm điểm CARS một lần, dùng chung cho `/contextual` và `/curated-hub`."""
        # Thời gian địa phương Việt Nam
        now_local = _current_vn_datetime()
        now_time = now_local.time()
        period_info = get_current_period_info(now_time)

        # 1. Xác định hồ sơ người dùng (Native user_id)
        user: Optional[User] = None
        guest_notice: Optional[str] = None
        if user_id:
            user = db.get(User, user_id)
        if not user:
            guest_notice = "Đăng nhập và cập nhật hồ sơ sức khỏe để nhận gợi ý chính xác theo thể trạng & tự động lọc dị ứng."

        # 2. Xử lý Dị ứng (Allergens)
        raw_allergies = (user.allergies if user else []) or []
        expanded_allergies, unverified_allergies = expand_allergies(raw_allergies)

        # 3. Xử lý Độ cay & Chế độ ăn chay (Dietary)
        spicy_tolerance_map = {"none": 0, "mild": 1, "medium": 2, "hot": 3}
        spicy_max = None
        if user and user.spicy_tolerance:
            spicy_max = spicy_tolerance_map.get(normalize_text(user.spicy_tolerance).casefold(), 3)

        user_dietary = [normalize_text(p).casefold() for p in (user.dietary_preferences if user else []) or []]
        is_vegan = any(p in ("vegan", "thuần chay") for p in user_dietary)
        is_vegetarian = is_vegan or any(p in ("vegetarian", "ăn chay", "chay") for p in user_dietary)

        # 4. Tính toán Nhu cầu Calo bữa ăn (TargetMealCalo)
        effective_goal = "maintain"
        target_meal_cal = float(period_info["fallback_cal"])

        if is_valid_profile(user):
            bmi = user.weight_kg / ((user.height_cm / 100.0) ** 2)
            goal_raw = normalize_text(user.target_goal).casefold()
            effective_goal = goal_raw if goal_raw in ("maintain", "lose_weight", "gain_muscle", "eat_healthy") else "maintain"

            # Safe Guard Mode cho người gầy (BMI < 18.5)
            if bmi < 18.5 and effective_goal == "lose_weight":
                effective_goal = "maintain"

            tdee = calculate_tdee(user)
            # Điều chỉnh theo goal
            if effective_goal == "lose_weight":
                tdee *= 0.85
            elif effective_goal == "gain_muscle":
                tdee *= 1.10

            target_meal_cal = tdee * period_info["ratio"]

        target_min_display = int(round(target_meal_cal * 0.85))
        target_max_display = int(round(target_meal_cal * 1.15))
        goal_text = f" ({user.activity_level})" if user and user.activity_level else ""
        target_cal_display = f"{target_min_display} - {target_max_display} kcal{goal_text}"

        # 5. Xử lý Thời tiết đa chiều (Nhiệt độ, Độ ẩm, Cường độ mưa, Trạng thái, Mùa)
        if temp is not None and not (-10.0 <= temp <= 50.0):
            temp = None
        if humidity is not None and not (0.0 <= humidity <= 100.0):
            humidity = None
        if precipitation is not None and not (0.0 <= precipitation <= 500.0):
            precipitation = None

        # Xác định mùa hiện tại (giờ Việt Nam) & danh mục món có độ hợp mùa cao
        current_season = None
        try:
            current_season = SeasonService.get_season_by_date(db, now_local.month, now_local.day)
        except Exception:
            current_season = None
        season_name = current_season.name if current_season else None
        season_code = (current_season.code or "").strip().lower() if current_season else ""
        season_category_ids: Set[int] = RecommendationService.get_season_affinity_categories(season_code)

        # Snapshot tương thích ngược cho mã thời tiết cũ (hot/cold/rainy/mild)
        legacy_snapshots: Dict[str, Dict[str, Any]] = {
            "hot": {"temp": 34.0, "humidity": 65.0, "precipitation": 0.0, "condition": "SUNNY"},
            "cold": {"temp": 15.0, "humidity": 70.0, "precipitation": 0.0, "condition": "CLOUDY"},
            "rainy": {"temp": 23.0, "humidity": 88.0, "precipitation": 4.0, "condition": "MODERATE_RAIN"},
            "mild": {"temp": 24.0, "humidity": 65.0, "precipitation": 0.0, "condition": "PARTLY_CLOUDY"},
        }
        code_norm = weather_code.strip().casefold() if isinstance(weather_code, str) else ""
        snap = legacy_snapshots.get(code_norm, {})

        eff_temp = temp if temp is not None else snap.get("temp")
        eff_humidity = humidity if humidity is not None else snap.get("humidity")
        eff_precip = precipitation if precipitation is not None else snap.get("precipitation", 0.0)
        eff_cond = condition if (isinstance(condition, str) and condition.strip()) else snap.get("condition")

        # Xác định mã nhãn số `weather_label` (0..14) từ tham số truyền vào / DB / chuẩn hóa cụm từ API
        from server.app.core.weather_encoder import (
            get_weather_label_name,
            normalize_to_db_condition,
            predict_weather_label,
        )

        effective_weather_label: Optional[int] = weather_label
        if effective_weather_label is None and code_norm:
            weather_row = db.scalar(select(Weather).where(Weather.code == code_norm))
            if weather_row and weather_row.label is not None:
                effective_weather_label = weather_row.label

        if effective_weather_label is None:
            db_cond = normalize_to_db_condition(
                condition=eff_cond,
                precipitation=eff_precip,
            )
            effective_weather_label = predict_weather_label(
                temperature=eff_temp if eff_temp is not None else 24.0,
                humidity=eff_humidity if eff_humidity is not None else 70.0,
                precipitation=eff_precip,
                condition=db_cond,
                season=season_code or None,
                hour=now_local.hour,
            )

        effective_weather_label_name = get_weather_label_name(effective_weather_label)

        # Ưu tiên lấy các danh mục món ăn đã gắn trong bảng category_weather_labels (chuẩn 3NF)
        from server.app.models.weather_label import CategoryWeatherLabel

        db_label_category_ids = list(
            db.scalars(
                select(CategoryWeatherLabel.category_id).where(
                    CategoryWeatherLabel.weather_label_id == effective_weather_label
                )
            ).all()
        )
        if db_label_category_ids:
            weather_category_ids: Set[int] = set(db_label_category_ids)
        else:
            # Fallback sang Rule Engine nếu DB chưa seed `categories.weather_labels`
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

        weather_desc = describe_weather_context(
            temperature=eff_temp,
            humidity=eff_humidity,
            precipitation=eff_precip,
            condition=eff_cond,
        )

        # Lấy từ khóa ngữ cảnh từ bảng context_rules khớp nhiệt độ & buổi trong ngày
        active_context_tags = get_active_context_tags(
            db=db,
            temp=eff_temp,
            period_name=period_info.get("name", ""),
            weather_condition=eff_cond,
        )

        # 6. Tải sở thích cá nhân của User (Favourited, Explicit, Implicit)
        favourite_dish_ids: Set[int] = set()
        explicit_category_ids: Set[int] = set()
        implicit_category_ids: Set[int] = set()
        opinion_scores: Dict[int, int] = {}

        if user:
            # Thả tim
            fav_dishes = db.scalars(select(FavouriteDish.dish_id).where(FavouriteDish.user_id == user.id)).all()
            favourite_dish_ids = set(fav_dishes)

            # Categories & điểm quan tâm từ bảng opinion (chuẩn 3NF)
            opts = db.scalars(select(Opinion).where(Opinion.user_id == user.id)).all()
            for opt in opts:
                opinion_scores[opt.category_id] = max(opinion_scores.get(opt.category_id, 0), opt.score or 0)
                if not opt.hide or (opt.score or 0) >= 100:
                    explicit_category_ids.add(opt.category_id)
                else:
                    if opt.category_id not in explicit_category_ids:
                        implicit_category_ids.add(opt.category_id)

        # 7. TẦNG 1: TRUY VẤN SQL POSTGIS LỌC QUÁN & MÓN AN TOÀN
        is_guest = (user is None)
        # Bán kính tìm kiếm: Khách mặc định 5.0 km (5000m theo yêu cầu), User đã đăng nhập 15.0 km (15000m)
        search_radius_m = 5000.0 if is_guest else 15000.0

        sql_query = text("""
        WITH nearby_restaurants AS (
            SELECT r.id, r.name, r.address, r.phone, r.latitude, r.longitude,
                   r.open_time, r.close_time, r.is_sponsor, r.service_licenses, r.rating, r.admin_rating, r.image_url,
                   ST_Distance(r.location, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography) / 1000.0 AS distance_km
            FROM restaurants r
            WHERE r.is_active = TRUE
              AND ST_DWithin(r.location, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography, :search_radius)
              AND (:is_guest = FALSE OR r.is_sponsor = TRUE)
              AND (
                  (r.open_time IS NULL AND r.close_time IS NULL) OR (r.open_time = r.close_time)
                  OR (
                      (
                          (r.open_time < r.close_time AND CAST(:now_time AS time) BETWEEN r.open_time AND r.close_time)
                          OR (r.open_time > r.close_time AND (CAST(:now_time AS time) >= r.open_time OR CAST(:now_time AS time) <= r.close_time))
                      )
                      AND ((EXTRACT(EPOCH FROM (r.close_time - CAST(:now_time AS time))) / 60)::int + 1440) % 1440 >= 30
                  )
              )
              AND EXISTS (
                  SELECT 1 FROM dishes d2
                  WHERE d2.restaurant_id = r.id AND d2.is_available = TRUE
                    AND (CAST(:spicy_max AS int) IS NULL OR d2.spicy_level <= CAST(:spicy_max AS int))
                    AND (
                        :is_vegetarian = FALSE 
                        OR ('Món chay' = ANY(d2.dietary_tags))
                    )
                    AND (
                        :is_vegan = FALSE 
                        OR (NOT (d2.allergens && ARRAY['Sữa', 'Bơ (sữa)', 'Phô mai', 'Trứng']))
                    )
                    AND (
                        :expanded_allergies_count = 0
                        OR (d2.allergens IS NOT NULL AND NOT (d2.allergens && CAST(:expanded_allergies AS text[])))
                    )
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
               COALESCE((SELECT array_agg(i.name) FROM dish_ingredients di JOIN ingredients i ON i.id = di.ingredient_id WHERE di.dish_id = d.id), '{}'::text[]) as dish_ingredients,
               d.tags as dish_tags,
               d.best_seller as dish_best_seller
        FROM nearby_restaurants nr
        JOIN dishes d ON nr.id = d.restaurant_id
        WHERE d.is_available = TRUE
          AND (CAST(:spicy_max AS int) IS NULL OR d.spicy_level <= CAST(:spicy_max AS int))
          AND (
              :is_vegetarian = FALSE 
              OR ('Món chay' = ANY(d.dietary_tags))
          )
          AND (
              :is_vegan = FALSE 
              OR (NOT (d.allergens && ARRAY['Sữa', 'Bơ (sữa)', 'Phô mai', 'Trứng']))
          )
          AND (
              :expanded_allergies_count = 0
              OR (d.allergens IS NOT NULL AND NOT (d.allergens && CAST(:expanded_allergies AS text[])))
          );
        """)

        params = {
            "lon": lon,
            "lat": lat,
            "now_time": now_time.strftime("%H:%M:%S"),
            "spicy_max": spicy_max,
            "is_vegetarian": is_vegetarian,
            "is_vegan": is_vegan,
            "is_guest": is_guest,
            "search_radius": search_radius_m,
            "expanded_allergies_count": len(expanded_allergies),
            "expanded_allergies": expanded_allergies,
        }

        # Fallback nếu quán đóng cửa đêm muộn / ngoài giờ phục vụ
        sql_fallback = text("""
        WITH nearby_restaurants AS (
            SELECT r.id, r.name, r.address, r.phone, r.latitude, r.longitude,
                   r.open_time, r.close_time, r.is_sponsor, r.service_licenses, r.rating, r.admin_rating, r.image_url,
                   ST_Distance(r.location, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography) / 1000.0 AS distance_km
            FROM restaurants r
            WHERE r.is_active = TRUE
              AND ST_DWithin(r.location, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography, :search_radius)
              AND (:is_guest = FALSE OR r.is_sponsor = TRUE)
              AND EXISTS (
                  SELECT 1 FROM dishes d2
                  WHERE d2.restaurant_id = r.id AND d2.is_available = TRUE
                    AND (CAST(:spicy_max AS int) IS NULL OR d2.spicy_level <= CAST(:spicy_max AS int))
                    AND (
                        :is_vegetarian = FALSE 
                        OR ('Món chay' = ANY(d2.dietary_tags))
                    )
                    AND (
                        :is_vegan = FALSE 
                        OR (NOT (d2.allergens && ARRAY['Sữa', 'Bơ (sữa)', 'Phô mai', 'Trứng']))
                    )
                    AND (
                        :expanded_allergies_count = 0
                        OR (d2.allergens IS NOT NULL AND NOT (d2.allergens && CAST(:expanded_allergies AS text[])))
                    )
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
               COALESCE((SELECT array_agg(i.name) FROM dish_ingredients di JOIN ingredients i ON i.id = di.ingredient_id WHERE di.dish_id = d.id), '{}'::text[]) as dish_ingredients,
               d.tags as dish_tags,
               d.best_seller as dish_best_seller
        FROM nearby_restaurants nr
        JOIN dishes d ON nr.id = d.restaurant_id
        WHERE d.is_available = TRUE
          AND (CAST(:spicy_max AS int) IS NULL OR d.spicy_level <= CAST(:spicy_max AS int))
          AND (
              :is_vegetarian = FALSE 
              OR ('Món chay' = ANY(d.dietary_tags))
          )
          AND (
              :is_vegan = FALSE 
              OR (NOT (d.allergens && ARRAY['Sữa', 'Bơ (sữa)', 'Phô mai', 'Trứng']))
          )
          AND (
              :expanded_allergies_count = 0
              OR (d.allergens IS NOT NULL AND NOT (d.allergens && CAST(:expanded_allergies AS text[])))
          );
        """)

        def execute_query(radius: float):
            p = dict(params)
            p["search_radius"] = radius
            res = db.execute(sql_query, p).fetchall()
            if not res:
                res = db.execute(sql_fallback, p).fetchall()
            return res

        rows = execute_query(search_radius_m)
        # Nếu là khách và trong 5km ít hơn 4 quán sponsor, tự động nới bán kính lên 15km để luôn đủ quán phong phú
        if is_guest and len({r.id for r in rows}) < 4:
            rows = execute_query(15000.0)

        # 8. TẦNG 2: CHẤM ĐIỂM & ĐÁNH GIÁ MÔN PHÁI (Python RAM Processing)
        # Chuẩn bị Regex lọc Heuristic tên món dị ứng
        active_name_regexes: List[re.Pattern] = []
        for allergy_label in expanded_allergies:
            if allergy_label in NAME_ALLERGEN_REGEX:
                active_name_regexes.append(re.compile(NAME_ALLERGEN_REGEX[allergy_label], re.IGNORECASE))

        # Gom nhóm món ăn theo quán
        restaurant_dishes_map: Dict[int, Dict[str, Any]] = {}

        for row in rows:
            dish_name = row.dish_name or ""
            # Lớp 2: Heuristic Name Filter
            is_unsafe_name = False
            for reg in active_name_regexes:
                if reg.search(dish_name):
                    is_unsafe_name = True
                    break
            if is_unsafe_name:
                continue

            # Lớp 3: Kiểm tra trực tiếp danh sách nguyên liệu món ăn trùng với dị ứng của user
            is_unsafe_ingredient = False
            dish_ings = getattr(row, 'dish_ingredients', []) or []
            for ing in dish_ings:
                ing_lower = ing.lower()
                for allergy in expanded_allergies:
                    alg_lower = allergy.lower()
                    if alg_lower in ing_lower or ing_lower in alg_lower:
                        is_unsafe_ingredient = True
                        break
                if is_unsafe_ingredient:
                    break
            if is_unsafe_ingredient:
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

            dish_item = {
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
            }
            restaurant_dishes_map[r_id]["dishes"].append(dish_item)

        # Nạp hàng loạt mùa của nguyên liệu chính cho toàn bộ món ứng viên (tránh N+1 query)
        candidate_dish_ids = [
            d["id"]
            for r_data in restaurant_dishes_map.values()
            for d in r_data["dishes"]
        ]
        main_seasons_map = RecommendationService.get_main_ingredient_seasons_batch(db, candidate_dish_ids)
        current_season_id = current_season.id if current_season else None

        # Chấm điểm chi tiết từng món ăn
        scored_restaurants: List[Dict[str, Any]] = []

        budget_ceiling = RecommendationService.resolve_budget_ceiling(user.budget_range if user else None)
        user_budget_type = normalize_text(user.budget_range if user else "").casefold()

        match_code = period_info["match_code"]

        # Kiểm tra dữ liệu cá nhân hóa (Cold Start check)
        has_personal_data = bool(
            favourite_dish_ids
            or explicit_category_ids
            or implicit_category_ids
            or user_dietary
        )

        # Trọng số thích ứng: nếu khách vãng lai hoặc chưa có tương tác, tái phân bổ 20% cá nhân hóa
        if has_personal_data:
            w_time, w_nutrition, w_distance, w_personal, w_weather = 0.25, 0.25, 0.20, 0.20, 0.10
        else:
            w_time, w_nutrition, w_distance, w_personal, w_weather = 0.30, 0.25, 0.30, 0.00, 0.15

        norm_context_tags = {
            normalize_text(t).lower()
            for t in (active_context_tags or [])
            if isinstance(t, str) and normalize_text(t)
        }

        for r_id, r_data in restaurant_dishes_map.items():
            r_info = r_data["info"]
            dishes = r_data["dishes"]
            if not dishes:
                continue

            # Tính trước điểm khoảng cách phi tuyến ở cấp độ quán ăn (tránh tính lại cho từng món)
            dist_km = r_info["distance_km"]
            if dist_km >= 15.0:
                s_distance = 0.0
            else:
                s_distance = 100.0 * ((1.0 - (dist_km / 15.0)) ** 1.8)

            best_dish = None
            best_dish_score = -1.0
            best_badges: List[str] = []
            all_dish_scores: List[float] = []
            dish_evals: List[Dict[str, Any]] = []

            for d in dishes:
                # 1. S_time (Khớp bữa ăn)
                d_meal_types = [m.lower() for m in d["meal_types"]]
                if match_code in d_meal_types:
                    s_time = 100.0
                elif "all_day" in d_meal_types:
                    s_time = 70.0
                else:
                    s_time = 20.0

                # 2. S_nutrition (Calo & Dinh dưỡng)
                if d["calories"] is None:
                    # Mức điểm hòa vốn trung tính thay vì phạt nặng 35.0
                    s_nutrition = 55.0 if effective_goal in ("lose_weight", "gain_muscle") else 70.0
                else:
                    cal = float(d["calories"])
                    delta = (cal - target_meal_cal) / target_meal_cal
                    if effective_goal == "lose_weight":
                        s_nutrition = clamp(100.0 - (80.0 * abs(delta) if delta <= 0 else 180.0 * delta))
                    elif effective_goal == "gain_muscle":
                        s_nutrition = clamp(100.0 - (160.0 * abs(delta) if delta < 0 else 60.0 * delta))
                    else:  # maintain
                        s_nutrition = clamp(100.0 - 120.0 * abs(delta))

                # 3. S_distance đã được tính trước ở ngoài vòng lặp món

                # 4. S_personal (Sở thích cá nhân hóa)
                s_personal_raw = 0.0
                is_fav_dish = d["id"] in favourite_dish_ids
                is_explicit_cat = d["category_id"] in explicit_category_ids
                if is_fav_dish:
                    s_personal_raw += 40.0
                if is_explicit_cat:
                    s_personal_raw += 30.0
                elif d["category_id"] in implicit_category_ids:
                    s_personal_raw += 20.0

                # Khớp sở thích mềm
                dish_tags_clean = [normalize_text(t).casefold() for t in d["dietary_tags"]]
                matched_dietary_pref = False
                for u_pref in user_dietary:
                    if u_pref not in ("vegan", "thuần chay", "vegetarian", "ăn chay", "chay"):
                        if u_pref in dish_tags_clean:
                            s_personal_raw += 15.0
                            matched_dietary_pref = True
                            break
                s_personal = min(100.0, s_personal_raw)

                # 5. S_weather (Khớp danh mục thời tiết + Ma trận luật ngữ cảnh context_rules)
                cat_is_match = (d["category_id"] in weather_category_ids)
                base_cat_score = 100.0 if cat_is_match else 40.0

                if active_context_tags:
                    matched_tags = RecommendationService.match_dish_context_tags(d, active_context_tags)
                    if matched_tags and norm_context_tags:
                        overlap_ratio = len(matched_tags) / min(3, len(norm_context_tags))
                        overlap_ratio = min(1.0, overlap_ratio)
                        # Điểm kết hợp: 65% Danh mục + 35% Khớp từ khóa ngữ cảnh
                        s_weather = clamp(base_cat_score * 0.65 + (overlap_ratio * 100.0) * 0.35, 10.0, 100.0)
                        if (cat_is_match and len(matched_tags) >= 1) or len(matched_tags) >= 2:
                            d["context_badge"] = "Hợp thời tiết"
                    else:
                        s_weather = base_cat_score
                else:
                    s_weather = base_cat_score

                # Điểm món thô theo trọng số thích ứng
                raw_dish_score = (
                    w_time * s_time
                    + w_nutrition * s_nutrition
                    + w_distance * s_distance
                    + w_personal * s_personal
                    + w_weather * s_weather
                )

                # Hệ số ngân sách liên tục
                price = d["price"]
                budget_multiplier = 1.0
                if budget_ceiling is not None:
                    if price <= budget_ceiling:
                        budget_multiplier = 1.05 if user_budget_type in ("budget", "moderate") else 1.0
                    else:
                        budget_multiplier = max(0.40, 1.0 - 0.60 * ((price - budget_ceiling) / budget_ceiling))

                # Điểm thưởng theo mùa dựa trên nguyên liệu chính (is_main=TRUE -> weather_season_id)
                dish_main_seasons = main_seasons_map.get(d["id"], set())
                season_bonus, is_exact_season = RecommendationService.compute_seasonal_bonus(
                    main_seasons=dish_main_seasons,
                    current_season_id=current_season_id,
                    category_id=d["category_id"],
                    season_category_ids=season_category_ids,
                )
                d["is_exact_season"] = is_exact_season

                # Điểm thưởng cho món bán chạy chủ lực của quán (sau Hard Filters & ngữ cảnh CARS)
                best_seller_bonus = RecommendationService.BEST_SELLER_BONUS if d.get("best_seller") else 0.0

                # Điểm thưởng opinion khi thể loại đạt mốc hiển thị (>= 100đ)
                cat_opinion_score = opinion_scores.get(d["category_id"], 0) if d["category_id"] is not None else 0
                opinion_bonus = RecommendationService.compute_opinion_bonus(cat_opinion_score)
                d["is_opinion_match"] = cat_opinion_score >= 100

                final_dish_score = clamp(
                    raw_dish_score * budget_multiplier + season_bonus + best_seller_bonus + opinion_bonus,
                    0.0,
                    100.0,
                )
                all_dish_scores.append(final_dish_score)

                personal_match = bool(
                    is_fav_dish or d["is_opinion_match"] or is_explicit_cat or matched_dietary_pref
                )
                dish_evals.append({
                    "dish": d,
                    "dish_score": final_dish_score,
                    "personal_match": personal_match,
                })

                if final_dish_score > best_dish_score:
                    best_dish_score = final_dish_score
                    best_dish = d
                    best_badges, _ = RecommendationService._build_dish_badges_and_explanation(
                        d, r_info, period_info, season_name
                    )

            if not best_dish:
                continue

            # Đánh giá chiều sâu thực đơn quán: kết hợp món tốt nhất (75%) và trung bình Top 3 món (25%)
            top_dish_scores = sorted(all_dish_scores, reverse=True)[:3]
            menu_depth_score = sum(top_dish_scores) / len(top_dish_scores)
            restaurant_core_score = 0.75 * best_dish_score + 0.25 * menu_depth_score

            # Trust Boost
            trust_boost = 0.0
            if "ATTP" in r_info["service_licenses"]:
                trust_boost += 5.0
            if r_info["is_sponsor"]:
                trust_boost += 3.0

            # Điều chỉnh điểm gợi ý theo điểm chất lượng tổng hợp (overall_rating)
            overall_score = r_info.get("overall_rating")
            if overall_score is not None:
                if overall_score >= 4.5:
                    trust_boost += 4.0
                elif overall_score < 3.0:
                    trust_boost -= 5.0

            final_restaurant_score = clamp(restaurant_core_score + trust_boost, 0.0, 100.0)
            _, explanation = RecommendationService._build_dish_badges_and_explanation(
                best_dish, r_info, period_info, season_name
            )

            for ev in dish_evals:
                ev["rest_score"] = round(
                    clamp(0.75 * ev["dish_score"] + 0.25 * menu_depth_score + trust_boost, 0.0, 100.0),
                    1,
                )
            dish_evals.sort(
                key=lambda ev: (
                    -int(ev["personal_match"]),
                    -ev["rest_score"],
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

        # 9. TẦNG 3: XẾP HẠNG, DIVERSITY (DANH MỤC + MÓN ĐẶC TRƯNG) & BỐC HERO
        scored_restaurants.sort(key=lambda x: x["score"], reverse=True)
        filtered_restaurants = RecommendationService._select_diverse_contextual_items(
            scored_restaurants,
            target_min=6,
        )

        # Bốc Hero Restaurant bằng Weighted Random trong Top 3
        hero_item = None
        remaining_restaurants = list(filtered_restaurants)

        if remaining_restaurants:
            top_pool = remaining_restaurants[: min(3, len(remaining_restaurants))]
            rng = random.Random(seed) if seed is not None else random.Random()

            if len(top_pool) == 1:
                hero_item = top_pool[0]
            else:
                # Softmax linh hoạt theo độ chênh lệch điểm thực tế của Top pool
                scores = [it["score"] for it in top_pool]
                max_score = max(scores)
                exp_weights = [math.exp((s - max_score) / 12.0) for s in scores]
                hero_item = rng.choices(top_pool, weights=exp_weights, k=1)[0]

            # LOẠI TRỪ HERO HOÀN TOÀN KHỎI DANH SÁCH DƯỚI
            remaining_restaurants.remove(hero_item)

        # Chèn Quán Khám Phá (Exploration) nếu có và không trùng món đặc trưng đã xuất hiện
        known_category_ids = explicit_category_ids | implicit_category_ids
        existing_dish_keys: Set[str] = {
            k for k in (
                RecommendationService._normalize_dish_key((it.get("featured_dish") or {}).get("name"))
                for it in ([hero_item] if hero_item else []) + remaining_restaurants
            ) if k
        }
        exploration_item = None
        for item in scored_restaurants:
            if hero_item and item["restaurant"]["id"] == hero_item["restaurant"]["id"]:
                continue
            if any(r["restaurant"]["id"] == item["restaurant"]["id"] for r in remaining_restaurants):
                continue
            exp_dish_key = RecommendationService._normalize_dish_key((item.get("featured_dish") or {}).get("name"))
            if exp_dish_key and exp_dish_key in existing_dish_keys:
                continue
            cat = item["category_id"]
            if cat and cat not in known_category_ids and "ATTP" in item["restaurant"]["service_licenses"]:
                exploration_item = item
                item["badges"].append("✨ Khám phá hương vị mới")
                break

        if exploration_item:
            if len(remaining_restaurants) >= 3:
                remaining_restaurants.insert(2, exploration_item)
            else:
                remaining_restaurants.append(exploration_item)

        # 10. CHUYỂN ĐỔI SANG SCHEMA RESPONSE
        hero_model = (
            RecommendationService._to_recommended_restaurant(hero_item)
            if hero_item
            else None
        )
        recommended_models = [
            RecommendationService._to_recommended_restaurant(it)
            for it in remaining_restaurants
        ]

        contextual_response = ContextualRecommendationResponse(
            context=ContextInfo(
                meal_period=period_info["name"],
                meal_time_range=period_info["time_range"],
                weather_desc=weather_desc,
                weather_label=effective_weather_label,
                weather_label_name=effective_weather_label_name,
                season_name=season_name,
                active_context_tags=active_context_tags,
                target_calories_display=target_cal_display,
                unverified_allergies=unverified_allergies,
                guest_notice=guest_notice,
                disclaimer=DISCLAIMER_TEXT,
            ),
            hero_restaurant=hero_model,
            recommended_restaurants=recommended_models,
        )
        return {
            "contextual_response": contextual_response,
            "user": user,
            "scored_restaurants": scored_restaurants,
            "period_info": period_info,
            "season_name": season_name,
        }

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
        return bundle["contextual_response"]

    @staticmethod
    def _normalize_dish_key(name: Optional[str]) -> str:
        """Chuẩn hóa tên món ăn để phát hiện trùng lặp qua Unicode NFC & khoảng trắng."""
        if not name:
            return ""
        collapsed = " ".join(unicodedata.normalize("NFC", str(name)).split())
        return collapsed.casefold()

    @staticmethod
    def _pick_diverse_curated(
        candidates: List[RecommendedRestaurant],
        limit: int,
        used_restaurant_ids: Optional[Set[int]] = None,
        used_dish_keys: Optional[Set[str]] = None,
    ) -> List[RecommendedRestaurant]:
        """Chọn tối đa `limit` quán ưu tiên khác quán & khác món với các cụm trước, tự nới nếu pool ít."""
        if limit <= 0 or not candidates:
            return []

        seen_r: Set[int] = set(used_restaurant_ids or ())
        seen_d: Set[str] = set(used_dish_keys or ())
        chosen_indices: List[int] = []
        chosen_set: Set[int] = set()

        for need_unique_r, need_unique_d in ((True, True), (False, True), (False, False)):
            if len(chosen_indices) >= limit:
                break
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

        return [candidates[i] for i in chosen_indices]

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
        pool = []
        if rec.hero_restaurant:
            pool.append(rec.hero_restaurant)
        pool.extend(rec.recommended_restaurants[:10])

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
        chosen = rng.choice(pool)

        quotes = [
            "Vũ trụ đã gọi tên quán này, xách xe đi ăn thôi!",
            "Số phận hôm nay trao quyền chọn món cho quán này!",
            "Khỏi cần nghĩ nữa, hôm nay ăn quán này là chuẩn bài!",
            "Tín hiệu từ vũ trụ: Quán này đang chờ bạn ghé!",
        ]
        chosen_quote = rng.choice(quotes)

        return LuckyPickResponse(
            context=rec.context,
            restaurant=chosen,
            quote=chosen_quote,
        )

    @staticmethod
    def _select_budget_picks(
        scored_restaurants: List[Dict[str, Any]],
        user: Optional[User],
        used_restaurant_ids: Set[int],
        used_dish_keys: Set[str],
        period_info: Dict[str, Any],
        season_name: Optional[str],
        limit: int = 5,
    ) -> List[RecommendedRestaurant]:
        """Chọn tối đa `limit` quán cho cụm Bữa Ăn Tiết Kiệm theo `budget_range` & sở thích user.

        Chiến lược:
            - Dùng `resolve_budget_band` chuẩn hóa `budget_range` (`budget` <= 40k, `moderate` 40k..80k,
              `premium` > 80k..300k, `default` <= 50k).
            - Chỉ chọn từ `scored_dishes` đã qua lọc an toàn 3 lớp (dị ứng/chay/cay).
            - Ưu tiên `personal_match` (opinion >= 100 / favorite_category / món yêu thích / dietary)
              và điểm CARS `rest_score`, sau đó mới tới giá và khoảng cách.
            - Fallback 3 tầng: A (đúng dải, tách quán & món) -> B (đúng dải, nới quán trùng cụm trên)
              -> C (nới theo chiều rẻ hơn cho `moderate`/`premium`, tuyệt đối không vượt trần).
        """
        if limit <= 0 or not scored_restaurants:
            return []

        band_key, (band_lo, _) = RecommendationService.resolve_budget_band(
            user.budget_range if user else None
        )
        chosen: List[RecommendedRestaurant] = []
        chosen_r_ids: Set[int] = set()
        seen_r: Set[int] = set(used_restaurant_ids)
        seen_d: Set[str] = set(used_dish_keys)

        def run_pass(
            price_predicate: Any,
            sort_key_fn: Any,
            require_unique_r: bool,
            require_unique_d: bool,
        ) -> None:
            if len(chosen) >= limit:
                return
            candidates: List[Tuple[Tuple[Any, ...], Dict[str, Any], Dict[str, Any]]] = []
            for item in scored_restaurants:
                r_info = item["restaurant"]
                r_id = r_info["id"]
                if r_id in chosen_r_ids:
                    continue
                if require_unique_r and r_id in seen_r:
                    continue

                eligible_dishes = []
                for ev in item.get("scored_dishes", []):
                    raw_price = ev["dish"].get("price")
                    if not RecommendationService._is_valid_positive_price(raw_price):
                        continue
                    price_val = float(raw_price)
                    if not price_predicate(price_val):
                        continue
                    dish_key = RecommendationService._normalize_dish_key(ev["dish"].get("name"))
                    if require_unique_d and dish_key and dish_key in seen_d:
                        continue
                    eligible_dishes.append(ev)

                if not eligible_dishes:
                    continue

                best_ev = min(eligible_dishes, key=lambda ev: sort_key_fn(ev, r_info))
                candidates.append((sort_key_fn(best_ev, r_info), item, best_ev))

            candidates.sort(key=lambda entry: entry[0])
            for _, item, best_ev in candidates:
                if len(chosen) >= limit:
                    break
                r_info = item["restaurant"]
                r_id = r_info["id"]
                dish_key = RecommendationService._normalize_dish_key(best_ev["dish"].get("name"))
                if r_id in chosen_r_ids:
                    continue
                if require_unique_d and dish_key and dish_key in seen_d:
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

        primary_pred = lambda p: RecommendationService._price_in_budget_band(p, band_key)
        primary_sort = lambda ev, r_info: (
            -int(ev["personal_match"]),
            -ev["rest_score"],
            float(ev["dish"]["price"]),
            r_info["distance_km"],
            r_info["id"],
            ev["dish"]["id"],
        )
        downward_sort = lambda ev, r_info: (
            -int(ev["personal_match"]),
            -ev["rest_score"],
            max(0.0, band_lo - float(ev["dish"]["price"])),
            r_info["distance_km"],
            r_info["id"],
            ev["dish"]["id"],
        )

        # Tầng A: Đúng dải & tách quán/món với 3 cụm trên
        run_pass(primary_pred, primary_sort, require_unique_r=True, require_unique_d=True)
        # Tầng B: Đúng dải & cho phép quán đã xuất hiện ở cụm trên nhưng khác món
        run_pass(primary_pred, primary_sort, require_unique_r=False, require_unique_d=True)

        # Tầng C: Chỉ nới theo chiều rẻ hơn cho `moderate` và `premium` (tuyệt đối không vượt trần)
        if len(chosen) < limit:
            if band_key == "moderate":
                cheaper_pred = lambda p: 0.0 < p < 40000.0
                run_pass(cheaper_pred, downward_sort, require_unique_r=True, require_unique_d=True)
                run_pass(cheaper_pred, downward_sort, require_unique_r=False, require_unique_d=True)
            elif band_key == "premium":
                cheaper_pred = lambda p: 0.0 < p <= 80000.0
                run_pass(cheaper_pred, downward_sort, require_unique_r=True, require_unique_d=True)
                run_pass(cheaper_pred, downward_sort, require_unique_r=False, require_unique_d=True)

        # Nếu vẫn chưa đủ `limit` ở các dải có trần, nới trùng tên món trong đúng trần cho phép (không vượt trần)
        if len(chosen) < limit:
            ceiling_by_band = {
                "budget": 40000.0,
                "moderate": 80000.0,
                "premium": 300000.0,
                "default": 50000.0,
            }
            band_ceiling = ceiling_by_band[band_key]
            within_ceiling_pred = lambda p: 0.0 < p <= band_ceiling
            run_pass(primary_pred, primary_sort, require_unique_r=False, require_unique_d=False)
            if band_key in ("moderate", "premium"):
                run_pass(within_ceiling_pred, downward_sort, require_unique_r=False, require_unique_d=False)

        # Fallback cuối chỉ cho chế độ mặc định (khách/chưa chọn budget_range) nếu quanh đó hoàn toàn không có món <= 50k
        if not chosen and band_key == "default":
            run_pass(lambda p: p > 0.0, primary_sort, require_unique_r=False, require_unique_d=False)

        return chosen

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
        full_scored_restaurants: List[Dict[str, Any]] = bundle["scored_restaurants"]

        all_candidates: List[RecommendedRestaurant] = []
        if rec.hero_restaurant:
            all_candidates.append(rec.hero_restaurant)
        all_candidates.extend(rec.recommended_restaurants)

        # 1. Top 3 AI Chốt Đơn Cấp Tốc
        top3_picks = RecommendationService._pick_diverse_curated(all_candidates, 3)
        used_r: Set[int] = {r.id for r in top3_picks}
        used_d: Set[str] = {
            RecommendationService._normalize_dish_key(r.recommendation.featured_dish.name)
            for r in top3_picks
        }
        used_d.discard("")

        # 2. Chuẩn Thể Trạng & Calo (ưu tiên khớp trần ngân sách user chọn + tách quán/món với Top 3)
        hub_budget_ceiling = RecommendationService.resolve_budget_ceiling(
            hub_user.budget_range if hub_user else None
        )
        nutrition_candidates = [
            r for r in all_candidates
            if r.recommendation.featured_dish.calories is not None
        ]
        # Khi người dùng đã cấu hình trần ngân sách (vd Vừa phải <= 80.000đ), ưu tiên các món nằm trong ngân sách lên trước
        nutrition_candidates.sort(
            key=lambda r: (
                1 if (hub_budget_ceiling is None or r.recommendation.featured_dish.price <= hub_budget_ceiling) else 0,
                r.recommendation.score,
                -r.id,
            ),
            reverse=True,
        )
        nutrition_pool = nutrition_candidates if nutrition_candidates else all_candidates
        nutrition_limit = 5 if nutrition_candidates else 4
        nutrition_picks = RecommendationService._pick_diverse_curated(
            nutrition_pool,
            nutrition_limit,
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

        # 3. Thẩm Định Viên Khuyên Thử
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
        critic_pool = critic_candidates if critic_candidates else all_candidates
        critic_limit = 5 if critic_candidates else 4
        critic_picks = RecommendationService._pick_diverse_curated(
            critic_pool,
            critic_limit,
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

        # 4. Bữa Ăn Tiết Kiệm (cá nhân hóa theo budget_range & lựa chọn gợi ý của user)
        budget_picks = RecommendationService._select_budget_picks(
            scored_restaurants=full_scored_restaurants,
            user=hub_user,
            used_restaurant_ids=used_r,
            used_dish_keys=used_d,
            period_info=bundle["period_info"],
            season_name=bundle["season_name"],
            limit=5,
        )

        return CuratedHubResponse(
            context=rec.context,
            top3_quick_picks=top3_picks,
            nutrition_picks=nutrition_picks,
            critic_picks=critic_picks,
            budget_picks=budget_picks,
        )

    @staticmethod
    def get_main_ingredient_seasons_batch(
        db: Session,
        dish_ids: List[int],
    ) -> Dict[int, Set[int]]:
        """Truy vấn batch `weather_season_id` của nguyên liệu chính (`is_main=TRUE`) cho danh sách món."""
        if not dish_ids:
            return {}
        rows = db.execute(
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
        ).all()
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
    ) -> Tuple[float, bool]:
        """Tính điểm thưởng mùa từ nguyên liệu chính: đúng mùa (+4.5), quanh năm (+1.5), fallback danh mục (+2.0)."""
        if current_season_id is not None and current_season_id in main_seasons:
            return 4.5, True
        if 5 in main_seasons:
            return 1.5, False
        if not main_seasons and category_id is not None and category_id in season_category_ids:
            return 2.0, False
        return 0.0, False

    @staticmethod
    def compute_opinion_bonus(score: int) -> float:
        """Tính điểm thưởng ưu tiên hiển thị từ opinion.score: <100 -> 0.0, >=100 -> 3.0..6.0."""
        if score < 100:
            return 0.0
        return 3.0 + 3.0 * (1.0 - math.exp(-(score - 100) / 20.0))


