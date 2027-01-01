import time
from collections import defaultdict
from fastapi import Request, HTTPException, status


class SimpleRateLimiter:
    """Bộ giới hạn tần suất gọi API (Rate Limiter) theo cửa sổ trượt (Sliding Window) chống Brute-Force."""

    def __init__(self, max_requests: int = 20, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.hits: dict[str, list[float]] = defaultdict(list)

    def check(self, request: Request, key_prefix: str = "auth") -> None:
        client_ip = request.client.host if request.client else "127.0.0.1"
        lookup_key = f"{key_prefix}:{client_ip}"
        now = time.time()
        cutoff = now - self.window_seconds

        # Xoá các mốc thời gian quá hạn cửa sổ
        valid_hits = [t for t in self.hits[lookup_key] if t > cutoff]
        if len(valid_hits) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Bạn đã thao tác quá nhiều lần liên tiếp. Vui lòng thử lại sau 1 phút.",
            )

        valid_hits.append(now)
        self.hits[lookup_key] = valid_hits


# Cho phép tối đa 20 yêu cầu xác thực mỗi phút trên mỗi địa chỉ IP
auth_rate_limiter = SimpleRateLimiter(max_requests=20, window_seconds=60)
