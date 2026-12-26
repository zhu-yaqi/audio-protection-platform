"""In-process rate limiting helpers for the single-worker local gateway."""
from __future__ import annotations

import asyncio
import math
import time
from collections import deque


class SlidingWindowLimiter:
    """Bounded in-memory sliding-window limiter keyed by client IP or username.

    The local deployment runs a single Uvicorn process; Nginx provides an
    additional distributed edge limit in the cloud template.
    """

    def __init__(self, limit: int, window_seconds: float):
        self.limit = max(1, int(limit))
        self.window_seconds = max(1.0, float(window_seconds))
        self._events: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()

    async def check(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        async with self._lock:
            if key not in self._events and len(self._events) >= 4096:
                expired = [k for k, v in self._events.items() if not v or v[-1] <= cutoff]
                for old_key in expired:
                    self._events.pop(old_key, None)
                if len(self._events) >= 4096:
                    return False, max(1, int(math.ceil(self.window_seconds)))
            q = self._events.get(key)
            if q is None:
                q = deque()
                self._events[key] = q
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= self.limit:
                retry = max(1, int(math.ceil(self.window_seconds - (now - q[0]))))
                return False, retry
            q.append(now)
            if len(self._events) > 4096:
                empty = [k for k, v in self._events.items() if not v]
                for k in empty:
                    self._events.pop(k, None)
            return True, 0

    def reset(self) -> None:
        self._events.clear()
