"""SOLID architecture unit, contract (LSP), OCP, DIP, S1-S11, and import-acyclic tests for Backend (REQ-128)."""
import ast
import asyncio
from datetime import datetime, timezone
from pathlib import Path
import random
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple
import pytest

from server.app.db.init_steps import CallableInitStep, DbInitPipeline, DbInitStep, InitContext
from server.app.db.init_db import build_default_init_steps
from server.app.services.menu_alignment import (
    DEFAULT_THEME_RULES,
    ThemeClassifier,
    ThemeRule,
    build_dish_description,
)
from server.app.services.recommendation import (
    CandidateSelector,
    CompositeScorer,
    DistanceScorer,
    NutritionScorer,
    RecommendationScorer,
    SoftmaxRotationSelector,
    TimeScorer,
    WeatherScorer,
    compute_budget_multiplier,
    compute_distance_score,
    compute_nutrition_score,
    compute_opinion_bonus,
    compute_seasonal_bonus,
    compute_time_score,
    expand_allergies_with_rules,
    is_valid_positive_price,
    is_valid_profile,
    resolve_budget_ceiling,
    softmax_sample_order,
)
from server.app.services.recommendation_service import RecommendationService
from server.app.services.restaurant_menu_align_service import RestaurantMenuAlignService
from server.app.services.weather import (
    OpenWeatherMapProvider,
    VN_TZ,
    WeatherCacheProtocol,
    WeatherProvider,
    WeatherReading,
    map_condition_to_code,
    parse_openweather_payload,
    resolve_fallback_icon,
    resolve_season_for_weather,
    to_vn_datetime,
)
from server.app.services.weather_service import WeatherService


# ---------------------------------------------------------------------------
# 1. Weather SOLID Tests (SRP, DIP, LSP, S1/S2/S6/S10)
# ---------------------------------------------------------------------------

class _FakeWeatherProvider:
    def __init__(self, payload: Optional[dict[str, Any]] = None, raise_err: bool = False) -> None:
        self.payload = payload
        self.raise_err = raise_err
        self.calls: List[Tuple[float, float]] = []

    async def fetch_raw(self, lat: float, lon: float) -> Optional[dict[str, Any]]:
        self.calls.append((lat, lon))
        if self.raise_err:
            raise RuntimeError("simulated upstream outage")
        return self.payload


class _InMemoryWeatherCache:
    def __init__(self) -> None:
        self.store: Dict[Tuple[float, float], dict[str, Any]] = {}

    def get(self, key: Tuple[float, float]) -> Optional[dict[str, Any]]:
        return self.store.get(key)

    def set(self, key: Tuple[float, float], value: dict[str, Any]) -> None:
        self.store[key] = value


def test_weather_protocols_lsp_compliance() -> None:
    fake_provider = _FakeWeatherProvider()
    real_provider = OpenWeatherMapProvider(
        api_key="test-key",
        base_url="https://api.openweathermap.org/data/2.5",
        client_factory=WeatherService.get_shared_client,
    )
    fake_cache = _InMemoryWeatherCache()
    assert isinstance(fake_provider, WeatherProvider)
    assert isinstance(real_provider, WeatherProvider)
    assert isinstance(fake_cache, WeatherCacheProtocol)


def test_openweather_provider_s2_invalid_coords_and_empty_key() -> None:
    provider_no_key = OpenWeatherMapProvider(
        api_key="   ",
        base_url="https://example.com",
        client_factory=WeatherService.get_shared_client,
    )
    assert asyncio.run(provider_no_key.fetch_raw(21.0, 105.9)) is None

    provider = OpenWeatherMapProvider(
        api_key="abc",
        base_url="https://example.com",
        client_factory=WeatherService.get_shared_client,
    )
    with pytest.raises(ValueError, match="Coordinates out of range"):
        asyncio.run(provider.fetch_raw(95.0, 105.9))
    with pytest.raises(ValueError, match="Coordinates out of range"):
        asyncio.run(provider.fetch_raw(21.0, -181.0))


