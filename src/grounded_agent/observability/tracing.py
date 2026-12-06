"""Per-turn trace: one span per orchestrator node, plus every LLM call's model and tokens.

Spans carry only ids, counts, statuses and violation codes, never account values or the
customer's raw record. `to_dict()` is what gets logged and saved with eval results.
"""

import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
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
        self.trace_id = trace_id or uuid.uuid4().hex
        self._clock = clock
        self.spans: list[Span] = []
        self.llm_calls: list[LLMUsage] = []

    @contextmanager
    def span(self, name: str) -> Iterator[dict[str, Any]]:
        """Times the block; yields a dict the block fills with attributes."""
        attributes: dict[str, Any] = {}
        start = self._clock()
        status = "ok"
        try:
            yield attributes
        except BaseException as exc:
            status = "error"
            attributes["error"] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            self.spans.append(Span(name, self._clock() - start, status, attributes))

    def record_llm(self, task: str, prompt_version: str, reply: LLMReply) -> None:
        self.llm_calls.append(
            LLMUsage(
                task=task,
                model=reply.model,
                prompt_version=prompt_version,
                prompt_tokens=reply.prompt_tokens,
                completion_tokens=reply.completion_tokens,
                latency_s=reply.latency_s,
            )
        )

    @property
    def prompt_tokens(self) -> int:
        return sum(call.prompt_tokens for call in self.llm_calls)

    @property
    def completion_tokens(self) -> int:
        return sum(call.completion_tokens for call in self.llm_calls)

    @property
    def latency_s(self) -> float:
        return sum(span.latency_s for span in self.spans)

    def to_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "spans": [
                {
                    "name": span.name,
                    "latency_s": round(span.latency_s, 6),
                    "status": span.status,
                    "attributes": span.attributes,
                }
                for span in self.spans
            ],
            "llm_calls": [asdict(call) for call in self.llm_calls],
            "totals": {
                "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens,
                "llm_calls": len(self.llm_calls),
                "latency_s": round(self.latency_s, 6),
            },
        }
