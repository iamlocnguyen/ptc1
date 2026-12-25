"""SOLID contracts (ISP/OCP/DIP) for the recommendation domain."""
from dataclasses import dataclass
import random
from typing import Generic, List, Mapping, Optional, Protocol, Set, Tuple, TypeVar, runtime_checkable

from sqlalchemy.orm import Session

from server.app.schemas.recommendation import (
    ContextualRecommendationResponse,
    CuratedHubResponse,
    LuckyPickResponse,
)
from server.app.typedefs.recommendation import SelectorRestaurantItemDict

_TItem = TypeVar("_TItem", bound=SelectorRestaurantItemDict)


@dataclass(frozen=True)
class ScoreContribution:
    """Explainable output of a single RecommendationScorer strategy."""

    name: str
    raw_score: float
    weight: float

    @property
    def weighted_score(self) -> float:
        """Trả về điểm thành phần đã nhân trọng số."""
        return self.raw_score * self.weight


@runtime_checkable
class RecommendationScorer(Protocol):
    """OCP/DIP contract for pluggable dish/restaurant scoring strategies."""

    name: str
    weight: float

    def score(self, candidate: Mapping[str, object], context: Mapping[str, object]) -> float:
        """Compute a normalized score in [0, 100] for a candidate."""
        ...


@runtime_checkable
class CandidateSelector(Protocol, Generic[_TItem]):
    """OCP/DIP contract for selecting Hero + ordered feed from scored restaurants."""

    def select(
        self,
        scored_restaurants: List[_TItem],
        *,
        explicit_category_ids: Set[int],
        implicit_category_ids: Set[int],
        rng: Optional[random.Random] = None,
    ) -> Tuple[Optional[_TItem], List[_TItem]]:
        """Chọn quán nổi bật (Hero) và thứ tự feed đã đa dạng hóa."""
        ...


@runtime_checkable
class RecommendationQueryPort(Protocol):
    """Narrow ISP port exposed to controllers for recommendation queries."""

    def get_contextual_recommendations(
        self,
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
        """Trả về quán nổi bật và danh sách gợi ý theo ngữ cảnh đa chiều."""
        ...

    def get_curated_hub(
        self,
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
        budget_meal_max: Optional[float] = None,
    ) -> CuratedHubResponse:
        """Trả về 4 cụm gợi ý cho tab Khám phá."""
        ...

    def get_lucky_pick(
        self,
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
        exclude_restaurant_id: Optional[int] = None,
    ) -> LuckyPickResponse:
        """Bốc thăm ngẫu nhiên một quán từ nhóm đầu an toàn."""
        ...