def test_weather_mapper_happy_edge_and_s1_s2_s10() -> None:
    # S10: VN timezone day/night boundary 05:59 -> night, 06:00 -> day, 17:59 -> day, 18:00 -> night
    assert resolve_fallback_icon(datetime(2026, 6, 1, 5, 59, tzinfo=VN_TZ)) == "02n"
    assert resolve_fallback_icon(datetime(2026, 6, 1, 6, 0, tzinfo=VN_TZ)) == "02d"
    assert resolve_fallback_icon(datetime(2026, 6, 1, 17, 59, tzinfo=VN_TZ)) == "02d"
    assert resolve_fallback_icon(datetime(2026, 6, 1, 18, 0, tzinfo=VN_TZ)) == "02n"
    assert to_vn_datetime(datetime(2026, 6, 1, 11, 0, tzinfo=timezone.utc)).hour == 18

    # S2: invalid month raises ValueError
    with pytest.raises(ValueError, match="Month must be between 1 and 12"):
        resolve_season_for_weather(0, 25.0)
    with pytest.raises(ValueError, match="Month must be between 1 and 12"):
        resolve_season_for_weather(13, 25.0)

    assert resolve_season_for_weather(12, 16.0) == ("winter", 4)
    assert resolve_season_for_weather(3, 33.0) == ("summer", 2)

    # S1: None / malformed payload falls back safely with is_live=False
    fallback = parse_openweather_payload(None, now=datetime(2026, 6, 1, 20, 0, tzinfo=VN_TZ))
    assert isinstance(fallback, WeatherReading)
    assert fallback.is_live is False
    assert fallback.icon_code == "02n"
    assert fallback.temperature == 26.0

    malformed = parse_openweather_payload({"main": "not-a-dict", "rain": "bad"})
    assert malformed.is_live is False

    # Happy path with Xom Pho normalization
    live = parse_openweather_payload(
        {
            "main": {"temp": 31.5, "feels_like": 35.0, "humidity": 78},
            "rain": {"1h": 2.5},
            "weather": [{"id": 500, "main": "Rain", "description": "mưa nhẹ", "icon": "10d"}],
            "name": "Xom Pho",
        },
        is_live=True,
    )
    assert live.is_live is True
    assert live.location_name == "Gia Lâm, Hà Nội"
    assert live.precipitation == 2.5
    assert map_condition_to_code(live.temperature, live.condition, live.description, live.weather_id) == "rainy"


# ---------------------------------------------------------------------------
# 2. Recommendation SOLID Tests (SRP, OCP, LSP, DIP, S1/S2/S7)
# ---------------------------------------------------------------------------

class _CustomVeganBonusScorer:
    """Custom OCP strategy added without editing CompositeScorer."""

    name = "custom_bonus"

    def __init__(self, weight: float = 0.15) -> None:
        self.weight = weight

    def score(self, candidate: Dict[str, Any], context: Dict[str, Any]) -> float:
        return 100.0 if candidate.get("is_featured") else 0.0


def test_recommendation_ocp_composite_scorer_extensibility() -> None:
    scorers: List[RecommendationScorer] = [
        TimeScorer(weight=0.25),
        NutritionScorer(weight=0.25),
        DistanceScorer(weight=0.25),
        WeatherScorer(weight=0.10),
        _CustomVeganBonusScorer(weight=0.15),
    ]
    for s in scorers:
        assert isinstance(s, RecommendationScorer)

    composite = CompositeScorer(scorers)
    dish = {
        "id": 1,
        "category_id": 2,
        "meal_types": ["lunch"],
        "calories": 550,
        "distance_km": 1.0,
        "tags": ["nóng"],
        "dietary_tags": [],
        "name": "Phở bò nóng",
        "is_featured": True,
    }
    ctx = {
        "match_code": "lunch",
        "target_meal_cal": 550.0,
        "effective_goal": "maintain",
        "weather_category_ids": {2},
        "active_context_tags": ["nóng"],
        "norm_context_tags": {"nóng"},
    }
    total, contribs = composite.evaluate(dish, ctx)
    assert len(contribs) == 5
    assert total > 80.0
    assert any(c.name == "custom_bonus" and c.raw_score == 100.0 for c in contribs)


