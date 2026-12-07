"""SOLID contracts (ISP/OCP/DIP) for the recommendation domain."""
from dataclasses import dataclass
import random
from typing import Any, Dict, List, Optional, Protocol, Sequence, Set, Tuple, runtime_checkable


@dataclass(frozen=True)
class ScoreContribution:
    """Explainable output of a single RecommendationScorer strategy."""

    name: str
    raw_score: float
    weight: float

    @property
    def weighted_score(self) -> float:
        return self.raw_score * self.weight


@runtime_checkable
class RecommendationScorer(Protocol):
    """OCP/DIP contract for pluggable dish/restaurant scoring strategies."""

    name: str
    weight: float

    def score(self, candidate: Dict[str, Any], context: Dict[str, Any]) -> float:
        """Compute a normalized score in [0, 100] for a candidate."""
        ...


@runtime_checkable
class CandidateSelector(Protocol):
    """OCP/DIP contract for selecting Hero + ordered feed from scored restaurants."""

    def select(
        self,
        scored_restaurants: List[Dict[str, Any]],
        *,
        explicit_category_ids: Set[int],
        implicit_category_ids: Set[int],
        rng: Optional[random.Random] = None,
    ) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
        ...


@runtime_checkable
class RecommendationQueryPort(Protocol):
    """Narrow ISP port exposed to controllers for recommendation queries."""

    def get_contextual_recommendations(self, *args: Any, **kwargs: Any) -> Any:
        ...

    def get_curated_hub(self, *args: Any, **kwargs: Any) -> Any:
        ...

    def get_lucky_pick(self, *args: Any, **kwargs: Any) -> Any:
        ...
