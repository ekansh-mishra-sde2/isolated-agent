"""Keep an eval run under a tokens-per-minute limit (D6: 8,000 per model on this key)."""

import time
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
        raise NotImplementedError

    def wait_for(self, tokens: int) -> float:
        """Sleep until `tokens` more fit in the window. Returns the seconds slept."""
        raise NotImplementedError

    def record(self, tokens: int) -> None:
        raise NotImplementedError