def test_recommendation_scorers_s1_s2_negative_cases() -> None:
    # S2: negative distance, invalid budget ceiling, invalid temperature, negative scorer weight
    with pytest.raises(ValueError, match="distance_km"):
        compute_distance_score(-0.5)
    with pytest.raises(ValueError, match="budget_ceiling"):
        compute_budget_multiplier(35000.0, 0.0, "budget")
    with pytest.raises(ValueError, match="temperature"):
        softmax_sample_order([{"score": 50}, {"score": 40}], rng=random.Random(1), temperature=0.0)
    with pytest.raises(ValueError, match="weight"):
        TimeScorer(weight=-0.1)

    # S1: wrong types rejected cleanly
    with pytest.raises(TypeError):
        expand_allergies_with_rules("tôm")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        resolve_budget_ceiling(123)  # type: ignore[arg-type]

    # S2: non-finite / bool / negative prices rejected
    assert is_valid_positive_price(True) is False
    assert is_valid_positive_price(float("nan")) is False
    assert is_valid_positive_price(float("inf")) is False
    assert is_valid_positive_price(0) is False
    assert is_valid_positive_price(-100) is False
    assert is_valid_positive_price(35000) is True

    # Profile validation boundary
    bad_user = SimpleNamespace(height_cm=99.0, weight_kg=60.0, birth_year=2000, gender="male")
    assert is_valid_profile(bad_user, current_year=2026) is False
    good_user = SimpleNamespace(height_cm=170.0, weight_kg=65.0, birth_year=2000, gender="male")
    assert is_valid_profile(good_user, current_year=2026) is True

    # Facade parity check
    assert RecommendationService._compute_time_score(["lunch"], "lunch") == compute_time_score(["lunch"], "lunch")
    assert RecommendationService._compute_nutrition_score(600, 500, "lose_weight") == compute_nutrition_score(600, 500, "lose_weight")
    assert RecommendationService.compute_opinion_bonus(120) == compute_opinion_bonus(120)
    assert RecommendationService.compute_seasonal_bonus({2}, 2, 1, set()) == compute_seasonal_bonus({2}, 2, 1, set())


def test_softmax_rotation_selector_deterministic_golden_master_and_s7() -> None:
    items = [
        {
            "restaurant": {"id": i, "service_licenses": ["ATTP"]},
            "category_id": i,
            "score": float(90 - i),
            "featured_dish": {"name": f"Món {i}"},
            "badges": [],
        }
        for i in range(1, 13)
    ]
    selector = SoftmaxRotationSelector(diverse_filter=lambda rows, _min: list(rows))
    assert isinstance(selector, CandidateSelector)

    hero1, feed1 = selector.select(
        [dict(it, badges=list(it["badges"])) for it in items],
        explicit_category_ids={1, 2},
        implicit_category_ids=set(),
        rng=random.Random(42),
    )
    hero2, feed2 = selector.select(
        [dict(it, badges=list(it["badges"])) for it in items],
        explicit_category_ids={1, 2},
        implicit_category_ids=set(),
        rng=random.Random(42),
    )
    assert hero1 is not None and hero2 is not None
    assert hero1["restaurant"]["id"] == hero2["restaurant"]["id"]
    assert [r["restaurant"]["id"] for r in feed1] == [r["restaurant"]["id"] for r in feed2]


# ---------------------------------------------------------------------------
# 3. DbInitPipeline & MenuAlignment SOLID Tests (OCP, SRP, S1/S5/S6)
# ---------------------------------------------------------------------------

