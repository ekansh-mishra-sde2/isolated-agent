"""Keep an eval run under a tokens-per-minute limit (D6: 8,000 per model on this key)."""

import time
from collections import deque
from collections.abc import Callable


class TokenPacer:
    def __init__(
        self,
        tokens_per_minute: int,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        window_s: float = 60.0,
    ) -> None:
        if tokens_per_minute <= 0:
            raise ValueError("tokens_per_minute must be positive")
        self._limit = tokens_per_minute
        self._clock = clock
        self._sleep = sleep
        self._window = window_s
        self._entries: deque[tuple[float, int]] = deque()

    def _expire(self, now: float) -> None:
        while self._entries and self._entries[0][0] + self._window <= now:
            self._entries.popleft()

    def wait_for(self, tokens: int) -> float:
        """Sleep until `tokens` more fit in the window. Returns the seconds slept. A request
        bigger than the limit goes once the window is empty, so it never waits forever."""
        slept = 0.0
        while True:
            now = self._clock()
            self._expire(now)
            used = sum(count for _, count in self._entries)
            if not self._entries or used + tokens <= self._limit:
                return slept
            delay = self._entries[0][0] + self._window - now
            self._sleep(delay)
            slept += delay

    def record(self, tokens: int) -> None:
        self._entries.append((self._clock(), tokens))
