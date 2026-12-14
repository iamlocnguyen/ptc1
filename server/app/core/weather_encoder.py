# pyright: reportExplicitAny=error, reportUnknownParameterType=error
"""Module quy đổi các thuộc tính thời tiết (chữ & chu kỳ) sang vector số chuẩn hóa.

Dựa trên phân bố dữ liệu thật của 96,000 mẫu thời tiết trong bảng `weather`:
  - `condition`: 10 trạng thái chuẩn (SUNNY, MAINLY_CLEAR, PARTLY_CLOUDY, CLOUDY,
    LIGHT_DRIZZLE, MODERATE_DRIZZLE, DENSE_DRIZZLE, SLIGHT_RAIN, MODERATE_RAIN, HEAVY_RAIN)
    cộng thêm alias mở rộng từ OpenWeatherMap (CLEAR, MIST, FOG, THUNDERSTORM...).
  - `season`: 4 mùa (winter, spring, autumn, summer).
  - `hour` (0..23): biến đổi tuần hoàn lượng giác (hour_sin, hour_cos) để 23h và 0h liền kề nhau.
"""

import logging
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple, cast

from server.app.typedefs.common import NumericInput, OptionalTextInput
from server.app.typedefs.weather import WeatherArtifactBundle

logger = logging.getLogger(__name__)
_RF_ARTIFACT_CACHE: Optional[WeatherArtifactBundle] = None
_DEFAULT_RF_ARTIFACT_PATH = Path(__file__).resolve().parents[2] / "artifacts" / "weather_label_rf.joblib"

# Bảng quy ước điểm cho trạng thái thời tiết `condition` (thang 0.0 -> 10.0: khô ráo/nắng -> mây -> mưa/dông)
CONDITION_SCORE_MAP: Dict[str, float] = {
    "SUNNY": 1.0,
    "CLEAR": 1.0,
    "MAINLY_CLEAR": 1.8,
    "PARTLY_CLOUDY": 2.8,
    "CLOUDY": 3.8,
    "OVERCAST": 4.0,
    "MIST": 4.5,
    "FOG": 4.5,
    "HAZE": 4.5,
    "LIGHT_DRIZZLE": 5.5,
    "DRIZZLE": 5.8,
    "MODERATE_DRIZZLE": 6.2,
    "DENSE_DRIZZLE": 6.8,
    "SLIGHT_RAIN": 7.5,
    "LIGHT_RAIN": 7.5,
    "MODERATE_RAIN": 8.5,
    "RAIN": 8.5,
    "HEAVY_RAIN": 9.5,
    "THUNDERSTORM": 10.0,
}

# Ánh xạ fallback từ mã WMO (weather_code) khi chuỗi `condition` bị trống/không nhận diện được
WMO_CODE_SCORE_MAP: Dict[int, float] = {
    0: 1.0,   # SUNNY
    1: 1.8,   # MAINLY_CLEAR
    2: 2.8,   # PARTLY_CLOUDY
    3: 3.8,   # CLOUDY
    45: 4.5,  # FOG
    48: 4.5,  # FOG
    51: 5.5,  # LIGHT_DRIZZLE
    53: 6.2,  # MODERATE_DRIZZLE
    55: 6.8,  # DENSE_DRIZZLE
    61: 7.5,  # SLIGHT_RAIN
    63: 8.5,  # MODERATE_RAIN
    65: 9.5,  # HEAVY_RAIN
    80: 7.5,
    81: 8.5,
    82: 9.5,
    95: 10.0,
    96: 10.0,
    99: 10.0,
}

# Bảng quy ước điểm cho 4 mùa (theo đặc trưng nhiệt-ẩm miền Bắc Việt Nam)
SEASON_SCORE_MAP: Dict[str, float] = {
    "winter": 1.0,
    "spring": 2.5,
    "autumn": 5.0,
    "summer": 9.0,
}

DEFAULT_CONDITION_SCORE = 4.0
DEFAULT_SEASON_SCORE = 5.0
DEFAULT_TEMPERATURE = 25.0
DEFAULT_HUMIDITY = 70.0
DEFAULT_PRECIPITATION = 0.0
DEFAULT_HOUR = 12