def test_db_init_pipeline_ordering_and_s1_s6() -> None:
    default_steps = build_default_init_steps()
    names = [s.name for s in default_steps]
    assert names == [
        "schema_patches_and_3nf",
        "ddl_create_all",
        "core_reference_seeds",
        "initial_data_and_dedup_seeds",
    ]
    for step in default_steps:
        assert isinstance(step, DbInitStep)

    # S1: empty step name rejected
    with pytest.raises(ValueError, match="non-empty"):
        CallableInitStep("   ", lambda _ctx: None)

    # Happy path + OCP custom step execution order
    trace: List[str] = []
    pipeline = DbInitPipeline(
        [
            CallableInitStep("step_1", lambda _ctx: trace.append("step_1")),
            CallableInitStep("step_2", lambda _ctx: trace.append("step_2")),
        ]
    )
    executed = pipeline.run(InitContext(engine=None, session_factory=lambda: None))
    assert executed == ["step_1", "step_2"]
    assert trace == ["step_1", "step_2"]

    # S6: failing step halts pipeline without running subsequent steps
    trace.clear()

    def _boom(_ctx: InitContext) -> None:
        trace.append("failing")
        raise RuntimeError("migration error")

    failing_pipeline = DbInitPipeline(
        [
            CallableInitStep("ok_step", lambda _ctx: trace.append("ok_step")),
            CallableInitStep("failing", _boom),
            CallableInitStep("never_runs", lambda _ctx: trace.append("never_runs")),
        ]
    )
    with pytest.raises(RuntimeError, match="migration error"):
        failing_pipeline.run(InitContext(engine=None, session_factory=lambda: None))
    assert trace == ["ok_step", "failing"]


def test_theme_classifier_ocp_and_facade_parity() -> None:
    # S1: empty / whitespace defaults safely
    classifier = ThemeClassifier()
    assert classifier.classify("") == "nha_hang_viet"
    assert classifier.classify(None) == "nha_hang_viet"
    assert classifier.classify("Phở Bò Gia Truyền") == "pho"
    assert RestaurantMenuAlignService.classify_restaurant_theme("Phở Bò Gia Truyền") == "pho"

    # OCP: extend with a new ThemeRule without modifying ThemeClassifier code
    custom_classifier = ThemeClassifier(
        rules=(ThemeRule("ramen_dac_biet", ("ramen",)), *DEFAULT_THEME_RULES)
    )
    assert custom_classifier.classify("Ichiran Ramen House") == "ramen_dac_biet"

    # Description builder S1 & happy path
    desc_with_ings = build_dish_description("Phở Bò", "Phở 10", ["Thịt bò", "Bánh phở", "  "])
    assert "Thịt bò, Bánh phở" in desc_with_ings
    desc_empty = build_dish_description("Phở Bò", "Phở 10", [])
    assert "Phở Bò đặc sản chuẩn vị tại Phở 10" in desc_empty


# ---------------------------------------------------------------------------
# 4. S11 Architecture Guard — Zero Circular Imports Back to Facades
# ---------------------------------------------------------------------------

def test_solid_subpackages_never_import_facades_s11() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    checks = [
        (repo_root / "server/app/services/weather", "server.app.services.weather_service"),
        (repo_root / "server/app/services/recommendation", "server.app.services.recommendation_service"),
        (repo_root / "server/app/services/menu_alignment", "server.app.services.restaurant_menu_align_service"),
        (repo_root / "server/app/db/init_steps", "server.app.db.init_db"),
    ]
    for pkg_dir, forbidden_facade in checks:
        assert pkg_dir.is_dir(), f"Missing SOLID subpackage: {pkg_dir}"
        for py_file in pkg_dir.glob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    assert not node.module.startswith(forbidden_facade), (
                        f"Circular dependency detected: {py_file} imports {node.module}"
                    )
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        assert not alias.name.startswith(forbidden_facade), (
                            f"Circular dependency detected: {py_file} imports {alias.name}"
                        )
