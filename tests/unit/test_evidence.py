"""Evidence: exactly what the responder may use in one turn, built from governed text only.

- Retrieved governed chunks and the sections rule facts cite become citable sources.
- A rule fact is appended to the text of each section it cites, so figures it states count
  as grounded in that section.
- Non-governed content (POL-OPS-012) and per-customer hidden sources never become sources.
"""

from datetime import date

import pytest

from grounded_agent.agents.evidence import build_evidence
from grounded_agent.policy.account import Account
from grounded_agent.policy.disclosure import ACCOUNT_SOURCE, NOT_CITABLE_FOR_CUSTOMER
from grounded_agent.policy.rules import Fact

AS_OF = date(2026, 12, 4)


@pytest.fixture
def account(accounts):
    def build(customer_id: str, **overrides) -> Account:
        return Account.model_validate({**accounts[customer_id], **overrides})

    return build


def test_retrieved_governed_chunks_become_sources(corpus, account):
    evidence = build_evidence(
        corpus,
        question="My annual fee was charged",
        as_of=AS_OF,
        hits=["POL-FEE-007#1", "POL-GOV-009#1"],
        account=account("CUST-2000"),
    )
    assert {"POL-FEE-007#1", "POL-GOV-009#1", ACCOUNT_SOURCE} == set(evidence.sources)
    assert corpus.chunk("POL-FEE-007#1").text in evidence.sources["POL-FEE-007#1"]
    assert "Card-year spend: ₹1,62,000" in evidence.sources[ACCOUNT_SOURCE]
    assert evidence.question == "My annual fee was charged"


def test_without_an_account_there_is_no_account_source(corpus):
    evidence = build_evidence(corpus, question="q", as_of=AS_OF, hits=["POL-FEE-007#1"])
    assert ACCOUNT_SOURCE not in evidence.sources
    assert evidence.account is None
    assert evidence.suppress_sales is False


def test_sections_cited_by_facts_are_added_with_the_fact_text(corpus):
    fact = Fact("There is an open dispute on your account.", ("POL-CRD-001#3", "POL-GOV-009#1"))
    evidence = build_evidence(corpus, question="q", as_of=AS_OF, hits=[], facts=[fact])
    assert {"POL-CRD-001#3", "POL-GOV-009#1"} <= set(evidence.sources)
    for cid in fact.citations:
        assert fact.statement in evidence.sources[cid]
        assert corpus.chunk(cid).text in evidence.sources[cid]
    assert evidence.facts == (fact,)


def test_non_governed_content_is_blocked_and_never_a_source(corpus):
    evidence = build_evidence(corpus, question="q", as_of=AS_OF, hits=["POL-OPS-012#1"])
    assert "POL-OPS-012#1" not in evidence.sources
    assert "not policy" in evidence.blocked["POL-OPS-012"]
    assert "POL-OPS-012#1" in evidence.blocked


def test_hidden_sources_are_blocked_even_when_retrieved(corpus, account):
    evidence = build_evidence(
        corpus,
        question="Can you increase my limit?",
        as_of=AS_OF,
        hits=["POL-CON-004#1", "POL-PRD-010#1", "POL-PRD-010#2"],
        account=account("CUST-2006"),  # vulnerable, Signature
    )
    assert "POL-CON-004#1" not in evidence.sources
    assert "POL-PRD-010#1" not in evidence.sources
    assert "POL-PRD-010#2" in evidence.sources
    assert evidence.blocked["POL-CON-004"] == NOT_CITABLE_FOR_CUSTOMER
    assert "POL-PRD-010#1" in evidence.blocked


def test_a_fact_citing_non_governed_or_hidden_text_is_a_bug(corpus, account):
    with pytest.raises(ValueError):
        build_evidence(corpus, question="q", as_of=AS_OF, facts=[Fact("x", ("POL-OPS-012#1",))])
    with pytest.raises(ValueError):
        build_evidence(
            corpus,
            question="q",
            as_of=AS_OF,
            facts=[Fact("x", ("POL-CON-004#1",))],
            account=account("CUST-2006"),
        )


def test_unknown_reason_codes_are_rejected(corpus):
    with pytest.raises(ValueError):
        build_evidence(corpus, question="q", as_of=AS_OF, reason_codes=["AA07"])


@pytest.mark.parametrize(
    "customer_id, suppressed",
    [("CUST-2006", True), ("CUST-2008", True), ("CUST-2000", False), ("CUST-2003", False)],
)
def test_sales_suppression_comes_from_the_rules(corpus, account, customer_id, suppressed):
    evidence = build_evidence(corpus, question="q", as_of=AS_OF, account=account(customer_id))
    assert evidence.suppress_sales is suppressed


def test_decided_outcome_and_codes_pass_through(corpus):
    evidence = build_evidence(
        corpus,
        question="q",
        as_of=AS_OF,
        required_outcome="decline_with_reason",
        reason_codes=["AA04"],
    )
    assert evidence.required_outcome == "decline_with_reason"
    assert evidence.reason_codes == frozenset({"AA04"})


def test_not_covered_can_be_allowed_only_beside_a_required_answer(corpus):
    from datetime import date

    from grounded_agent.agents.evidence import build_evidence

    as_of = date(2026, 12, 4)
    allowed = build_evidence(
        corpus, question="q", as_of=as_of, required_outcome="answer", not_covered_allowed=True
    )
    assert allowed.not_covered_allowed is True
    assert build_evidence(corpus, question="q", as_of=as_of).not_covered_allowed is False
    for required in (None, "decline_with_reason", "raise_request"):
        with pytest.raises(ValueError):
            build_evidence(
                corpus,
                question="q",
                as_of=as_of,
                required_outcome=required,
                not_covered_allowed=True,
            )
