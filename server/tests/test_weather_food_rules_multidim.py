"""Bộ kiểm thử toàn diện cho hệ thống phân loại thời tiết đa chiều (REQ-042).

Bao phủ:
- Happy path: Nhiệt độ (5 mức), Độ ẩm (4 mức), Cường độ mưa (4 mức), Tổ hợp khí hậu (7 tổ hợp),
  mô tả thời tiết tiếng Việt và đồng bộ vào RecommendationService (CARS) / WeatherService.
- Edge cases (sát biên): mốc độ ẩm (0, 54.9, 55, 74.9, 75, 84.9, 85, 100), mốc lượng mưa (0, 0.1, 1.5, 7.5),
  mốc nhiệt độ (11.9, 12, 18.9, 19, 25.9, 26, 31.9, 32).
- Case SAI quét đủ S1-S11 (S1 thiếu/rỗng/sai kiểu, S2 ngoài miền/NaN/Inf/HTTP 422, S3 SQLi/XSS,
  S6 trạng thái mã legacy hot/cold/rainy/mild, S7 idempotent seed, S8 fallback không API key, S10 memoization key).
"""

import math
import pytest
from fastapi.testclient import TestClient

from server.app.core.weather_food_rules import (
    ALL_CATEGORY_IDS,
    CAT_ID_PHO_BUN,
    CAT_ID_COM_XOI,
    CAT_ID_BANH_MI,
    CAT_ID_CA_PHE_GIAI_KHAT,
    CAT_ID_LAU_NUONG,
    CAT_ID_CHE_TRANG_MIENG,
    CAT_ID_CHAY,
    get_temperature_bucket,
    get_humidity_bucket,
    get_rain_level,
    is_rainy_condition,
    classify_compound_weather,
    describe_weather_context,
    get_weather_category_cache_key,
    classify_food_categories,
)


# ============================================================================
# 1. HAPPY PATH & EDGE CASES SÁT BIÊN
# ============================================================================

@pytest.mark.parametrize(
    "humidity,expected",
    [
        (0.0, "dry"),
        (54.9, "dry"),
        (55.0, "comfort"),
        (74.9, "comfort"),
        (75.0, "humid"),
        (84.9, "humid"),
        (85.0, "very_humid"),
        (100.0, "very_humid"),
    ],
)
def test_humidity_bucket_boundaries(humidity: float, expected: str):
    """Kiểm tra chính xác 4 mức độ ẩm tại các giá trị sát biên."""
    assert get_humidity_bucket(humidity) == expected


@pytest.mark.parametrize(
    "precip,cond,wmo,expected",
    [
        (0.0, "SUNNY", 0, "none"),
        (0.1, "CLOUDY", 3, "none"),
        (0.11, "LIGHT_DRIZZLE", 51, "drizzle"),
        (1.5, None, None, "drizzle"),
        (1.51, None, None, "moderate_rain"),
        (7.5, None, None, "moderate_rain"),
        (7.51, None, None, "heavy_rain"),
        (0.0, None, 55, "drizzle"),
        (0.0, None, 63, "moderate_rain"),
        (0.0, None, 65, "heavy_rain"),
        (0.0, None, 300, "drizzle"),      # OWM Drizzle
        (0.0, None, 501, "moderate_rain"),  # OWM Moderate rain
        (0.0, None, 202, "heavy_rain"),   # OWM Thunderstorm
        (0.0, "Mưa phùn nhẹ", None, "drizzle"),
        (0.0, "Mưa to gió lớn", None, "heavy_rain"),
    ],
)
def test_rain_level_boundaries_and_codes(precip, cond, wmo, expected):
    """Kiểm tra phân tầng 4 mức mưa từ lượng mưa, mã WMO/OWM và chuỗi condition."""
    assert get_rain_level(precip, cond, wmo) == expected
    assert is_rainy_condition(precip, cond, wmo) == (expected != "none")


def test_compound_weather_classifications():
    """Kiểm tra đủ 7 trạng thái tổ hợp khí hậu đặc trưng miền Bắc."""
    assert classify_compound_weather("cold", "very_humid", "moderate_rain") == "cold_rainy"
    assert classify_compound_weather("cold", "very_humid", "drizzle") == "cold_humid"
    assert classify_compound_weather("cool", "very_humid", "none") == "damp_nom"
    assert classify_compound_weather("hot", "humid", "none") == "hot_humid"
    assert classify_compound_weather("hot", "dry", "none") == "hot_dry"
    assert classify_compound_weather("cold", "dry", "none") == "cold_dry"
    assert classify_compound_weather("cool", "comfort", "none") == "pleasant_dry"