@dataclass(frozen=True)
class EncodedWeatherFeatures:
    """Vector đặc trưng số của một bản ghi thời tiết."""

    temperature: float
    humidity: float
    precipitation: float
    condition_score: float
    season_score: float
    hour_sin: float
    hour_cos: float

    def to_list(self) -> List[float]:
        """Trả về vector 7 chiều theo đúng thứ tự chuẩn phục vụ scaler/model."""
        return [
            self.temperature,
            self.humidity,
            self.precipitation,
            self.condition_score,
            self.season_score,
            self.hour_sin,
            self.hour_cos,
        ]


def _safe_clip_float(value: NumericInput, min_val: float, max_val: float, default: float) -> float:
    """Chuyển đổi an toàn sang float và kẹp trong miền vật lý [min_val, max_val]."""
    if value is None or isinstance(value, bool):
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(num) or math.isinf(num):
        return default
    return max(min_val, min(max_val, num))


def encode_condition(
    condition: OptionalTextInput,
    weather_code: NumericInput = None,
) -> float:
    """Quy đổi chuỗi trạng thái thời tiết (hoặc mã WMO) sang thang điểm 0.0 -> 10.0."""
    if isinstance(condition, str):
        norm = condition.strip().upper().replace("-", "_").replace(" ", "_")
        if norm in CONDITION_SCORE_MAP:
            return CONDITION_SCORE_MAP[norm]

        # Keyword fallback cho chuỗi mô tả tự do từ OpenWeatherMap / API ngoài
        if norm:
            if any(k in norm for k in ("THUNDER", "STORM", "SQUALL")):
                return 10.0
            if "HEAVY" in norm and "RAIN" in norm:
                return 9.5
            if "MODERATE" in norm and "RAIN" in norm:
                return 8.5
            if any(k in norm for k in ("SLIGHT_RAIN", "LIGHT_RAIN")):
                return 7.5
            if "RAIN" in norm:
                return 8.5
            if "DENSE" in norm and "DRIZZLE" in norm:
                return 6.8
            if "MODERATE" in norm and "DRIZZLE" in norm:
                return 6.2
            if "DRIZZLE" in norm:
                return 5.5
            if any(k in norm for k in ("FOG", "MIST", "HAZE")):
                return 4.5
            if "PARTLY" in norm and "CLOUD" in norm:
                return 2.8
            if "CLOUD" in norm or "OVERCAST" in norm:
                return 3.8
            if "MAINLY" in norm and "CLEAR" in norm:
                return 1.8
            if "SUN" in norm or "CLEAR" in norm:
                return 1.0

    # Fallback sang mã WMO nếu condition trống hoặc không khớp từ khóa
    if weather_code is not None and not isinstance(weather_code, bool):
        try:
            wmo = int(float(weather_code)) if isinstance(weather_code, str) else int(weather_code)
            if wmo in WMO_CODE_SCORE_MAP:
                return WMO_CODE_SCORE_MAP[wmo]
        except (TypeError, ValueError):
            pass

    return DEFAULT_CONDITION_SCORE


def encode_season(season: OptionalTextInput) -> float:
    """Quy đổi tên mùa (spring/summer/autumn/winter) sang điểm số."""
    if not isinstance(season, str):
        return DEFAULT_SEASON_SCORE
    norm = season.strip().lower()
    if norm in SEASON_SCORE_MAP:
        return SEASON_SCORE_MAP[norm]
    if "win" in norm or "đông" in norm:
        return 1.0
    if "spr" in norm or "xuân" in norm:
        return 2.5
    if "aut" in norm or "fall" in norm or "thu" in norm:
        return 5.0
    if "sum" in norm or "hè" in norm or "hạ" in norm:
        return 9.0
    return DEFAULT_SEASON_SCORE


