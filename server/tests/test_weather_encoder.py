"""Kiểm thử unit & integration cho module tính ngầm điểm thời tiết -> 15 mã nhãn số (0..14)
(`weather_encoder`) và backfill cột `weather.label` trên PostgreSQL test DB (`ptc1_test_db`).
"""

import math
from sqlalchemy import text
from sqlalchemy.orm import Session

from scripts.backfill_weather_numeric import backfill_weather_labels
from server.app.core.weather_encoder import (
    CONDITION_SCORE_MAP,
    DEFAULT_CONDITION_SCORE,
    DEFAULT_HUMIDITY,
    DEFAULT_PRECIPITATION,
    DEFAULT_SEASON_SCORE,
    DEFAULT_TEMPERATURE,
    SEASON_SCORE_MAP,
    WEATHER_LABEL_NAMES,
    WEATHER_LABELS,
    compute_weather_label,
    encode_condition,
    encode_hour_cyclical,
    encode_season,
    encode_weather_features,
    get_weather_label_name,
    normalize_to_db_condition,
    predict_weather_label,
)
from server.app.models.weather import Weather


def test_encode_all_db_conditions_and_seasons_happy_path():
    """Happy path: Toàn bộ 10 condition và 4 season chuẩn trong DB quy đổi đúng thang điểm."""
    for cond, expected_score in CONDITION_SCORE_MAP.items():
        assert encode_condition(cond) == expected_score

    for season, expected_score in SEASON_SCORE_MAP.items():
        assert encode_season(season) == expected_score

    feat = encode_weather_features(
        temperature=33.5,
        humidity=65.0,
        precipitation=0.0,
        condition="SUNNY",
        season="summer",
        hour=12,
        weather_code=0,
    )
    assert feat.temperature == 33.5
    assert feat.humidity == 65.0
    assert feat.precipitation == 0.0
    assert feat.condition_score == 1.0
    assert feat.season_score == 9.0
    assert feat.hour_sin == 0.0
    assert feat.hour_cos == -1.0
    assert len(feat.to_list()) == 7


def test_compute_all_15_weather_labels_and_boundaries():
    """Happy path & S2 (Biên): Kiểm chứng đủ 15 mã nhãn số (0..14) và các ngưỡng biên nhiệt/ẩm/mưa."""
    cases = [
        # 5 nhãn mưa (0..4)
        ({"temperature": 25.0, "humidity": 90.0, "precipitation": 5.0, "condition": "HEAVY_RAIN"}, 0),
        ({"temperature": 28.0, "humidity": 85.0, "precipitation": 0.0, "condition": "THUNDERSTORM"}, 0),
        ({"temperature": 17.9, "humidity": 90.0, "precipitation": 1.0, "condition": "SLIGHT_RAIN"}, 1),
        ({"temperature": 18.0, "humidity": 90.0, "precipitation": 1.0, "condition": "MODERATE_RAIN"}, 2),
        ({"temperature": 17.9, "humidity": 92.0, "precipitation": 0.2, "condition": "LIGHT_DRIZZLE"}, 3),
        ({"temperature": 18.0, "humidity": 92.0, "precipitation": 0.2, "condition": "MODERATE_DRIZZLE"}, 4),
        # 10 nhãn không mưa (5..14)
        ({"temperature": 11.9, "humidity": 70.0, "precipitation": 0.0, "condition": "CLOUDY"}, 5),
        ({"temperature": 12.0, "humidity": 74.9, "precipitation": 0.0, "condition": "SUNNY"}, 6),
        ({"temperature": 12.0, "humidity": 75.0, "precipitation": 0.0, "condition": "CLOUDY"}, 7),
        ({"temperature": 18.0, "humidity": 84.9, "precipitation": 0.0, "condition": "PARTLY_CLOUDY"}, 8),
        ({"temperature": 18.0, "humidity": 85.0, "precipitation": 0.0, "condition": "CLOUDY"}, 9),
        ({"temperature": 23.0, "humidity": 79.9, "precipitation": 0.0, "condition": "MAINLY_CLEAR"}, 10),
        ({"temperature": 23.0, "humidity": 80.0, "precipitation": 0.0, "condition": "CLOUDY"}, 11),
        ({"temperature": 28.0, "humidity": 74.9, "precipitation": 0.0, "condition": "CLOUDY"}, 12),
        ({"temperature": 28.0, "humidity": 82.0, "precipitation": 0.0, "condition": "SUNNY"}, 12),
        ({"temperature": 28.0, "humidity": 75.0, "precipitation": 0.0, "condition": "CLOUDY"}, 13),
        ({"temperature": 33.0, "humidity": 65.0, "precipitation": 0.0, "condition": "SUNNY"}, 14),
    ]
    produced = set()
    for kwargs, expected in cases:
        label = compute_weather_label(**kwargs)
        assert isinstance(label, int)
        assert label == expected
        assert get_weather_label_name(label) == WEATHER_LABEL_NAMES[label]
        produced.add(label)

    assert produced == set(WEATHER_LABELS)


