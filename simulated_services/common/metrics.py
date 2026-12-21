"""Thread-safe in-memory metrics shared by simulated AI services."""
from __future__ import annotations

import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any

import numpy as np


class MetricsStore:
    def __init__(self, max_latency_samples: int = 2000) -> None:
        self._lock = threading.Lock()
        self._start_time = time.monotonic()
        self._requests_total = 0
        self._errors_total = 0
        self._predict_requests_total = 0
        self._predict_errors_total = 0
        self._predictions_total = 0
        self._latencies_ms: deque[float] = deque(maxlen=max_latency_samples)

    def uptime_seconds(self) -> float:
        return time.monotonic() - self._start_time

    def record_request(self, *, duration_ms: float, is_error: bool) -> None:
        with self._lock:
            self._requests_total += 1
            if is_error:
                self._errors_total += 1
            self._latencies_ms.append(duration_ms)

    def record_predict_request(self, *, is_error: bool) -> None:
        with self._lock:
            self._predict_requests_total += 1
            if is_error:
                self._predict_errors_total += 1

    def record_prediction(self) -> None:
        with self._lock:
            self._predictions_total += 1

    def reset(self) -> None:
        with self._lock:
            self._requests_total = 0
            self._errors_total = 0
            self._predict_requests_total = 0
            self._predict_errors_total = 0
            self._predictions_total = 0
            self._latencies_ms.clear()

    def snapshot(
        self,
        *,
        service: str,
        version: str,
        down: bool,
        fault_latency_ms: float,
        fault_error_rate: float,
    ) -> dict[str, Any]:
        with self._lock:
            requests_total = self._requests_total
            errors_total = self._errors_total
            predict_requests_total = self._predict_requests_total
            predict_errors_total = self._predict_errors_total
            predictions_total = self._predictions_total
            latencies = list(self._latencies_ms)

        error_rate = (errors_total / requests_total) if requests_total else 0.0
        latency_avg_ms = (sum(latencies) / len(latencies)) if latencies else 0.0
        latency_p95_ms = float(np.percentile(latencies, 95)) if latencies else 0.0

        return {
            "service": service,
            "version": version,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "uptime_seconds": round(self.uptime_seconds(), 2),
            "status": "down" if down else "healthy",
            "availability": 0.0 if down else 1.0,
            "requests_total": requests_total,
            "errors_total": errors_total,
            "error_rate": round(error_rate, 4),
            "predict_requests_total": predict_requests_total,
            "predict_errors_total": predict_errors_total,
            "predictions_total": predictions_total,
            "latency_avg_ms": round(latency_avg_ms, 2),
            "latency_p95_ms": round(latency_p95_ms, 2),
            "fault_mode": {
                "latency_ms": fault_latency_ms,
                "error_rate": fault_error_rate,
                "down": down,
            },
        }