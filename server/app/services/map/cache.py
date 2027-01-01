import collections
import time
from typing import Callable, Dict, Generic, Optional, Tuple, TypeVar

_K = TypeVar("_K")
_V = TypeVar("_V")


class FIFOTtlCache(Generic[_K, _V]):
    """Bộ nhớ đệm FIFO generic có giới hạn kích thước và thời gian sống TTL, đo bằng monotonic clock."""

    def __init__(
        self,
        maxsize: int = 1000,
        ttl_seconds: float = 300.0,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        """Khởi tạo bộ nhớ đệm với số mục tối đa, TTL (giây) và hàm đọc thời gian tùy chọn."""
        self.maxsize: int = maxsize
        self.ttl: float = ttl_seconds
        self.clock: Callable[[], float] = clock or time.monotonic
        self._cache: "collections.OrderedDict[_K, Tuple[float, _V]]" = collections.OrderedDict()

    def get(self, key: _K) -> Optional[_V]:
        """Lấy giá trị theo khóa nếu chưa hết hạn TTL; trả `None` nếu không có hoặc đã hết hạn."""
        if key not in self._cache:
            return None
        ts, val = self._cache[key]
        if self.clock() - ts >= self.ttl:
            del self._cache[key]
            return None
        return val

    def set(self, key: _K, val: _V) -> None:
        """Ghi đè hoặc thêm mới giá trị vào đầu hàng đợi FIFO, tự đẩy mục cũ nhất khi đầy."""
        if key in self._cache:
            del self._cache[key]
        elif len(self._cache) >= self.maxsize:
            self._cache.popitem(last=False)
        self._cache[key] = (self.clock(), val)

    def clear(self) -> None:
        """Xóa toàn bộ phần tử đang lưu trong bộ nhớ đệm."""
        self._cache.clear()

