"""raise_service_request — the ticketing tool (contract fixed by data/tools.md).

Accepts only queue names defined in POL-SVC-006, matched exactly: no trimming, no case
folding, no mapping from intent text. Anything else raises InvalidCategory, because the
policy says guessing a category is a defect. Choosing GENERAL is the caller's job.
"""

import functools
import uuid
from collections.abc import Callable, Mapping

from grounded_agent.tools.errors import InvalidCategory
from grounded_agent.tools.queues import Queue, load_queues


def _new_request_id() -> str:
    return f"SR-{uuid.uuid4().hex[:10].upper()}"


class ServiceRequestDesk:
    def __init__(
        self,
        queues: Mapping[str, Queue],
        *,
        id_factory: Callable[[], str] | None = None,
    ) -> None:
        self._queues = dict(queues)
        self._new_id = id_factory or _new_request_id
        # In-memory audit log of created requests (a real desk would persist these).
        self.created: list[dict] = []

    def raise_service_request(self, customer_id: str, category: str, summary: str) -> dict:
        queue = self._queues.get(category)
        if queue is None:
            valid = ", ".join(sorted(self._queues))
            raise InvalidCategory(f"{category!r} is not a recognised queue (valid: {valid})")
        result = {"request_id": self._new_id(), "queue": queue.name, "sla_hours": queue.sla_hours}
        self.created.append({**result, "customer_id": customer_id, "summary": summary})
        return result


@functools.cache
def default_desk() -> ServiceRequestDesk:
    return ServiceRequestDesk(load_queues())


def raise_service_request(customer_id: str, category: str, summary: str) -> dict:
    """Contract entry point: creates a service request in a POL-SVC-006 queue."""
    return default_desk().raise_service_request(customer_id, category, summary)
