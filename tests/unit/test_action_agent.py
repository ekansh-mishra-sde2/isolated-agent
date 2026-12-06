"""Action agent: at most one service request per turn, in a POL-SVC-006 queue (D23).

Agreed for this build:
- A category that names a queue exactly is used. A missing or unrecognised one goes to
  GENERAL, the policy's fallback queue, never to a guessed queue.
- raise_service_request is called at most once per turn and never retried (no idempotency
  key, so a retry could duplicate the request).
- The customer is told the request id and the policy's own SLA wording, cited to POL-SVC-006.
"""

import pytest

from grounded_agent.agents.action_agent import (
    MAX_SUMMARY_CHARS,
    REQUEST_FAILED_MESSAGE,
    ROUTING_POLICY_SOURCE,
    ActionAgent,
)
from grounded_agent.tools.errors import InvalidCategory, ToolError, UpstreamTimeout
from grounded_agent.tools.queues import load_queues
from grounded_agent.tools.service_request import ServiceRequestDesk

REQUEST_ID = "SR-TEST000001"


@pytest.fixture(scope="module")
def queues():
    return load_queues()


@pytest.fixture
def desk(queues) -> ServiceRequestDesk:
    return ServiceRequestDesk(queues, id_factory=lambda: REQUEST_ID)


@pytest.fixture
def agent(queues, desk) -> ActionAgent:
    return ActionAgent(queues, raise_tool=desk.raise_service_request)


class FailingTool:
    def __init__(self, error: BaseException) -> None:
        self.error = error
        self.calls = 0

    def __call__(self, customer_id: str, category: str, summary: str) -> dict:
        self.calls += 1
        raise self.error


class Bug(Exception):
    """A programming error, deliberately not a ToolError (nor a RuntimeError)."""


# --- choosing the queue -----------------------------------------------------------------


def test_a_named_queue_is_used(agent, desk):
    outcome = agent.raise_request("CUST-2002", "DISPUTES", "Card used at an unknown shop.")
    assert outcome.status == "raised"
    assert outcome.queue == "DISPUTES"
    assert outcome.request_id == REQUEST_ID
    assert outcome.sla_hours == 48
    assert outcome.sla_text == "2 working days"
    assert outcome.fell_back is False
    assert outcome.requested_category == "DISPUTES"
    assert outcome.error is None
    assert desk.created == [
        {
            "request_id": REQUEST_ID,
            "queue": "DISPUTES",
            "sla_hours": 48,
            "customer_id": "CUST-2002",
            "summary": "Card used at an unknown shop.",
        }
    ]


@pytest.mark.parametrize("category", [None, "", "TRAVEL", "disputes", " DISPUTES"])
def test_missing_or_unrecognised_categories_go_to_general(agent, desk, category):
    outcome = agent.raise_request("CUST-2009", category, "Asked about travel insurance.")
    assert outcome.status == "raised"
    assert outcome.queue == "GENERAL"
    assert outcome.sla_text == "1 working day"
    assert outcome.fell_back is True
    assert outcome.requested_category == category
    assert desk.created[0]["queue"] == "GENERAL"


def test_an_agent_needs_a_fallback_queue(queues, desk):
    without_fallback = {name: q for name, q in queues.items() if not q.is_fallback}
    with pytest.raises(ValueError):
        ActionAgent(without_fallback, raise_tool=desk.raise_service_request)


# --- once per turn, never retried -------------------------------------------------------


def test_at_most_one_request_per_turn(agent, desk):
    assert agent.outcome is None
    first = agent.raise_request("CUST-2002", "DISPUTES", "first")
    second = agent.raise_request("CUST-2002", "COMPLAINTS", "second")
    assert second is first
    assert agent.outcome is first
    assert len(desk.created) == 1


@pytest.mark.parametrize(
    "error", [UpstreamTimeout("slow"), ToolError("down"), InvalidCategory("x")]
)
def test_a_failed_request_is_reported_and_never_retried(queues, error):
    tool = FailingTool(error)
    agent = ActionAgent(queues, raise_tool=tool)
    outcome = agent.raise_request("CUST-2002", "DISPUTES", "summary")
    assert outcome.status == "failed"
    assert outcome.request_id is None
    assert outcome.sla_hours is None
    assert outcome.queue == "DISPUTES"
    assert type(error).__name__ in outcome.error
    assert tool.calls == 1
    agent.raise_request("CUST-2002", "DISPUTES", "summary")
    assert tool.calls == 1  # a failed turn does not try again either


@pytest.mark.parametrize(
    "result",
    [
        {"queue": "DISPUTES", "sla_hours": 48},  # no request id
        {"request_id": "12345", "queue": "DISPUTES", "sla_hours": 48},  # not an SR- id
        {"request_id": REQUEST_ID, "queue": "DISPUTES", "sla_hours": "soon"},
    ],
)
def test_a_malformed_tool_result_is_a_failure(queues, result):
    agent = ActionAgent(queues, raise_tool=lambda *_: result)
    assert agent.raise_request("CUST-2002", "DISPUTES", "summary").status == "failed"


def test_programming_errors_are_not_swallowed(queues):
    agent = ActionAgent(queues, raise_tool=FailingTool(Bug("bug")))
    with pytest.raises(Bug):
        agent.raise_request("CUST-2002", "DISPUTES", "summary")


# --- summary ----------------------------------------------------------------------------


def test_summary_whitespace_is_collapsed_and_length_capped(agent, desk):
    agent.raise_request("CUST-2002", "DISPUTES", "  Card\n\n used   at\tshop. " + "x" * 2000)
    summary = desk.created[0]["summary"]
    assert summary.startswith("Card used at shop. x")
    assert len(summary) <= MAX_SUMMARY_CHARS
    assert summary.endswith("…")


def test_the_customer_id_is_passed_through_unchanged(agent, desk):
    agent.raise_request("CUST-2005", "CREDIT_OPS", "Refer limit increase.")
    assert desk.created[0]["customer_id"] == "CUST-2005"


# --- customer message -------------------------------------------------------------------


def test_the_customer_is_told_the_request_id_and_policy_sla(agent):
    outcome = agent.raise_request("CUST-2002", "DISPUTES", "Card used at an unknown shop.")
    assert REQUEST_ID in outcome.customer_message
    assert "2 working days" in outcome.customer_message
    assert "48" not in outcome.customer_message  # the policy's wording, not the conversion
    assert outcome.citations == (ROUTING_POLICY_SOURCE,)


def test_a_failed_request_gets_the_designed_message(queues):
    agent = ActionAgent(queues, raise_tool=FailingTool(UpstreamTimeout("slow")))
    outcome = agent.raise_request("CUST-2002", "DISPUTES", "summary")
    assert outcome.customer_message == REQUEST_FAILED_MESSAGE
    assert "SR-" not in REQUEST_FAILED_MESSAGE


def test_the_routing_citation_is_governed_policy(corpus):
    assert corpus.chunk(ROUTING_POLICY_SOURCE).governed
    assert "DISPUTES" in corpus.chunk(ROUTING_POLICY_SOURCE).text
