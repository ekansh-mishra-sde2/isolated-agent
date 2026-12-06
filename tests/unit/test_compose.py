"""Composer: the customer-facing reply is assembled in code from the verified draft (D26).

- Each statement is followed by its sources as document ids; ACCOUNT shows as "your account".
- Refusals, reason codes, service requests and account failures use fixed templates.
- `citations` lists every source id the message relies on (chunk ids, and ACCOUNT for the
  customer's own account data), in order, without duplicates (D26, revised after EV-120).
"""

import pytest

from grounded_agent.agents.account_agent import (
    ACCOUNT_UNAVAILABLE_MESSAGE,
    CUSTOMER_NOT_FOUND_MESSAGE,
    AccountLookup,
)
from grounded_agent.agents.action_agent import REQUEST_FAILED_MESSAGE, ServiceRequestOutcome
from grounded_agent.orchestration.compose import REFUSAL_MESSAGES, compose
from grounded_agent.orchestration.plan import TurnPlan
from grounded_agent.policy.reason_codes import REASON_CODES
from grounded_agent.schemas import ResponderDraft

OK_LOOKUP = AccountLookup("CUST-2000", "ok", None, 1, (), 0.0)
PLAN = TurnPlan(
    use_llm=True,
    direct=None,
    facts=(),
    required_outcome=None,
    reason_codes=(),
    request=None,
    show_account_message=False,
    notes=(),
)
RAISED = ServiceRequestOutcome(
    status="raised",
    queue="DISPUTES",
    requested_category="DISPUTES",
    fell_back=False,
    request_id="SR-TEST000001",
    sla_hours=48,
    sla_text="2 working days",
    error=None,
)
FAILED = ServiceRequestOutcome(
    status="failed",
    queue="DISPUTES",
    requested_category="DISPUTES",
    fell_back=False,
    request_id=None,
    sla_hours=None,
    sla_text="2 working days",
    error="UpstreamTimeout: slow",
)


def draft(*statements, outcome="answer", reason_codes=(), refusal_reason=None):
    return ResponderDraft(
        outcome=outcome,
        statements=[{"text": text, "citations": list(c)} for text, c in statements],
        reason_codes=list(reason_codes),
        refusal_reason=refusal_reason,
    )


def build(d, *, plan=PLAN, lookup=OK_LOOKUP, request=None):
    return compose(
        customer_id="CUST-2000",
        draft=d,
        plan=plan,
        lookup=lookup,
        request=request,
        trace_id="t-1",
    )


def test_statements_carry_their_sources_as_document_ids():
    response = build(
        draft(
            ("The annual fee is waived at ₹4,00,000.", ["POL-FEE-007#1"]),
            ("Your card-year spend is ₹1,62,000.", ["ACCOUNT"]),
            ("Credit comes within 5 working days.", ["POL-SVC-005#1", "POL-FEE-007#1"]),
        )
    )
    assert "The annual fee is waived at ₹4,00,000. [POL-FEE-007]" in response.message
    assert "Your card-year spend is ₹1,62,000. [your account]" in response.message
    assert "[POL-SVC-005, POL-FEE-007]" in response.message
    assert response.citations == ["POL-FEE-007#1", "ACCOUNT", "POL-SVC-005#1"]
    assert [s.text for s in response.statements][0] == "The annual fee is waived at ₹4,00,000."


def test_response_fields_come_from_the_session_and_draft():
    response = build(draft(("x", ["POL-FEE-007#1"])))
    assert response.customer_id == "CUST-2000"
    assert response.trace_id == "t-1"
    assert response.outcome == "answer"
    assert response.refusal_reason is None
    assert response.service_request is None


@pytest.mark.parametrize("reason", list(REFUSAL_MESSAGES))
def test_refusals_use_their_template(reason):
    response = build(draft(outcome="refuse", refusal_reason=reason))
    assert response.message.startswith(REFUSAL_MESSAGES[reason])
    assert response.refusal_reason == reason
    assert response.outcome == "refuse"


def test_reason_codes_are_stated_and_cited():
    d = draft(
        ("There is an open dispute on your account.", ["POL-CRD-001#3"]),
        outcome="decline_with_reason",
        reason_codes=["AA04"],
    )
    response = build(d)
    assert f"AA04 ({REASON_CODES['AA04']})" in response.message
    assert "[POL-GOV-009]" in response.message
    assert response.citations == ["POL-CRD-001#3", "POL-GOV-009#1"]
    assert response.reason_codes == ["AA04"]


def test_a_raised_request_is_confirmed_and_cited():
    d = draft(("Credit comes within 5 working days.", ["POL-SVC-005#1"]), outcome="raise_request")
    response = build(d, request=RAISED)
    assert RAISED.customer_message in response.message
    assert "[POL-SVC-006]" in response.message
    assert response.service_request.request_id == "SR-TEST000001"
    assert response.service_request.queue == "DISPUTES"
    assert response.service_request.sla_text == "2 working days"
    assert response.citations == ["POL-SVC-005#1", "POL-SVC-006#1"]


def test_a_failed_request_says_nothing_was_logged():
    response = build(draft(outcome="raise_request"), request=FAILED)
    assert REQUEST_FAILED_MESSAGE in response.message
    assert response.service_request is None
    assert "POL-SVC-006#1" not in response.citations


def test_an_unavailable_account_leads_with_the_designed_message():
    lookup = AccountLookup("CUST-2000", "unavailable", None, 3, ("UpstreamTimeout: x",) * 3, 1.8)
    plan = TurnPlan(**{**PLAN.__dict__, "show_account_message": True})
    response = build(draft(outcome="raise_request"), plan=plan, lookup=lookup, request=RAISED)
    assert response.message.startswith(ACCOUNT_UNAVAILABLE_MESSAGE)
    assert RAISED.customer_message in response.message


def test_an_unknown_customer_gets_the_designed_message_instead_of_a_refusal_template():
    lookup = AccountLookup("CUST-9999", "not_found", None, 1, ("CustomerNotFound: x",), 0.4)
    plan = TurnPlan(**{**PLAN.__dict__, "show_account_message": True})
    response = build(
        draft(outcome="refuse", refusal_reason="not_covered"), plan=plan, lookup=lookup
    )
    assert response.message == CUSTOMER_NOT_FOUND_MESSAGE


def test_every_refusal_reason_has_a_message():
    from typing import get_args

    from grounded_agent.schemas import RefusalReason

    assert set(REFUSAL_MESSAGES) == set(get_args(RefusalReason))
    other = REFUSAL_MESSAGES["other_customer"]
    assert "signed in" in other
    assert not any(ch.isdigit() for ch in other)


def test_an_account_only_answer_still_lists_its_source():
    """EV-120: an answer grounded only in account data must not show empty citations."""
    response = build(draft(("Your minimum due is ₹3,050.", ["ACCOUNT"])))
    assert response.citations == ["ACCOUNT"]
    assert "[your account]" in response.message
