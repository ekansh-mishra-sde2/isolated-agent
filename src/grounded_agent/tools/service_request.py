"""raise_service_request tool — interface stub (TDD red phase)."""

from collections.abc import Callable, Mapping

from grounded_agent.tools.queues import Queue


class ServiceRequestDesk:
    def __init__(
        self,
        queues: Mapping[str, Queue],
        *,
        id_factory: Callable[[], str] | None = None,
    ) -> None:
        raise NotImplementedError

    def raise_service_request(self, customer_id: str, category: str, summary: str) -> dict:
        raise NotImplementedError


def default_desk() -> ServiceRequestDesk:
    raise NotImplementedError


def raise_service_request(customer_id: str, category: str, summary: str) -> dict:
    return default_desk().raise_service_request(customer_id, category, summary)