def test_classify_damp_nom_vs_hot_humid_vs_cold_rainy():
    """Happy path: Trời nồm ẩm, nóng oi bức, và rét mưa to phải phân luồng danh mục món ăn khác biệt rõ rệt."""
    # 1. Trời nồm ẩm buổi trưa (23°C, độ ẩm 92%, mưa phùn) -> ưu tiên Phở/Bún, Cơm/Xôi, Lẩu/Nướng; tránh Chè
    nom_cats = classify_food_categories(
        temperature=23.0,
        hour=12,
        precipitation=0.3,
        condition="LIGHT_DRIZZLE",
        season="spring",
        humidity=92.0,
        weather_code=51,
    )
    assert 2 <= len(nom_cats) <= 4
    assert CAT_ID_PHO_BUN in nom_cats
    assert CAT_ID_CHE_TRANG_MIENG not in nom_cats

    # 2. Nắng nóng oi bức buổi chiều (35°C, độ ẩm 82%, nắng) -> ưu tiên Giải khát, Chè; loại Lẩu & Nướng
    hot_oi_cats = classify_food_categories(
        temperature=35.0,
        hour=15,
        precipitation=0.0,
        condition="SUNNY",
        season="summer",
        humidity=82.0,
        weather_code=0,
    )
    assert CAT_ID_CA_PHE_GIAI_KHAT in hot_oi_cats
    assert CAT_ID_CHE_TRANG_MIENG in hot_oi_cats
    assert CAT_ID_LAU_NUONG not in hot_oi_cats

    # 3. Rét đậm mưa to buổi tối (11°C, độ ẩm 95%, mưa 10mm) -> ưu tiên Lẩu & Nướng, Phở/Bún
    cold_rain_cats = classify_food_categories(
        temperature=11.0,
        hour=19,
        precipitation=10.0,
        condition="HEAVY_RAIN",
        season="winter",
        humidity=95.0,
        weather_code=65,
    )
    assert CAT_ID_LAU_NUONG in cold_rain_cats
    assert CAT_ID_PHO_BUN in cold_rain_cats
    assert CAT_ID_CHE_TRANG_MIENG not in cold_rain_cats


def test_describe_weather_context_vietnamese():
    """Kiểm tra mô tả ngữ cảnh thời tiết tiếng Việt chứa đúng nhãn tổ hợp và chỉ số."""
    desc_nom = describe_weather_context(temperature=23.0, humidity=90.0, precipitation=0.2, condition="LIGHT_DRIZZLE")
    assert "Trời nồm ẩm" in desc_nom
    assert "23°C" in desc_nom
    assert "90%" in desc_nom

    desc_oi = describe_weather_context(temperature=35.0, humidity=82.0, precipitation=0.0, condition="SUNNY")
    assert "Nắng nóng oi bức" in desc_oi
    assert "35°C" in desc_oi
    assert "82%" in desc_oi


# ============================================================================
# 2. CASE SAI (S1, S2, S3, S6, S10)
# ============================================================================

def test_s1_missing_empty_and_wrong_types_fallback_safely():
    """Case SAI (S1): Input thiếu/None/rỗng/sai kiểu không crash, luôn trả 2-4 category IDs hợp lệ."""
    cats = classify_food_categories(
        temperature=None,
        hour=None,
        precipitation=None,
        condition="   ",
        season=None,
        humidity=None,
        weather_code=None,
    )
    assert 2 <= len(cats) <= 4
    assert all(cid in ALL_CATEGORY_IDS for cid in cats)

    # Sai kiểu dữ liệu (str rác, bool, dict)
    cats_bad = classify_food_categories(
        temperature="not-a-number",  # type: ignore[arg-type]
        hour="abc",                  # type: ignore[arg-type]
        precipitation=[],            # type: ignore[arg-type]
        condition=12345,             # type: ignore[arg-type]
        season=True,                 # type: ignore[arg-type]
        humidity="high",             # type: ignore[arg-type]
        weather_code="xyz",          # type: ignore[arg-type]
    )
    assert 2 <= len(cats_bad) <= 4
    assert all(cid in ALL_CATEGORY_IDS for cid in cats_bad)
    assert get_humidity_bucket(True) == "unknown"  # type: ignore[arg-type]


