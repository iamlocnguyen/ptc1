"""Kiểm thử unit & integration cho script huấn luyện `scripts/ml/train_weather_model.py`."""

from pathlib import Path
import joblib
import pytest
from sqlalchemy.orm import Session

from scripts.ml.train_weather_model import (
    FEATURE_NAMES,
    load_weather_dataset,
    save_model_artifact,
    train_weather_classifier,
)
from server.app.models.weather import Weather


def test_load_train_and_save_weather_model_happy_path(db_session: Session, tmp_path: Path):
    """Happy path: Đọc dữ liệu `weather` (label số 0..14), huấn luyện RandomForest, lưu và nạp lại model."""
    samples = [
        ("TRN_01", 10.0, 70.0, 0.0, "CLOUDY", "winter", 6, 3, 5),
        ("TRN_02", 11.0, 72.0, 0.0, "CLOUDY", "winter", 7, 3, 5),
        ("TRN_03", 15.0, 60.0, 0.0, "SUNNY", "winter", 10, 0, 6),
        ("TRN_04", 16.0, 65.0, 0.0, "SUNNY", "winter", 11, 0, 6),
        ("TRN_05", 25.0, 70.0, 0.0, "PARTLY_CLOUDY", "autumn", 14, 2, 10),
        ("TRN_06", 26.0, 68.0, 0.0, "MAINLY_CLEAR", "autumn", 15, 1, 10),
        ("TRN_07", 34.0, 60.0, 0.0, "SUNNY", "summer", 13, 0, 14),
        ("TRN_08", 35.5, 58.0, 0.0, "SUNNY", "summer", 14, 0, 14),
        ("TRN_09", 24.0, 95.0, 12.0, "HEAVY_RAIN", "summer", 18, 65, 0),
        ("TRN_10", 23.0, 96.0, 8.5, "HEAVY_RAIN", "summer", 19, 65, 0),
    ]
    for code, temp, hum, precip, cond, season, hour, wmo, label in samples:
        db_session.add(
            Weather(
                code=code,
                pattern_code="TEST_TRN",
                hour=hour,
                name=f"Train {code}",
                temperature=temp,
                humidity=hum,
                precipitation=precip,
                weather_code=wmo,
                condition=cond,
                season=season,
                label=label,
            )
        )
    db_session.flush()

    X, y = load_weather_dataset(db_session)
    assert len(X) >= 10
    assert len(X[0]) == len(FEATURE_NAMES)
    assert all(isinstance(lbl, int) for lbl in y)

    result = train_weather_classifier(X, y, test_size=0.3, n_estimators=20, random_state=42)
    assert 0.0 <= result["accuracy"] <= 1.0
    assert set(result["feature_importances"].keys()) == set(FEATURE_NAMES)

    model_file = save_model_artifact(result["model"], result["classes"], tmp_path / "model.joblib")
    assert model_file.exists()

    loaded = joblib.load(model_file)
    assert loaded["feature_names"] == list(FEATURE_NAMES)
    preds = loaded["model"].predict([X[0]])
    assert len(preds) == 1


def test_s1_s3_load_empty_or_single_class_raises(db_session: Session):
    """S1 & S3: DB không có nhãn hoặc chỉ có 1 lớp phải báo lỗi rõ ràng, không train bừa."""
    db_session.add(
        Weather(
            code="TRN_SINGLE_01",
            pattern_code="TEST_TRN",
            hour=12,
            name="Single Class",
            temperature=25.0,
            humidity=70.0,
            precipitation=0.0,
            condition="SUNNY",
            season="autumn",
            label=10,
        )
    )
    db_session.flush()

    with pytest.raises(ValueError):
        load_weather_dataset(db_session, limit=1)

    with pytest.raises(ValueError):
        load_weather_dataset(db_session, limit=0)


def test_s2_invalid_test_size_raises():
    """S2 (Ngoài miền): `test_size` <= 0 hoặc >= 1 phải bị từ chối."""
    X = [[25.0, 70.0, 0.0, 1.0, 5.0, 0.0, -1.0], [10.0, 80.0, 0.0, 3.8, 1.0, 1.0, 0.0]]
    y = [10, 5]

    with pytest.raises(ValueError):
        train_weather_classifier(X, y, test_size=0.0)
    with pytest.raises(ValueError):
        train_weather_classifier(X, y, test_size=1.0)