def encode_hour_cyclical(hour: NumericInput) -> Tuple[float, float]:
    """Biến đổi giờ trong ngày (0..23) sang tọa độ tuần hoàn (hour_sin, hour_cos)."""
    if hour is None or isinstance(hour, bool):
        h = DEFAULT_HOUR
    else:
        try:
            num = float(hour)
            if math.isnan(num) or math.isinf(num):
                h = DEFAULT_HOUR
            else:
                h = int(num) % 24
        except (TypeError, ValueError):
            h = DEFAULT_HOUR

    angle = (2.0 * math.pi * h) / 24.0
    return round(math.sin(angle), 6), round(math.cos(angle), 6)


def encode_weather_features(
    temperature: NumericInput = None,
    humidity: NumericInput = None,
    precipitation: NumericInput = None,
    condition: OptionalTextInput = None,
    season: OptionalTextInput = None,
    hour: NumericInput = None,
    weather_code: NumericInput = None,
) -> EncodedWeatherFeatures:
    """Chuẩn hóa và quy đổi toàn bộ thông số thời tiết thành vector đặc trưng số 7 chiều."""
    temp_clean = _safe_clip_float(temperature, -10.0, 48.0, DEFAULT_TEMPERATURE)
    humidity_clean = _safe_clip_float(humidity, 0.0, 100.0, DEFAULT_HUMIDITY)
    precip_clean = _safe_clip_float(precipitation, 0.0, 500.0, DEFAULT_PRECIPITATION)
    cond_score = encode_condition(condition, weather_code=weather_code)
    season_score = encode_season(season)
    h_sin, h_cos = encode_hour_cyclical(hour)

    return EncodedWeatherFeatures(
        temperature=round(temp_clean, 4),
        humidity=round(humidity_clean, 4),
        precipitation=round(precip_clean, 4),
        condition_score=cond_score,
        season_score=season_score,
        hour_sin=h_sin,
        hour_cos=h_cos,
    )


# 15 nhãn ngữ cảnh thời tiết chi tiết (mã số nguyên 0..14) cho cột `weather.label`
WEATHER_LABEL_NAMES: Dict[int, str] = {
    0: "heavy_rain_storm",
    1: "cold_rainy",
    2: "warm_rainy",
    3: "cold_drizzle",
    4: "humid_drizzle",
    5: "freezing_cold",
    6: "cold_dry",
    7: "cold_humid",
    8: "cool_pleasant",
    9: "cool_humid",
    10: "warm_pleasant",
    11: "warm_humid",
    12: "hot_sunny",
    13: "hot_humid",
    14: "extreme_heat",
}
WEATHER_LABEL_IDS: Dict[str, int] = {name: idx for idx, name in WEATHER_LABEL_NAMES.items()}
WEATHER_LABELS: tuple[int, ...] = tuple(WEATHER_LABEL_NAMES.keys())


def get_weather_label_name(label_id: Optional[int]) -> str:
    """Trả về tên mô tả của mã nhãn số (0..14)."""
    if label_id is None:
        return "unknown"
    return WEATHER_LABEL_NAMES.get(label_id, "unknown")


