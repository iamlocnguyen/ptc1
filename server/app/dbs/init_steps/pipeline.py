"""OCP/DIP database initialization pipeline contracts and runner."""
from dataclasses import dataclass
import logging
from typing import Callable, List, Optional, Protocol, Sequence, runtime_checkable

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class InitContext:
    """Dependencies injected into every DbInitStep."""

    engine: Optional[Engine]
    session_factory: Callable[[], Optional[Session]]


@runtime_checkable
class DbInitStep(Protocol):
    """Single idempotent database initialization step (SRP/OCP)."""

    name: str

    def run(self, ctx: InitContext) -> None:
        ...


class CallableInitStep:
    """Adapter turning any callable into a named DbInitStep (LSP)."""

    def __init__(self, name: str, fn: Callable[[InitContext], None]) -> None:
        if not name or not name.strip():
            raise ValueError("DbInitStep name must be non-empty")
        self.name = name.strip()
        self._fn = fn

    def run(self, ctx: InitContext) -> None:
        self._fn(ctx)


class DbInitPipeline:
    """Executes an ordered sequence of DbInitSteps (OCP)."""

    def __init__(self, steps: Sequence[DbInitStep]) -> None:
        self._steps: List[DbInitStep] = list(steps)

    @property
    def step_names(self) -> List[str]:
        return [s.name for s in self._steps]

    def run(self, ctx: InitContext) -> List[str]:
        executed: List[str] = []
        for step in self._steps:
            logger.debug("[DbInitPipeline] Running step: %s", step.name)
            step.run(ctx)
            executed.append(step.name)
        return executed