def test_encode_hour_cyclical_continuity_and_boundaries():
    """S2 (Biên): 23h và 0h liền kề nhau trên vòng tròn 24h; giá trị biên/ngoài miền không lỗi."""
    sin_23, cos_23 = encode_hour_cyclical(23)
    sin_0, cos_0 = encode_hour_cyclical(0)
    dist_23_0 = math.hypot(sin_23 - sin_0, cos_23 - cos_0)
    assert dist_23_0 < 0.3

    assert encode_hour_cyclical(24) == (sin_0, cos_0)
    assert encode_hour_cyclical(-1) == (sin_23, cos_23)


def test_s1_missing_null_and_wrong_types_safe_defaults():
    """S1 (Thiếu/rỗng/sai kiểu): None, chuỗi rỗng, bool, NaN/Inf không crash và trả mặc định an toàn."""
    feat = encode_weather_features(
        temperature=None,
        humidity="",
        precipitation=True,
        condition=None,
        season=None,
        hour=None,
        weather_code=None,
    )
    assert feat.temperature == DEFAULT_TEMPERATURE
    assert feat.humidity == DEFAULT_HUMIDITY
    assert feat.precipitation == DEFAULT_PRECIPITATION
    assert feat.condition_score == DEFAULT_CONDITION_SCORE
    assert feat.season_score == DEFAULT_SEASON_SCORE
    assert feat.hour_sin == 0.0
    assert feat.hour_cos == -1.0

    # Fallback nhãn mặc định (25°C, 70%, 0mm -> 10: warm_pleasant)
    assert compute_weather_label(temperature=None, humidity="", precipitation=True) == 10

    feat_nan = encode_weather_features(temperature=float("nan"), humidity=float("inf"), hour=float("nan"))
    assert feat_nan.temperature == DEFAULT_TEMPERATURE
    assert feat_nan.humidity == DEFAULT_HUMIDITY


def test_s2_out_of_range_clipping():
    """S2 (Ngoài miền): Nhiệt độ, độ ẩm, lượng mưa vượt ngưỡng vật lý bị kẹp (clip) đúng biên."""
    feat_low = encode_weather_features(temperature=-999.0, humidity=-50.0, precipitation=-10.0)
    assert feat_low.temperature == -10.0
    assert feat_low.humidity == 0.0
    assert feat_low.precipitation == 0.0
    assert compute_weather_label(temperature=-999.0, humidity=-50.0, precipitation=-10.0) == 5

    feat_high = encode_weather_features(temperature=999.0, humidity=250.0, precipitation=9999.0)
    assert feat_high.temperature == 48.0
    assert feat_high.humidity == 100.0
    assert feat_high.precipitation == 500.0
    assert compute_weather_label(temperature=999.0, humidity=250.0, precipitation=9999.0) == 0


def test_s4_unknown_strings_wmo_fallback_and_injection_safe():
    """S4 (Chuỗi lạ / OpenWeatherMap / SQLi): Map từ khóa, fallback WMO hoặc mặc định an toàn."""
    assert encode_condition("  partly cloudy ") == 2.8
    assert encode_condition("Thunderstorm with heavy rain") == 10.0
    assert encode_condition("", weather_code=63) == 8.5
    assert encode_condition("'; DROP TABLE weather;--") == DEFAULT_CONDITION_SCORE
    assert encode_season("Mùa Đông") == 1.0
    assert encode_season("<script>alert(1)</script>") == DEFAULT_SEASON_SCORE
    assert compute_weather_label(temperature=26.0, humidity=70.0, precipitation=0.0, condition="'; DROP TABLE weather;--", weather_code=63) == 2