def normalize_to_db_condition(
    condition: OptionalTextInput = None,
    description: OptionalTextInput = None,
    weather_id: NumericInput = None,
    precipitation: NumericInput = None,
) -> str:
    """Chuẩn hóa trạng thái thời tiết từ API ngoài (OpenWeatherMap) sang cụm từ chuẩn của bảng `weather`.

    Các cụm từ chuẩn trong DB:
      SUNNY, MAINLY_CLEAR, PARTLY_CLOUDY, CLOUDY,
      LIGHT_DRIZZLE, MODERATE_DRIZZLE, DENSE_DRIZZLE,
      SLIGHT_RAIN, MODERATE_RAIN, HEAVY_RAIN.
    """
    precip = _safe_clip_float(precipitation, 0.0, 500.0, 0.0)

    # 1. Nếu có mã OWM / WMO hợp lệ thì ưu tiên ánh xạ chính xác theo mã
    if weather_id is not None and not isinstance(weather_id, bool):
        try:
            wid = int(float(weather_id)) if isinstance(weather_id, str) else int(weather_id)
            if 200 <= wid < 300:
                return "HEAVY_RAIN"
            if wid in (300, 310, 51):
                return "LIGHT_DRIZZLE"
            if wid in (301, 311, 321, 53):
                return "MODERATE_DRIZZLE"
            if wid in (302, 312, 313, 314, 55):
                return "DENSE_DRIZZLE"
            if wid in (500, 520, 61, 80):
                return "SLIGHT_RAIN"
            if wid in (501, 521, 63, 81):
                return "MODERATE_RAIN"
            if wid in (502, 503, 504, 511, 522, 531, 65, 82, 95, 96, 99):
                return "HEAVY_RAIN"
            if wid in (800, 0):
                return "SUNNY"
            if wid in (801, 1):
                return "MAINLY_CLEAR"
            if wid in (802, 2):
                return "PARTLY_CLOUDY"
            if wid in (803, 804, 3, 45, 48) or (700 <= wid < 800):
                return "CLOUDY"
        except (TypeError, ValueError):
            pass

    # 2. Nếu có lượng mưa thực đo > 0 dù mã không rõ -> phân theo lượng mưa
    if precip >= 7.5:
        return "HEAVY_RAIN"
    if precip >= 2.5:
        return "MODERATE_RAIN"
    if precip >= 1.0:
        return "SLIGHT_RAIN"
    if precip >= 0.4:
        return "MODERATE_DRIZZLE"
    if precip > 0.0:
        return "LIGHT_DRIZZLE"

    # 3. Chuẩn hóa theo chuỗi `condition` / `description` (Anh & Việt)
    combined = f"{condition or ''} {description or ''}".strip().upper().replace("-", "_").replace(" ", "_")
    if combined:
        if any(k in combined for k in ("HEAVY_RAIN", "THUNDER", "STORM", "SQUALL", "MƯA_TO", "MƯA_RẤT_TO", "DÔNG", "BÃO")):
            return "HEAVY_RAIN"
        if any(k in combined for k in ("MODERATE_RAIN", "MƯA_VỪA", "MƯA_RÀO")):
            return "MODERATE_RAIN"
        if any(k in combined for k in ("SLIGHT_RAIN", "LIGHT_RAIN", "RAIN", "MƯA_NHẸ", "MƯA")):
            return "SLIGHT_RAIN"
        if any(k in combined for k in ("DENSE_DRIZZLE", "MƯA_PHÙN_DÀY")):
            return "DENSE_DRIZZLE"
        if any(k in combined for k in ("MODERATE_DRIZZLE", "MƯA_PHÙN_VỪA")):
            return "MODERATE_DRIZZLE"
        if any(k in combined for k in ("DRIZZLE", "MƯA_PHÙN")):
            return "LIGHT_DRIZZLE"
        if any(k in combined for k in ("PARTLY_CLOUDY", "FEW_CLOUDS", "SCATTERED_CLOUDS", "MÂY_THƯA", "MÂY_RẢI_RÁC")):
            return "PARTLY_CLOUDY"
        if any(k in combined for k in ("MAINLY_CLEAR", "ÍT_MÂY")):
            return "MAINLY_CLEAR"
        if any(k in combined for k in ("CLOUD", "OVERCAST", "MIST", "FOG", "HAZE", "MÂY", "ÂM_U", "SƯƠNG")):
            return "CLOUDY"
        if any(k in combined for k in ("SUNNY", "CLEAR", "QUANG", "NẮNG")):
            return "SUNNY"

    return "CLOUDY"


def _load_rf_artifact() -> Optional[WeatherArtifactBundle]:
    """Nạp singleton model RandomForest đã huấn luyện nếu tồn tại trên đĩa."""
    global _RF_ARTIFACT_CACHE
    if _RF_ARTIFACT_CACHE is not None:
        return _RF_ARTIFACT_CACHE
    if not _DEFAULT_RF_ARTIFACT_PATH.exists():
        return None
    try:
        import joblib
        loaded = joblib.load(_DEFAULT_RF_ARTIFACT_PATH)
        if not isinstance(loaded, dict) or "model" not in loaded:
            return None
        _RF_ARTIFACT_CACHE = cast(WeatherArtifactBundle, loaded)
        return _RF_ARTIFACT_CACHE
    except Exception as exc:
        logger.warning("Không thể nạp model %s, dùng rule tính ngầm: %s", _DEFAULT_RF_ARTIFACT_PATH, exc)
        return None


