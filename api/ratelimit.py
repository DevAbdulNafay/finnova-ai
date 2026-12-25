"""In-process rate limiting (docs/SPEC.md section 5A, docs/DECISIONS.md D19).

A per-key sliding window. Limits reset on restart and are not shared across
instances; that is acceptable for a demo and is a stated limitation. The
per-workspace 20-question chat cap is counted from the database in Milestone 7.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, limit: int, window_s: float) -> None:
        self.limit = limit
        self.window_s = window_s
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, *, now: float | None = None) -> bool:
        moment = time.monotonic() if now is None else now
        events = self._events[key]
        while events and events[0] <= moment - self.window_s:
            events.popleft()
        if len(events) >= self.limit:
            return False
        events.append(moment)
        return True

    def reset(self) -> None:
        self._events.clear()


__all__ = ["RateLimiter"]
