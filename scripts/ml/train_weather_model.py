"""Script huấn luyện mô hình phân lớp thời tiết (`RandomForestClassifier`) từ bảng `weather`.

================================================================================
GIẢI THÍCH CHI TIẾT QUY ĐỔI ĐẶC TRƯNG ĐẦU VÀO (X) & NHÃN ĐẦU RA (y)
================================================================================

1. ĐẶC TRƯNG ĐẦU VÀO (Vector 7 chiều `X`, tạo ngầm qua `weather_encoder.encode_weather_features`):
   - [0] `temperature` (°C, float):
       Giữ nguyên giá trị nhiệt độ thực tế, kẹp biên vật lý [-10.0, 48.0] (mặc định 25.0 nếu NULL/NaN).
   - [1] `humidity` (%, float):
       Giữ nguyên độ ẩm tương đối, kẹp biên [0.0, 100.0] (mặc định 70.0 nếu NULL/NaN).
   - [2] `precipitation` (mm, float):
       Giữ nguyên lượng mưa theo giờ, kẹp biên [0.0, 500.0] (mặc định 0.0 nếu NULL/NaN).
   - [3] `condition_score` (thang 1.0 -> 10.0, quy đổi từ `condition` hoặc fallback `weather_code` WMO):
       * SUNNY / CLEAR        -> 1.0  (WMO 0)
       * MAINLY_CLEAR         -> 1.8  (WMO 1)
       * PARTLY_CLOUDY        -> 2.8  (WMO 2)
       * CLOUDY               -> 3.8  (WMO 3)   | OVERCAST -> 4.0 | MIST/FOG/HAZE -> 4.5 (WMO 45,48)
       * LIGHT_DRIZZLE        -> 5.5  (WMO 51)  | DRIZZLE -> 5.8
       * MODERATE_DRIZZLE     -> 6.2  (WMO 53)
       * DENSE_DRIZZLE        -> 6.8  (WMO 55)
       * SLIGHT_RAIN          -> 7.5  (WMO 61,80)
       * MODERATE_RAIN        -> 8.5  (WMO 63,81)
       * HEAVY_RAIN           -> 9.5  (WMO 65,82)
       * THUNDERSTORM         -> 10.0 (WMO 95,96,99)
       (Mặc định 4.0 nếu không nhận diện được).
   - [4] `season_score` (thang 1.0 -> 9.0, quy đổi từ `season`):
       * winter (Đông) -> 1.0
       * spring (Xuân) -> 2.5
       * autumn (Thu)  -> 5.0
       * summer (Hạ)   -> 9.0
       (Mặc định 5.0 nếu NULL/không hợp lệ).
   - [5] `hour_sin` = sin(2 * pi * hour / 24)  (trong [-1.0, 1.0])
   - [6] `hour_cos` = cos(2 * pi * hour / 24)  (trong [-1.0, 1.0])
       Biến đổi tuần hoàn để 23h và 0h liền kề nhau trên vòng tròn 24 giờ (mặc định hour=12).

2. NHÃN ĐẦU RA (Cột `weather.label` — 15 lớp mã số nguyên 0..14):
   [Nhóm Mưa — ưu tiên xét trước theo lượng mưa & `condition_score`]
   -  0 (`heavy_rain_storm`) : precipitation >= 5.0 mm hoặc condition_score >= 9.5
   -  1 (`cold_rainy`)       : (precipitation >= 1.0 hoặc condition_score >= 7.5) và temperature < 18.0°C
   -  2 (`warm_rainy`)       : (precipitation >= 1.0 hoặc condition_score >= 7.5) và temperature >= 18.0°C
   -  3 (`cold_drizzle`)     : (precipitation > 0.0 hoặc condition_score >= 5.5) và temperature < 18.0°C
   -  4 (`humid_drizzle`)    : (precipitation > 0.0 hoặc condition_score >= 5.5) và temperature >= 18.0°C

   [Nhóm Không mưa — phân dải theo Nhiệt độ × Độ ẩm]
   -  5 (`freezing_cold`)    : temperature < 12.0°C
   -  6 (`cold_dry`)         : 12.0 <= temperature < 18.0°C và humidity < 75%
   -  7 (`cold_humid`)       : 12.0 <= temperature < 18.0°C và humidity >= 75%
   -  8 (`cool_pleasant`)    : 18.0 <= temperature < 23.0°C và humidity < 85%
   -  9 (`cool_humid`)       : 18.0 <= temperature < 23.0°C và humidity >= 85%
   - 10 (`warm_pleasant`)    : 23.0 <= temperature < 28.0°C và humidity < 80%
   - 11 (`warm_humid`)       : 23.0 <= temperature < 28.0°C và humidity >= 80%
   - 12 (`hot_sunny`)        : 28.0 <= temperature < 33.0°C và (humidity < 75% hoặc condition_score <= 2.0)
   - 13 (`hot_humid`)        : 28.0 <= temperature < 33.0°C và humidity >= 75%
   - 14 (`extreme_heat`)     : temperature >= 33.0°C
================================================================================
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sqlalchemy import select
from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from server.app.services.weather.encoder import (
    CONDITION_SCORE_MAP,
    SEASON_SCORE_MAP,
    WEATHER_LABEL_NAMES,
    encode_weather_features,
)
from server.app.dbs.session import SessionLocal
from server.app.models.weather import Weather

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

FEATURE_NAMES: Tuple[str, ...] = (
    "temperature",
    "humidity",
    "precipitation",
    "condition_score",
    "season_score",
    "hour_sin",
    "hour_cos",
)

DEFAULT_MODEL_PATH = ROOT_DIR / "server" / "artifacts" / "weather_label_rf.joblib"


def print_encoding_guide() -> None:
    """In bảng tóm tắt quy đổi đặc trưng số ra stdout để dễ đối chiếu khi train."""
    print("=" * 72)
    print("BẢNG QUY ĐỔI ĐẶC TRƯNG ĐẦU VÀO (7 CHIỀU)")
    print("=" * 72)
    print("1) condition -> condition_score:")
    for key, val in CONDITION_SCORE_MAP.items():
        print(f"   - {key:<18} => {val}")
    print("2) season -> season_score:")
    for key, val in SEASON_SCORE_MAP.items():
        print(f"   - {key:<18} => {val}")
    print("3) hour (0..23) -> (hour_sin, hour_cos) = (sin(2*pi*h/24), cos(2*pi*h/24))")
    print("4) temperature [-10..48], humidity [0..100], precipitation [0..500] giữ dạng số thực")
    print("5) weather.label (0..14):")
    for idx, name in WEATHER_LABEL_NAMES.items():
        print(f"   - {idx:>2} => {name}")
    print("=" * 72)


def load_weather_dataset(
    db: Session,
    limit: Optional[int] = None,
) -> Tuple[List[List[float]], List[int]]:
    """Đọc dữ liệu từ bảng `weather` và quy đổi thành cặp (X, y) phục vụ huấn luyện."""
    _SEASON_MAP = {1: "spring", 2: "summer", 3: "autumn", 4: "winter", 5: "all_year"}
    stmt = (
        select(
            Weather.temperature,
            Weather.humidity,
            Weather.precipitation,
            Weather.condition,
            Weather.season_id,
            Weather.hour,
            Weather.weather_code,
            Weather.label,
        )
        .where(Weather.label.is_not(None))
        .order_by(Weather.id.asc())
    )
    if limit is not None:
        if limit <= 0:
            raise ValueError("`limit` phải là số nguyên dương.")
        stmt = stmt.limit(limit)

    rows = db.execute(stmt).all()
    if not rows:
        raise ValueError("Không có bản ghi `weather` nào có `label` để huấn luyện.")

    X: List[List[float]] = []
    y: List[int] = []
    for row in rows:
        feat = encode_weather_features(
            temperature=row.temperature,
            humidity=row.humidity,
            precipitation=row.precipitation,
            condition=row.condition,
            season=_SEASON_MAP.get(row.season_id),
            hour=row.hour,
            weather_code=row.weather_code,
        )
        X.append(feat.to_list())
        y.append(int(row.label))

    if len(set(y)) < 2:
        raise ValueError("Dữ liệu huấn luyện cần ít nhất 2 nhãn `label` khác nhau.")

    return X, y


def train_weather_classifier(
    X: List[List[float]],
    y: List[int],
    test_size: float = 0.2,
    random_state: int = 42,
    n_estimators: int = 100,
    max_depth: Optional[int] = 16,
) -> Dict[str, Any]:
    """Huấn luyện RandomForestClassifier và trả về model cùng các chỉ số đánh giá."""
    if not X or not y or len(X) != len(y):
        raise ValueError("Tập dữ liệu X và y phải khác rỗng và có cùng số lượng mẫu.")
    if not (0.0 < test_size < 1.0):
        raise ValueError("`test_size` phải nằm trong khoảng (0.0, 1.0).")

    # Chỉ stratify khi mỗi lớp có đủ >= 2 mẫu và số mẫu test đủ chứa các lớp
    min_class_count = min(y.count(lbl) for lbl in set(y))
    n_test = int(round(len(y) * test_size))
    stratify_arg = y if (min_class_count >= 2 and n_test >= len(set(y))) else None

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=stratify_arg,
    )

    model = RandomForestClassifier(
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=random_state,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    acc = float(accuracy_score(y_test, y_pred))
    report = classification_report(y_test, y_pred, zero_division=0)
    importances = dict(zip(FEATURE_NAMES, [round(float(v), 6) for v in model.feature_importances_]))

    return {
        "model": model,
        "accuracy": acc,
        "report": report,
        "feature_importances": importances,
        "train_size": len(X_train),
        "test_size": len(X_test),
        "classes": list(model.classes_),
    }


def save_model_artifact(model: Any, classes: List[int], output_path: Path) -> Path:
    """Lưu mô hình đã huấn luyện và metadata đặc trưng ra file `.joblib`."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model": model,
        "feature_names": list(FEATURE_NAMES),
        "classes": [int(c) for c in classes],
        "label_names": WEATHER_LABEL_NAMES,
        "condition_score_map": CONDITION_SCORE_MAP,
        "season_score_map": SEASON_SCORE_MAP,
    }
    joblib.dump(payload, output_path, compress=3)
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Huấn luyện model phân loại nhãn thời tiết từ bảng `weather`.")
    parser.add_argument("--limit", type=int, default=None, help="Giới hạn số dòng đọc từ DB (mặc định: toàn bộ).")
    parser.add_argument("--test-size", type=float, default=0.2, help="Tỷ lệ tập kiểm thử (mặc định: 0.2).")
    parser.add_argument("--n-estimators", type=int, default=100, help="Số cây RandomForest (mặc định: 100).")
    parser.add_argument("--output", type=Path, default=DEFAULT_MODEL_PATH, help="Đường dẫn file lưu model.")
    parser.add_argument("--no-save", action="store_true", help="Không ghi file model ra đĩa.")
    args = parser.parse_args()

    print_encoding_guide()

    with SessionLocal() as db:
        logger.info("Đang tải dữ liệu `weather` từ PostgreSQL...")
        X, y = load_weather_dataset(db, limit=args.limit)

    logger.info("Đã nạp %d mẫu (%d nhãn). Bắt đầu huấn luyện...", len(X), len(set(y)))
    result = train_weather_classifier(
        X,
        y,
        test_size=args.test_size,
        n_estimators=args.n_estimators,
    )

    print(f"\nTrain samples: {result['train_size']:,} | Test samples: {result['test_size']:,}")
    print(f"Accuracy trên tập test: {result['accuracy']:.6f}")
    print("\nĐộ quan trọng của từng đặc trưng (Feature Importances):")
    for fname, imp in sorted(result["feature_importances"].items(), key=lambda item: item[1], reverse=True):
        print(f"  - {fname:<18}: {imp:.6f}")
    print("\nBáo cáo chi tiết từng nhãn (Classification Report):")
    print(result["report"])

    if not args.no_save:
        saved = save_model_artifact(result["model"], result["classes"], args.output)
        logger.info("Đã lưu model tại: %s", saved)


if __name__ == "__main__":
    main()