def predict_weather_label(
    temperature: NumericInput = None,
    humidity: NumericInput = None,
    precipitation: NumericInput = None,
    condition: OptionalTextInput = None,
    season: OptionalTextInput = None,
    hour: NumericInput = None,
    weather_code: NumericInput = None,
    use_model: bool = True,
) -> int:
    """Đưa thông số thời tiết (đã chuẩn hóa cụm từ DB) về mã nhãn số nguyên `label` (0..14)."""
    if use_model:
        artifact = _load_rf_artifact()
        if artifact and "model" in artifact:
            try:
                feat = encode_weather_features(
                    temperature=temperature,
                    humidity=humidity,
                    precipitation=precipitation,
                    condition=condition,
                    season=season,
                    hour=hour,
                    weather_code=weather_code,
                )
                pred = artifact["model"].predict([feat.to_list()])[0]
                return int(pred)
            except Exception as exc:
                logger.warning("Lỗi dự đoán từ RF model, fallback sang compute_weather_label: %s", exc)

    return compute_weather_label(
        temperature=temperature,
        humidity=humidity,
        precipitation=precipitation,
        condition=condition,
        season=season,
        hour=hour,
        weather_code=weather_code,
    )


def compute_weather_label(
    temperature: NumericInput = None,
    humidity: NumericInput = None,
    precipitation: NumericInput = None,
    condition: OptionalTextInput = None,
    season: OptionalTextInput = None,
    hour: NumericInput = None,
    weather_code: NumericInput = None,
) -> int:
    """Tính ngầm vector điểm thời tiết và quy về mã nhãn số nguyên (0..14) cho `weather.label`.

    Thứ tự ưu tiên:
    1. Mưa to / dông (0: heavy_rain_storm)
    2. Mưa vừa/nhỏ (1: cold_rainy / 2: warm_rainy)
    3. Mưa phùn (3: cold_drizzle / 4: humid_drizzle)
    4. Phân dải nhiệt độ × độ ẩm & điểm trạng thái (5..14).
    """
    feat = encode_weather_features(
        temperature=temperature,
        humidity=humidity,
        precipitation=precipitation,
        condition=condition,
        season=season,
        hour=hour,
        weather_code=weather_code,
    )
    temp = feat.temperature
    hum = feat.humidity
    precip = feat.precipitation
    cond_score = feat.condition_score

    # 1. Mưa to / dông (precipitation >= 5.0 hoặc điểm condition >= 9.5)
    if precip >= 5.0 or cond_score >= 9.5:
        return 0  # heavy_rain_storm

    # 2. Mưa vừa / mưa rào (precipitation >= 1.0 hoặc điểm condition thuộc nhóm RAIN >= 7.5)
    if precip >= 1.0 or cond_score >= 7.5:
        return 1 if temp < 18.0 else 2  # cold_rainy / warm_rainy

    # 3. Mưa phùn (0 < precipitation < 1.0 hoặc điểm condition thuộc nhóm DRIZZLE >= 5.5)
    if precip > 0.0 or cond_score >= 5.5:
        return 3 if temp < 18.0 else 4  # cold_drizzle / humid_drizzle

    # 4. Không mưa: phân dải nhiệt độ × độ ẩm
    if temp < 12.0:
        return 5  # freezing_cold
    if temp < 18.0:
        return 6 if hum < 75.0 else 7  # cold_dry / cold_humid
    if temp < 23.0:
        return 8 if hum < 85.0 else 9  # cool_pleasant / cool_humid
    if temp < 28.0:
        return 10 if hum < 80.0 else 11  # warm_pleasant / warm_humid
    if temp < 33.0:
        # Trời nắng/ít mây (cond_score <= 2.0) hoặc độ ẩm < 75% -> hot_sunny; ngược lại -> hot_humid
        if hum < 75.0 or cond_score <= 2.0:
            return 12  # hot_sunny
        return 13  # hot_humid
    return 14  # extreme_heat
