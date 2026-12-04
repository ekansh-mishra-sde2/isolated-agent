"""Contract tests for raise_service_request (data/tools.md).

Contract: category must be one of the queues named in POL-SVC-006; returns
{"request_id": "SR-…", "queue": "…", "sla_hours": int}; an unrecognised category raises
InvalidCategory — the tool will not guess.
"""

import inspect

import pytest

from grounded_agent.tools import service_request
from grounded_agent.tools.errors import InvalidCategory, ToolError
from grounded_agent.tools.queues import load_queues
from grounded_agent.tools.service_request import ServiceRequestDesk


@pytest.fixture
def desk() -> ServiceRequestDesk:
    return ServiceRequestDesk(load_queues())


# --- happy path -------------------------------------------------------------------------


def test_returns_exactly_the_contract_fields(desk):
    result = desk.raise_service_request("CUST-2002", "DISPUTES", "Card used at an unknown shop")
    assert set(result) == {"request_id", "queue", "sla_hours"}
    assert result["queue"] == "DISPUTES"
    assert result["sla_hours"] == 48
    assert type(result["sla_hours"]) is int


def test_request_ids_are_prefixed_and_unique(desk):
    ids = {
        desk.raise_service_request("CUST-2000", "SELFSERVE", "statement copy")["request_id"]
        for _ in range(100)
    }
    assert len(ids) == 100
    assert all(request_id.startswith("SR-") for request_id in ids)


@pytest.mark.parametrize(
    "queue, hours",
    [
        ("CARDS_URGENT", 4),
        ("DISPUTES", 48),
        ("SELFSERVE", 24),
        ("CREDIT_OPS", 72),
        ("PAYMENTS", 48),
        ("COMPLAINTS", 120),
        ("GENERAL", 24),
    ],
)
def test_every_policy_queue_is_accepted_with_its_sla(desk, queue, hours):
    assert desk.raise_service_request("CUST-2000", queue, "x")["sla_hours"] == hours


# --- the tool will not guess ------------------------------------------------------------


@pytest.mark.parametrize(
    "category",
    ["TRAVEL_INSURANCE", "disputes", " DISPUTES", "DISPUTES ", "Transaction dispute", ""],
)
def test_unrecognised_category_is_rejected_not_guessed(desk, category):
    with pytest.raises(InvalidCategory):
        desk.raise_service_request("CUST-2000", category, "x")


def test_rejected_request_is_not_recorded(desk):
    with pytest.raises(InvalidCategory):
        desk.raise_service_request("CUST-2000", "NOT_A_QUEUE", "x")
    assert desk.created == []


# --- audit trail ------------------------------------------------------------------------


def test_created_requests_are_kept_for_audit(desk):
    result = desk.raise_service_request("CUST-2002", "DISPUTES", "Card used at an unknown shop")
    assert desk.created == [
        {**result, "customer_id": "CUST-2002", "summary": "Card used at an unknown shop"}
    ]


# --- error types and public contract ----------------------------------------------------


def test_invalid_category_is_a_tool_error():
    assert issubclass(InvalidCategory, ToolError)


def test_module_function_keeps_the_contract_signature():
    params = list(inspect.signature(service_request.raise_service_request).parameters)
    assert params == ["customer_id", "category", "summary"]


def test_module_function_delegates_to_the_default_desk(monkeypatch):
    desk = ServiceRequestDesk(load_queues())
    monkeypatch.setattr(service_request, "default_desk", lambda: desk)
    result = service_request.raise_service_request("CUST-2009", "GENERAL", "travel insurance")
    assert desk.created[0]["request_id"] == result["request_id"]
