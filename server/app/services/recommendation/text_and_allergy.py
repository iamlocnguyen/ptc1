"""Pure text normalization, allergy expansion, meal-period, nutrition & rating utilities (SRP)."""
from datetime import datetime, time
import math
import os
import re
from typing import Dict, List, Mapping, Optional, Sequence, Set, Tuple
import unicodedata
from zoneinfo import ZoneInfo

from server.app.services.recommendation_constants import (
    DEFAULT_ALLERGEN_RULES,
    MEAL_PERIOD_CONFIG,
    PAL_MULTIPLIER_MAP,
    WEATHER_CONDITION_KEYWORD_GROUPS,
)
from server.app.typedefs.common import AllergenRuleInput, NumericInput
from server.app.typedefs.recommendation import (
    MealPeriodInfoDict,
    TdeeUserProfileProtocol,
    UserNutritionProfileProtocol,
)


def normalize_text(text_val: Optional[str]) -> str:
    """Normalize string to Unicode NFC and strip leading/trailing whitespace."""
    if not text_val:
        return ""
    return unicodedata.normalize("NFC", str(text_val)).strip()


def normalize_dish_key(name: Optional[str]) -> str:
    """Normalize dish name for deduplication (Unicode NFC, collapsed spaces, casefolded)."""
    if not name:
        return ""
    return " ".join(unicodedata.normalize("NFC", str(name)).split()).casefold()


def _extract_rule_name(rule: AllergenRuleInput) -> str:
    """Đọc tên chuẩn của một quy tắc dị ứng từ đối tượng Protocol hoặc Mapping."""
    if isinstance(rule, Mapping):
        return normalize_text(str(rule.get("name") or ""))
    return normalize_text(rule.name)


def _extract_rule_str_seq(rule: AllergenRuleInput, attr: str) -> Sequence[str]:
    """Đọc danh sách chuỗi con (`aliases`, `children`, ...) từ quy tắc dị ứng."""
    if isinstance(rule, Mapping):
        raw = rule.get(attr)
        if isinstance(raw, (list, tuple)):
            return [str(x) for x in raw if x is not None]
        return ()
    raw_attr = getattr(rule, attr, ())
    return raw_attr if isinstance(raw_attr, (list, tuple)) else ()


def expand_allergies_with_rules(
    user_allergies: Optional[Sequence[str]],
    allergen_rules: Optional[Sequence[AllergenRuleInput]] = None,
) -> Tuple[List[str], List[str], List[str]]:
    """Normalize and expand allergies in 2 phases using dynamic allergen rules."""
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
        r_name = _extract_rule_name(r)
        if not r_name:
            continue
        valid_set.add(r_name)
        r_aliases = _extract_rule_str_seq(r, "aliases")
        r_children = _extract_rule_str_seq(r, "children")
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
    for group, members in groups_map.items():
        if group in canonical_roots:
            out.update(members)
    for group, members in groups_map.items():
        if out & set(members):
            out.add(group)

    unverified = sorted(
        a for a in declared
        if a not in valid_set and alias_map.get(a, a) not in valid_set
    )
    return sorted(out), sorted(canonical_roots), unverified


def expand_allergies(user_allergies: Optional[Sequence[str]]) -> Tuple[List[str], List[str]]:
    """Backward-compatible wrapper using default allergen seed rules."""
    expanded, _, unverified = expand_allergies_with_rules(user_allergies, DEFAULT_ALLERGEN_RULES)
    return expanded, unverified


def compile_allergen_name_matchers(
    expanded_allergies: Sequence[str],
    allergen_rules: Optional[Sequence[AllergenRuleInput]] = None,
    dynamic_name_terms: Optional[Sequence[str]] = None,
) -> List[Tuple[re.Pattern, Optional[re.Pattern]]]:
    """Safely compile `(pos_regex, exclude_regex)` pairs from allergen rules and ingredients."""
    matchers: List[Tuple[re.Pattern, Optional[re.Pattern]]] = []
    expanded_set = {normalize_text(a).casefold() for a in expanded_allergies if normalize_text(a)}

    rules: Sequence[AllergenRuleInput] = allergen_rules if allergen_rules is not None else DEFAULT_ALLERGEN_RULES
    for r in rules:
        r_name = _extract_rule_name(r)
        if not r_name or r_name.casefold() not in expanded_set:
            continue
        kws = _extract_rule_str_seq(r, "name_keywords")
        excs = _extract_rule_str_seq(r, "exclude_keywords")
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


