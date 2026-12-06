"""Action agent: raise at most one service request per turn, in a POL-SVC-006 queue (D23).

The category must name a queue exactly. A missing or unrecognised category goes to the
policy's fallback queue (GENERAL), never to a guessed one. The tool has no idempotency key,
so a failed call is never retried: a retry could create a duplicate request.

Create one ActionAgent per turn. A second raise_request in the same turn returns the first
outcome without calling the tool again.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from grounded_agent.tools.errors import ToolError
from grounded_agent.tools.queues import Queue
from grounded_agent.tools.service_request import raise_service_request

ROUTING_POLICY_SOURCE = "POL-SVC-006#1"  # cited for the queue and SLA in customer messages
MAX_SUMMARY_CHARS = 500

REQUEST_FAILED_MESSAGE = (
    "I wasn't able to raise a service request just now, so nothing has been logged yet. "
    "Please contact us again so a colleague can help."
)


@dataclass(frozen=True)
class ServiceRequestOutcome:
    status: Literal["raised", "failed"]
    queue: str  # the queue the request was (or would have been) raised in
    requested_category: str | None  # what the caller asked for, as given
    fell_back: bool  # True when the category was missing or unrecognised
    request_id: str | None
    sla_hours: int | None
    sla_text: str  # the policy's own wording, e.g. "2 working days"
    error: str | None
    citations: tuple[str, ...] = (ROUTING_POLICY_SOURCE,)

    @property
    def customer_message(self) -> str:
        if self.status != "raised":
            return REQUEST_FAILED_MESSAGE
        return (
            f"I've raised service request {self.request_id}, routed to our {self.queue} "
            f"queue. Our routing policy says it will be picked up within {self.sla_text}."
        )


class _ToolResult(BaseModel):
    """The contract's return shape: {"request_id": "SR-…", "queue": "…", "sla_hours": int}."""

    request_id: str = Field(pattern=r"^SR-[A-Z0-9-]+$")
    queue: str
    sla_hours: int


def _normalise_summary(summary: str) -> str:
    text = " ".join(summary.split())
    if len(text) > MAX_SUMMARY_CHARS:
        text = text[: MAX_SUMMARY_CHARS - 1].rstrip() + "…"
    return text


class ActionAgent:
    def __init__(
        self,
        queues: Mapping[str, Queue],
        *,
        raise_tool: Callable[[str, str, str], dict] = raise_service_request,
    ) -> None:
        self._queues = dict(queues)
        fallbacks = [queue for queue in self._queues.values() if queue.is_fallback]
        if len(fallbacks) != 1:
            raise ValueError("the routing policy must define exactly one fallback queue")
        self._fallback = fallbacks[0]
        self._raise_tool = raise_tool
        self._outcome: ServiceRequestOutcome | None = None

    @property
    def outcome(self) -> ServiceRequestOutcome | None:
        return self._outcome

    def raise_request(
        self, customer_id: str, category: str | None, summary: str
    ) -> ServiceRequestOutcome:
        if self._outcome is not None:
            return self._outcome  # at most one request per turn, whatever happened first

        named = self._queues.get(category) if category else None
        queue = named or self._fallback

        def finish(**fields) -> ServiceRequestOutcome:
            base = {
                "queue": queue.name,
                "requested_category": category,
                "fell_back": named is None,
                "sla_text": queue.sla_text,
            }
            self._outcome = ServiceRequestOutcome(**base, **fields)
            return self._outcome

        def failed(error: str) -> ServiceRequestOutcome:
            return finish(status="failed", request_id=None, sla_hours=None, error=error)

        try:
            raw = self._raise_tool(customer_id, queue.name, _normalise_summary(summary))
        except ToolError as exc:  # never retried: there is no idempotency key
            return failed(f"{type(exc).__name__}: {exc}")
        try:
            result = _ToolResult.model_validate(raw)
        except ValidationError as exc:
            return failed(f"malformed tool result: {exc.error_count()} validation errors")
        if result.queue != queue.name:
            return failed(f"tool returned queue {result.queue!r} for {queue.name!r}")
        return finish(
            status="raised",
            request_id=result.request_id,
            sla_hours=result.sla_hours,
            error=None,
        )
