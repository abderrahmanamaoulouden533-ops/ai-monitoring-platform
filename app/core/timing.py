"""Middleware that adds response timing and logs slow requests."""
from __future__ import annotations

import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.config import settings

logger = logging.getLogger(__name__)


class TimingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000.0
        response.headers["X-Process-Time-Ms"] = f"{duration_ms:.2f}"

        if duration_ms > settings.slow_request_threshold_ms:
            logger.warning(
                "Slow request: %s %s took %.2f ms",
                request.method,
                request.url.path,
                duration_ms,
            )
        return response
