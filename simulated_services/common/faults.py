"""Thread-safe fault injection state shared by simulated AI services."""
from __future__ import annotations

import threading
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class FaultState:
    latency_ms: float = 0.0
    error_rate: float = 0.0
    down: bool = False


class FaultStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state = FaultState()

    def snapshot(self) -> FaultState:
        with self._lock:
            return self._state

    def update(
        self,
        *,
        latency_ms: float | None = None,
        error_rate: float | None = None,
        down: bool | None = None,
    ) -> FaultState:
        with self._lock:
            updates: dict[str, object] = {}
            if latency_ms is not None:
                updates["latency_ms"] = latency_ms
            if error_rate is not None:
                updates["error_rate"] = error_rate
            if down is not None:
                updates["down"] = down
            if updates:
                self._state = replace(self._state, **updates)
            return self._state

    def reset(self) -> FaultState:
        with self._lock:
            self._state = FaultState()
            return self._state