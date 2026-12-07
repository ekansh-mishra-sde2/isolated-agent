"""In-memory sliding-window limits that protect the Groq quota behind a public URL.

One process, one counter in memory: enough for a single free-tier container. With more than
one instance the limits would need a shared store such as Redis (docs/SCALE.md).
"""

import time
from collections.abc import Callable


class SlidingWindowLimiter:
    """At most `limit` hits per key in any `window_s` seconds."""

    def __init__(
        self, limit: int, window_s: float, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        raise NotImplementedError

    def retry_after(self, key: str) -> float:
        """0.0 if `key` may make another hit now, else the seconds until it may."""
        raise NotImplementedError

    def record(self, key: str) -> None:
        """Count one hit for `key` now."""
        raise NotImplementedError