def test_s8_s9_backfill_weather_labels_idempotent_and_preserves_data(db_session: Session):
    """S8 & S9 (DB Integrity & Idempotency): Backfill ghi đúng `label` số (0..14), giữ nguyên dữ liệu gốc và idempotent."""
    w1 = Weather(
        code="TEST_LBL_SUNNY_01",
        pattern_code="TEST_LBL",
        hour=6,
        name="Test Sunny Morning",
        temperature=28.5,
        humidity=60.0,
        precipitation=0.0,
        weather_code=0,
        condition="SUNNY",
        season="summer",
    )
    w2 = Weather(
        code="TEST_LBL_RAIN_02",
        pattern_code="TEST_LBL",
        hour=19,
        name="Test Heavy Rain Evening",
        temperature=16.0,
        humidity=92.0,
        precipitation=12.5,
        weather_code=65,
        condition="HEAVY_RAIN",
        season="winter",
    )
    db_session.add_all([w1, w2])
    db_session.flush()

    count1 = backfill_weather_labels(db_session, batch_size=100)
    assert count1 >= 2

    row1 = db_session.execute(
        text("SELECT name, temperature, label FROM weather WHERE code = :c"),
        {"c": "TEST_LBL_SUNNY_01"},
    ).fetchone()
    assert row1.name == "Test Sunny Morning"
    assert row1.temperature == 28.5
    assert row1.label == 12  # hot_sunny

    count2 = backfill_weather_labels(db_session, batch_size=100)
    assert count2 == count1

    row2 = db_session.execute(
        text("SELECT label FROM weather WHERE code = :c"),
        {"c": "TEST_LBL_RAIN_02"},
    ).fetchone()
    assert row2.label == 0  # heavy_rain_storm


def test_normalize_to_db_condition_and_predict_label():
    """Happy path & S1/S4: Chuẩn hóa cụm từ OpenWeatherMap sang 10 cụm từ chuẩn DB rồi suy ra mã nhãn 0..14."""
    assert normalize_to_db_condition(condition="Clear", weather_id=800) == "SUNNY"
    assert normalize_to_db_condition(condition="Clouds", description="ít mây", weather_id=801) == "MAINLY_CLEAR"
    assert normalize_to_db_condition(condition="Clouds", description="mây thưa", weather_id=802) == "PARTLY_CLOUDY"
    assert normalize_to_db_condition(condition="Clouds", description="mây cụm", weather_id=804) == "CLOUDY"
    assert normalize_to_db_condition(condition="Drizzle", weather_id=300) == "LIGHT_DRIZZLE"
    assert normalize_to_db_condition(condition="Rain", weather_id=500) == "SLIGHT_RAIN"
    assert normalize_to_db_condition(condition="Rain", weather_id=501) == "MODERATE_RAIN"
    assert normalize_to_db_condition(condition="Thunderstorm", weather_id=202) == "HEAVY_RAIN"

    # Không có weather_id -> suy từ chuỗi tiếng Việt / lượng mưa & S1/S4 fallback an toàn
    assert normalize_to_db_condition(condition=None, description="Mưa phùn nhẹ", precipitation=0.2) == "LIGHT_DRIZZLE"
    assert normalize_to_db_condition(condition=None, description=None, weather_id=None, precipitation=0.0) == "CLOUDY"
    assert normalize_to_db_condition(condition="'; DROP TABLE weather;--", weather_id="bad") == "CLOUDY"

    # Predict label từ cụm từ DB chuẩn
    lbl = predict_weather_label(
        temperature=35.0,
        humidity=60.0,
        precipitation=0.0,
        condition="SUNNY",
        season="summer",
        hour=13,
        weather_code=0,
    )
    assert lbl == 14  # extreme_heat
