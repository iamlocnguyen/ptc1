from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional, Protocol, Sequence

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


@dataclass
class InitContext:
    """Ngữ cảnh dùng chung cho các bước khởi tạo cơ sở dữ liệu."""

    engine: Optional[Engine] = None
    session_factory: Optional[Callable[[], Optional[Session]]] = None


class DbInitStep(Protocol):
    """Giao diện chuẩn cho một bước khởi tạo CSDL."""

    name: str

    def run(self, ctx: InitContext) -> None: ...


class CallableInitStep:
    """Bước khởi tạo bọc từ một hàm nhận InitContext."""

    def __init__(self, name: str, fn: Callable[[InitContext], None]) -> None:
        self.name = name
        self._fn = fn

    def run(self, ctx: InitContext) -> None:
        self._fn(ctx)


class DbInitPipeline:
    """Chạy tuần tự các bước khởi tạo CSDL theo thứ tự đã đăng ký."""

    def __init__(self, steps: Sequence[DbInitStep]) -> None:
        self._steps = list(steps)

    def run(self, ctx: InitContext) -> None:
        for step in self._steps:
            step.run(ctx)
