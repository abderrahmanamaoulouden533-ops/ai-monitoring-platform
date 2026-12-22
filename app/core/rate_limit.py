"""In-memory rate limiting middleware for API paths."""
from __future__ import annotations

import threading
import time
from collections import deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.config import settings

_buckets: dict[str, deque[float]] = {}
_lock = threading.Lock()


def reset_rate_limits() -> None:
    """Clear all rate-limit buckets (useful in tests)."""
    with _lock:
        _buckets.clear()


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not settings.rate_limit_enabled:
            return await call_next(request)

        path = request.url.path
        if not path.startswith("/api/"):
            return await call_next(request)

        client_host = request.client.host if request.client else "unknown"
        key = f"{client_host}:{request.method}:{path}"
        now = time.time()
        window = settings.rate_limit_window_seconds
        limit = settings.rate_limit_requests_per_minute

        with _lock:
            bucket = _buckets.setdefault(key, deque())
            while bucket and now - bucket[0] > window:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = int(window - (now - bucket[0])) + 1
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Rate limit exceeded",
                        "code": "RATE_LIMITED",
                    },
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

        return await call_next(request)
