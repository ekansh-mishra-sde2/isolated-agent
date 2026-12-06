"""Per-turn trace: one span per orchestrator node, plus every LLM call's model and tokens.

Spans carry only ids, counts, statuses and violation codes, never account values or the
customer's raw record. `to_dict()` is what gets logged and saved with eval results.
"""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from grounded_agent.llm.client import LLMReply


@dataclass
class Span:
    name: str
    latency_s: float
    status: str  # "ok" | "error"
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LLMUsage:
    task: str
    model: str
    prompt_version: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float


class Trace:
    def __init__(
        self, trace_id: str | None = None, *, clock: Callable[[], float] = time.perf_counter
    ) -> None:
        raise NotImplementedError

    @contextmanager
    def span(self, name: str) -> Iterator[dict[str, Any]]:
        """Times the block; yields a dict the block fills with attributes."""
        raise NotImplementedError
        yield {}

    def record_llm(self, task: str, prompt_version: str, reply: LLMReply) -> None:
        raise NotImplementedError

    @property
    def prompt_tokens(self) -> int:
        raise NotImplementedError

    @property
    def completion_tokens(self) -> int:
        raise NotImplementedError

    @property
    def latency_s(self) -> float:
        raise NotImplementedError

    def to_dict(self) -> dict[str, Any]:
        raise NotImplementedError
