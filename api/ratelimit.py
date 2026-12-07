"""In-memory sliding-window limits that protect the Groq quota behind a public URL.

One process, one counter in memory: enough for a single free-tier container. With more than
one instance the limits would need a shared store such as Redis (docs/SCALE.md).
"""

import threading
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    """At most `limit` hits per key in any `window_s` seconds."""

    def __init__(
        self, limit: int, window_s: float, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        if limit < 1:
            raise ValueError("limit must be at least 1")
        self._limit = limit
        self._window_s = window_s
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _live_hits(self, key: str, now: float) -> deque[float]:
        """The key's hits still inside the window; keys with none are forgotten."""
        hits = self._hits.get(key, deque())
        while hits and hits[0] <= now - self._window_s:
            hits.popleft()
        if not hits:
            self._hits.pop(key, None)
        return hits

    def retry_after(self, key: str) -> float:
        """0.0 if `key` may make another hit now, else the seconds until it may."""
        with self._lock:
            now = self._clock()
            hits = self._live_hits(key, now)
            if len(hits) < self._limit:
                return 0.0
            return hits[0] + self._window_s - now

    def record(self, key: str) -> None:
        """Count one hit for `key` now."""
        with self._lock:
            self._hits.setdefault(key, deque()).append(self._clock())
