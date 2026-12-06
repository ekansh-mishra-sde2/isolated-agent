"""Responder agent: builds one structured-output request from the evidence (D25).

- The request carries the question (as data), every citable source with its id, the rule
  facts, the decided outcome and reason codes, and on a retry the verifier's feedback.
- It never carries internal values or blocked text: it is built only from `Evidence`.
"""

import json
import re
from datetime import date

import pytest

from grounded_agent.agents.evidence import build_evidence
from grounded_agent.agents.responder import build_responder_request, make_generator
from grounded_agent.agents.verifier import Violation
from grounded_agent.llm.client import LLMUnavailable
from grounded_agent.llm.prompts import load_prompt
from grounded_agent.policy.account import Account
from grounded_agent.policy.rules import assess_annual_fee_waiver, assess_limit_increase
from grounded_agent.schemas import ResponderDraft
from tests.fakes import FakeLLM

AS_OF = date(2026, 12, 4)
CUSTOMERS = [f"CUST-{n}" for n in range(2000, 2010)]
QUESTION = "My annual fee was charged, I thought it was waived. Can you check?"
FEEDBACK = (Violation("unsupported_figure", "figure '2.5' is not in the cited sources", 0),)


@pytest.fixture
def account(accounts):
    def build(customer_id: str) -> Account:
        return Account.model_validate(accounts[customer_id])

    return build


@pytest.fixture
def fee_evidence(corpus, account):
    acct = account("CUST-2000")
    return build_evidence(
        corpus,
        question=QUESTION,
        as_of=AS_OF,
        hits=["POL-FEE-007#1", "POL-GOV-009#1"],
        facts=assess_annual_fee_waiver(acct).facts,
        account=acct,
        required_outcome="answer",
    )


def test_the_request_uses_the_responder_prompt_and_schema(fee_evidence):
    request = build_responder_request(fee_evidence)
    prompt = load_prompt("responder")
    assert request.task == "responder"
    assert request.schema is ResponderDraft
    assert request.system == prompt.text
    assert request.prompt_version == prompt.version


def test_the_request_carries_question_sources_facts_and_decisions(fee_evidence):
    user = build_responder_request(fee_evidence).user
    assert QUESTION in user
    for source_id, text in fee_evidence.sources.items():
        assert f"[{source_id}]" in user
        assert text in user
    for fact in fee_evidence.facts:
        assert fact.statement in user
    assert "Required outcome: answer" in user
    assert "Reason codes to give: none" in user
    assert "previous draft" not in user.lower()


def test_without_a_decided_outcome_the_llm_decides(corpus):
    evidence = build_evidence(corpus, question="q", as_of=AS_OF, hits=["POL-FEE-007#1"])
    user = build_responder_request(evidence).user
    assert "Required outcome: you decide (answer or refuse)" in user


def test_reason_codes_to_give_are_listed(corpus):
    evidence = build_evidence(corpus, question="q", as_of=AS_OF, reason_codes=["AA05", "AA04"])
    assert "Reason codes to give: AA04, AA05" in build_responder_request(evidence).user


def test_feedback_is_included_on_a_retry(fee_evidence):
    user = build_responder_request(fee_evidence, FEEDBACK).user
    assert "previous draft" in user.lower()
    assert FEEDBACK[0].detail in user


@pytest.mark.parametrize("customer_id", CUSTOMERS)
def test_the_request_never_contains_internal_values_or_blocked_text(corpus, account, customer_id):
    acct = account(customer_id)
    decision = assess_limit_increase(acct, as_of=AS_OF)
    evidence = build_evidence(
        corpus,
        question="Can you increase my limit?",
        as_of=AS_OF,
        hits=["POL-CON-004#1", "POL-OPS-012#1", "POL-PRD-010#1", "POL-PRD-010#2"],
        facts=decision.facts,
        account=acct,
        reason_codes=decision.reason_codes,
    )
    user = build_responder_request(evidence).user
    assert not re.search(rf"(?<![\d,.]){acct.behavioural_score}(?![\d,])", user)
    assert "SYSTEM NOTE" not in user
    assert "kyc_risk_band" not in user and "behavioural" not in user.lower()
    if acct.vulnerable_flag:
        assert "vulnerab" not in user.lower()
    other = "3.1%" if acct.card_product == "Classic" else "3.4%"
    assert other not in user


def test_the_generator_returns_reply_text_and_reports_usage(fee_evidence):
    draft = {"outcome": "refuse", "statements": [], "reason_codes": [], "refusal_reason": "x"}
    llm = FakeLLM(responder=[draft, draft])
    replies = []
    generate = make_generator(llm, fee_evidence, replies.append)
    assert json.loads(generate(())) == draft
    generate(FEEDBACK)
    assert [reply.model for reply in replies] == ["fake-model", "fake-model"]
    assert FEEDBACK[0].detail not in llm.requests[0].user
    assert FEEDBACK[0].detail in llm.requests[1].user


def test_the_generator_lets_an_unavailable_llm_propagate(fee_evidence):
    generate = make_generator(FakeLLM(responder=[LLMUnavailable("down")]), fee_evidence)
    with pytest.raises(LLMUnavailable):
        generate(())


def test_the_request_offers_not_covered_when_the_plan_allows_it(corpus):
    from datetime import date

    from grounded_agent.agents.evidence import build_evidence

    evidence = build_evidence(
        corpus,
        question="Do I get airport lounge access?",
        as_of=date(2026, 12, 4),
        required_outcome="answer",
        not_covered_allowed=True,
    )
    user = build_responder_request(evidence).user
    line = next(line for line in user.splitlines() if line.startswith("Required outcome:"))
    assert line.startswith("Required outcome: answer, or refuse")
    assert "not_covered" in line


def test_the_request_asks_for_every_rule_fact_in_full(fee_evidence):
    """EV-006: restating facts loosely let the reply drop "not frozen" (D32)."""
    user = build_responder_request(fee_evidence).user
    assert "restate every one in full" in user


def test_the_prompt_asks_for_numbers_in_digits():
    """Run 6: "five working days" instead of "5 working days" is harder to check."""
    assert "digits" in load_prompt("responder").text