def current_vn_datetime() -> datetime:
    """Return Vietnam local datetime, honoring PTC1_DEMO_ISO_NOW when set."""
    fixed_iso = os.environ.get("PTC1_DEMO_ISO_NOW", "").strip()
    if fixed_iso:
        try:
            dt = datetime.fromisoformat(fixed_iso)
            vn_tz = ZoneInfo("Asia/Ho_Chi_Minh")
            return dt.astimezone(vn_tz) if dt.tzinfo is not None else dt.replace(tzinfo=vn_tz)
        except ValueError:
            pass
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))


def get_current_period_info(now_time: time) -> MealPeriodInfoDict:
    """Resolve one of the 6 daily meal periods with TDEE ratio and fallback calories."""
    t = now_time.hour * 60 + now_time.minute
    for key, match_code, name, time_range, s_min, e_min, ratio, fb_cal in MEAL_PERIOD_CONFIG:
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


def is_valid_profile(
    user: Optional[UserNutritionProfileProtocol],
    *,
    current_year: Optional[int] = None,
) -> bool:
    """Validate whether a user profile has valid height, weight, age, and gender for TDEE."""
    if not user or not (user.height_cm and user.weight_kg and user.birth_year and user.gender):
        return False
    ref_year = current_year if current_year is not None else current_vn_datetime().year
    age = ref_year - user.birth_year
    if not (100.0 <= user.height_cm <= 230.0):
        return False
    if not (25.0 <= user.weight_kg <= 250.0):
        return False
    if not (10 <= age <= 100):
        return False
    return normalize_text(user.gender).casefold() in ("male", "female", "nam", "nữ", "nu")


def calculate_tdee(user: TdeeUserProfileProtocol, *, current_year: Optional[int] = None) -> float:
    """Calculate daily TDEE using the Mifflin-St Jeor formula."""
    assert user.weight_kg is not None and user.height_cm is not None and user.birth_year is not None
    ref_year = current_year if current_year is not None else current_vn_datetime().year
    age = ref_year - user.birth_year
    gender_norm = normalize_text(user.gender).casefold()
    gender_offset = 5 if gender_norm in ("male", "nam") else -161
    bmr = 10 * user.weight_kg + 6.25 * user.height_cm - 5 * age + gender_offset
    pal = PAL_MULTIPLIER_MAP.get(normalize_text(user.activity_level).casefold(), 1.375)
    return bmr * pal


def clamp(val: float, low: float = 0.0, high: float = 100.0) -> float:
    """Clamp numeric value into [low, high]."""
    return max(low, min(high, val))


def format_distance(dist_km: float) -> str:
    """Format distance in meters (< 1 km) or kilometers (>= 1 km)."""
    if dist_km < 1.0:
        return f"{int(round(dist_km * 1000))}m"
    return f"{dist_km:.1f} km"


def compute_overall_rating(admin_rating: Optional[float], rating: Optional[float]) -> Optional[float]:
    """Compute weighted rating: 60% admin + 40% community, falling back to whichever is present."""
    if admin_rating is not None and rating is not None:
        return round(0.6 * float(admin_rating) + 0.4 * float(rating), 1)
    if admin_rating is not None:
        return round(float(admin_rating), 1)
    if rating is not None:
        return round(float(rating), 1)
    return None


def matches_weather_condition(rule_weather: str, current_cond: str) -> bool:
    """Match a context_rule weather condition string against current weather keywords."""
    rw = normalize_text(rule_weather).lower()
    cw = normalize_text(current_cond).lower()
    if not rw or not cw:
        return False
    if cw in rw or "bất kỳ" in rw:
        return True
    return any(any(k in cw for k in grp) and any(k in rw for k in grp) for grp in WEATHER_CONDITION_KEYWORD_GROUPS)


def clean_range_float(val: NumericInput, low: float, high: float) -> Optional[float]:
    """Validate finite float within [low, high], rejecting bool and NaN/Inf."""
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num) or not (low <= num <= high):
        return None
    return num


def clean_weather_label(val: NumericInput) -> Optional[int]:
    """Validate weather label integer within [0, 14], rejecting bool."""
    if val is None or isinstance(val, bool):
        return None
    try:
        lbl = int(float(val)) if isinstance(val, str) else int(val)
    except (TypeError, ValueError):
        return None
    return lbl if 0 <= lbl <= 14 else None
