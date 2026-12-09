"""Sliding-window rate limit, kept in memory.

shortcut: per process only. With several workers or instances each has its own
counters, and a restart resets them. Move to a shared store (or a proxy) when the
service runs more than one process.
"""
import threading
import time
from collections import deque

from ..errors import ApiError


class RateLimiter:
    def __init__(self, limit: int, window: float = 60.0, clock=time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = self.clock()
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] >= self.window:
                q.popleft()
            if len(q) >= self.limit:
                retry = max(1, int(self.window - (now - q[0])) + 1)
                raise ApiError(429, "rate_limited", "Too many requests. Try again later.",
                               headers={"Retry-After": str(retry)})
            q.append(now)
            if len(self._hits) > 10_000:  # drop idle keys
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] >= self.window]:
                    del self._hits[k]
