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
        raise NotImplementedError


class ActionAgent:
    def __init__(
        self,
        queues: Mapping[str, Queue],
        *,
        raise_tool: Callable[[str, str, str], dict] = raise_service_request,
    ) -> None:
        raise NotImplementedError

    @property
    def outcome(self) -> ServiceRequestOutcome | None:
        raise NotImplementedError

    def raise_request(
        self, customer_id: str, category: str | None, summary: str
    ) -> ServiceRequestOutcome:
        raise NotImplementedError