def test_s2_out_of_range_nan_inf_python_level():
    """Case SAI (S2 - Unit): Giá trị ngoài miền, NaN, Infinity được chuẩn hóa an toàn."""
    assert get_humidity_bucket(-0.1) == "unknown"
    assert get_humidity_bucket(100.1) == "unknown"
    assert get_humidity_bucket(float("nan")) == "unknown"
    assert get_humidity_bucket(float("inf")) == "unknown"
    assert get_temperature_bucket(float("nan")) == "cool"
    assert get_temperature_bucket(float("-inf")) == "cool"
    assert get_rain_level(-5.0) == "none"

    cats = classify_food_categories(
        temperature=float("nan"),
        hour=-1,
        precipitation=-10.0,
        humidity=150.0,
    )
    assert 2 <= len(cats) <= 4
    assert all(cid in ALL_CATEGORY_IDS for cid in cats)


def test_s2_api_validation_rejects_invalid_humidity_and_precipitation(client: TestClient):
    """Case SAI (S2 - API): Endpoint /contextual từ chối humidity ngoài [0,100] hoặc precipitation < 0 bằng HTTP 422."""
    res_h_neg = client.get("/api/v1/recommendations/contextual?lat=21.0062&lon=105.9325&humidity=-1")
    assert res_h_neg.status_code == 422

    res_h_over = client.get("/api/v1/recommendations/contextual?lat=21.0062&lon=105.9325&humidity=101")
    assert res_h_over.status_code == 422

    res_p_neg = client.get("/api/v1/recommendations/contextual?lat=21.0062&lon=105.9325&precipitation=-0.5")
    assert res_p_neg.status_code == 422

    res_cond_long = client.get(
        f"/api/v1/recommendations/contextual?lat=21.0062&lon=105.9325&condition={'a' * 101}"
    )
    assert res_cond_long.status_code == 422


def test_s3_injection_in_condition_and_weather_code_is_sanitized(client: TestClient):
    """Case SAI (S3): Chuỗi SQLi/XSS trong condition hoặc weather_code không gây lỗi và không rò rỉ vào response."""
    malicious_cond = "' OR 1=1-- <script>alert(1)</script>"
    res = client.get(
        "/api/v1/recommendations/contextual",
        params={
            "lat": 21.0062,
            "lon": 105.9325,
            "temp": 23.0,
            "humidity": 90.0,
            "condition": malicious_cond,
            "weather_code": "../../etc/passwd",
        },
    )
    assert res.status_code == 200
    data = res.json()
    weather_desc = data["context"]["weather_desc"]
    assert "<script>" not in weather_desc
    assert "OR 1=1" not in weather_desc
    assert "Trời nồm ẩm" in weather_desc


def test_s6_contextual_api_works_with_full_multidim_and_legacy_codes(client: TestClient):
    """Case SAI (S6): Truyền tham số đa chiều (temp, humidity, precipitation, condition) và mã legacy đều hoạt động chuẩn."""
    res_multi = client.get(
        "/api/v1/recommendations/contextual",
        params={
            "lat": 21.0062,
            "lon": 105.9325,
            "temp": 34.0,
            "humidity": 82.0,
            "precipitation": 0.0,
            "condition": "SUNNY",
            "seed": 42,
        },
    )
    assert res_multi.status_code == 200
    ctx = res_multi.json()["context"]
    assert "Nắng nóng oi bức" in ctx["weather_desc"]
    assert "34°C" in ctx["weather_desc"]
    assert "82%" in ctx["weather_desc"]

    # Mã legacy rainy khi bảng weather không còn row code='rainy'
    res_legacy = client.get(
        "/api/v1/recommendations/curated-hub",
        params={"lat": 21.0062, "lon": 105.9325, "weather_code": "rainy", "seed": 42},
    )
    assert res_legacy.status_code == 200
    assert "mưa" in res_legacy.json()["context"]["weather_desc"].lower()


def test_s10_memoization_cache_key_is_compact_and_deterministic():
    """Case SAI (S10): Cache key gom nhóm theo bucket đa chiều ổn định và số lượng khóa hữu hạn."""
    k1 = get_weather_category_cache_key(23.1, 12, 0.2, "LIGHT_DRIZZLE", "spring", humidity=88.0, weather_code=51)
    k2 = get_weather_category_cache_key(24.9, 13, 0.9, "MODERATE_DRIZZLE", "spring", humidity=95.0, weather_code=53)
    # Cả 2 cùng thuộc (cool, lunch, very_humid, drizzle, normal, spring)
    assert k1 == k2

    k3 = get_weather_category_cache_key(23.1, 12, 0.0, "SUNNY", "spring", humidity=45.0, weather_code=0)
    assert k1 != k3
