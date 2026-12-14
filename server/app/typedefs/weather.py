"""Định nghĩa kiểu tĩnh cho miền Thời tiết (Weather encoder, Open-Meteo, OpenWeatherMap)."""

from typing import Dict, List, Literal, Mapping, Optional, Protocol, Sequence, Tuple, runtime_checkable
from typing_extensions import NotRequired, TypedDict

WeatherConditionCode = Literal[
    "SUNNY",
    "CLEAR",
    "MAINLY_CLEAR",
    "PARTLY_CLOUDY",
    "CLOUDY",
    "OVERCAST",
    "MIST",
    "FOG",
    "HAZE",
    "LIGHT_DRIZZLE",
    "DRIZZLE",
    "MODERATE_DRIZZLE",
    "DENSE_DRIZZLE",
    "SLIGHT_RAIN",
    "LIGHT_RAIN",
    "MODERATE_RAIN",
    "RAIN",
    "HEAVY_RAIN",
    "THUNDERSTORM",
]

SeasonCode = Literal["spring", "summer", "autumn", "winter", "all_year"]
WeatherLabelId = Literal[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]
WeatherCategoryScoreMap = Dict[int, float]


@runtime_checkable
class WeatherPredictorProtocol(Protocol):
    """Hợp đồng cho mô hình ML dự đoán nhãn thời tiết từ vector đặc trưng 7 chiều."""

    def predict(self, X: Sequence[Sequence[float]]) -> Sequence[int]:
        """Trả về danh sách mã nhãn thời tiết nguyên (0..14) ứng với từng mẫu đầu vào."""
        ...


class WeatherArtifactBundle(TypedDict):
    """Cấu trúc bundle model RandomForest nạp từ file `.joblib`."""

    model: WeatherPredictorProtocol
    feature_names: NotRequired[Sequence[str]]
    version: NotRequired[str]


class OpenWeatherMainDict(TypedDict, total=False):
    """Khối `main` trong payload JSON của OpenWeatherMap."""

    temp: float
    feels_like: float
    humidity: int


class OpenWeatherItemDict(TypedDict, total=False):
    """Phần tử trong mảng `weather` của OpenWeatherMap."""

    id: int
    main: str
    description: str
    icon: str


class OpenWeatherRainDict(TypedDict, total=False):
    """Khối `rain` trong payload OpenWeatherMap (dùng key chuỗi `'1h'` / `'3h'` khi đọc qua `.get`)."""

    pass


class OpenWeatherPayloadDict(TypedDict, total=False):
    """Cấu trúc payload JSON trả về từ OpenWeatherMap `/weather`."""

    main: OpenWeatherMainDict
    rain: Mapping[str, object]
    weather: List[OpenWeatherItemDict]
    name: str


class OpenMeteoCurrentDict(TypedDict, total=False):
    """Khối `current` trong payload JSON của Open-Meteo `/v1/forecast`."""

    temperature_2m: float
    apparent_temperature: float
    relative_humidity_2m: float
    precipitation: float
    rain: float
    weather_code: int
    cloud_cover: int
    wind_speed_10m: float
    uv_index: float
    is_day: int


class OpenMeteoHourlyDict(TypedDict, total=False):
    """Khối `hourly` (mảng song song theo giờ) từ Open-Meteo `/v1/forecast`."""

    time: List[str]
    temperature_2m: List[Optional[float]]
    precipitation_probability: List[Optional[int]]
    precipitation: List[Optional[float]]
    weather_code: List[Optional[int]]
    uv_index: List[Optional[float]]


class OpenMeteoPayloadDict(TypedDict, total=False):
    """Cấu trúc payload JSON trả về từ Open-Meteo `/v1/forecast`."""

    latitude: float
    longitude: float
    current: OpenMeteoCurrentDict
    hourly: OpenMeteoHourlyDict


# Payload thời tiết thô tại biên provider/cache (chấp nhận mọi Mapping từ HTTP JSON hoặc test fixture).
WeatherRawPayload = Mapping[str, object]
WeatherConditionTuple = Tuple[int, str, str, str]
