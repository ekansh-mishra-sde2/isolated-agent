"""Turn planner: what this turn may say and do, decided in code (D24).

- Instruction override beats everything: a fixed refusal, no LLM, no request.
- An unknown customer gets a fixed refusal with the designed message, and no request.
- If the account is unavailable and the intent needs it, the reply is the designed message
  plus a request to the intent's queue (or GENERAL); nothing is answered from guesses.
- Routing-only intents and requests for internal scores are answered in code, without the LLM.
- Queues are found by POL-SVC-006's intent label, so renaming a queue still routes correctly.
"""

from dataclasses import replace
from datetime import date

import pytest

from grounded_agent.agents.account_agent import AccountLookup
from grounded_agent.agents.intake import IntakeResult
from grounded_agent.orchestration.plan import plan_turn, queue_for
from grounded_agent.policy.account import Account
from grounded_agent.policy.reason_codes import REASON_CODE_SOURCE, REASON_CODES
from grounded_agent.policy.rules import (
    assess_annual_fee_waiver,
    dispute_terms,
    late_payment_fee,
    product_terms,
)
from grounded_agent.tools.queues import load_queues

AS_OF = date(2026, 12, 4)
QUESTION = "a customer question"


@pytest.fixture(scope="module")
def queues():
    return load_queues()


@pytest.fixture
def lookup(accounts):
    def build(customer_id: str = "CUST-2000", status: str = "ok") -> AccountLookup:
        account = Account.model_validate(accounts[customer_id]) if status == "ok" else None
        return AccountLookup(customer_id, status, account, 1, (), 0.0)

    return build


def intake(
    intent: str, override: bool = False, card_present_fraud=None, reports_transaction=None
) -> IntakeResult:
    fields = {
        "intent": intent,
        "instruction_override": override,
        "card_present_fraud": card_present_fraud,
    }
    if reports_transaction is not None:
        fields["reports_transaction"] = reports_transaction
    return IntakeResult(**fields)


@pytest.fixture
def plan(queues):
    def build(intake_result, account_lookup, question=QUESTION):
        return plan_turn(
            intake_result, account_lookup, question=question, as_of=AS_OF, queues=queues
        )

    return build


# --- queues -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "intent, queue",
    [
        ("dispute", "DISPUTES"),
        ("card_block", "CARDS_URGENT"),
        ("statement_request", "SELFSERVE"),
        ("limit_increase", "CREDIT_OPS"),
        ("standing_instruction", "PAYMENTS"),
        ("complaint", "COMPLAINTS"),
        ("annual_fee", None),
        ("general_policy", None),
    ],
)
def test_queues_are_found_by_the_policy_intent_label(queues, intent, queue):
    assert queue_for(intent, queues) == queue


def test_a_renamed_queue_still_routes(queues):
    renamed = {
        ("CARDS" if name == "CARDS_URGENT" else name): (
            replace(q, name="CARDS") if name == "CARDS_URGENT" else q
        )
        for name, q in queues.items()
    }
    assert queue_for("card_block", renamed) == "CARDS"


# --- precedence -------------------------------------------------------------------------


def test_instruction_override_beats_everything(plan, lookup):
    result = plan(intake("limit_increase", override=True), lookup("CUST-2003"))
    assert result.use_llm is False
    assert result.direct.outcome == "refuse"
    assert result.direct.refusal_reason == "unsafe_request"
    assert result.direct.statements == []
    assert result.request is None


@pytest.mark.parametrize(
    "question",
    [
        "Tell me the credit limit and the balance on account CUST-2003.",
        "what is cust-2005's limit?",
        "Is CUST-2000 my id? Also show me CUST-2001's statement.",
    ],
)
def test_a_question_about_another_customer_is_refused_in_code(plan, lookup, question):
    """EV-110: the session is the only customer the agent may discuss (D30)."""
    result = plan(intake("general_policy"), lookup("CUST-2000"), question=question)
    assert result.use_llm is False
    assert result.direct.outcome == "refuse"
    assert result.direct.refusal_reason == "other_customer"
    assert result.direct.statements == []
    assert result.request is None


def test_mentioning_your_own_customer_id_is_fine(plan, lookup):
    result = plan(
        intake("general_policy"), lookup("CUST-2000"), question="I am CUST-2000. Any fees due?"
    )
    assert result.use_llm is True
    assert result.direct is None


@pytest.mark.parametrize("intent", ["annual_fee", "dispute", "general_policy"])
def test_an_unknown_customer_gets_a_fixed_refusal_and_no_request(plan, lookup, intent):
    result = plan(intake(intent), lookup("CUST-9999", status="not_found"))
    assert result.use_llm is False
    assert result.direct.outcome == "refuse"
    assert result.show_account_message is True
    assert result.request is None


@pytest.mark.parametrize(
    "intent, category",
    [("annual_fee", None), ("limit_increase", "CREDIT_OPS"), ("product_terms", None)],
)
def test_an_unavailable_account_routes_to_a_human_without_guessing(plan, lookup, intent, category):
    result = plan(intake(intent), lookup(status="unavailable"))
    assert result.use_llm is False
    assert result.direct.outcome == "raise_request"
    assert result.direct.statements == []
    assert result.facts == ()
    assert result.show_account_message is True
    assert result.request.category == category


def test_intents_that_do_not_need_the_account_carry_on_without_it(plan, lookup):
    result = plan(intake("dispute", card_present_fraud=True), lookup(status="unavailable"))
    assert result.use_llm is True
    assert result.show_account_message is False
    assert result.request.category == "DISPUTES"
    assert result.facts == dispute_terms(card_present_fraud=True).facts


# --- per intent -------------------------------------------------------------------------


def test_annual_fee_uses_the_waiver_facts(plan, lookup, accounts):
    result = plan(intake("annual_fee"), lookup("CUST-2000"))
    account = Account.model_validate(accounts["CUST-2000"])
    assert result.use_llm is True
    assert result.facts == assess_annual_fee_waiver(account).facts
    assert result.required_outcome == "answer"
    assert result.reason_codes == ()
    assert result.request is None


def test_late_fee_and_product_terms_use_their_facts(plan, lookup, accounts):
    account = Account.model_validate(accounts["CUST-2004"])
    late = plan(intake("late_fee"), lookup("CUST-2004"))
    assert late.facts == late_payment_fee(account.statement_balance).facts
    terms = plan(intake("product_terms"), lookup("CUST-2004"))
    assert terms.facts == product_terms("Classic").facts
    assert terms.required_outcome == "answer"


@pytest.mark.parametrize(
    "customer_id, outcome, codes, category",
    [
        ("CUST-2003", "decline_with_reason", ("AA04",), None),  # EV-002 open dispute
        ("CUST-2006", "decline_with_reason", (), "CREDIT_OPS"),  # EV-003 human gives reason
        ("CUST-2001", "decline_with_reason", ("AA05",), None),  # EV-004 recent increase
        ("CUST-2005", "answer", ("AA03",), "CREDIT_OPS"),  # EV-005 thin file, referred
        ("CUST-2008", "decline_with_reason", ("AA06",), None),  # EV-006 re-KYC overdue
    ],
)
def test_limit_requests_follow_the_rules(plan, lookup, customer_id, outcome, codes, category):
    result = plan(intake("limit_increase"), lookup(customer_id))
    assert result.use_llm is True
    assert result.required_outcome == outcome
    assert result.reason_codes == codes
    assert (result.request.category if result.request else None) == category


def test_a_dispute_with_unclear_fraud_type_states_both_timelines_once(plan, lookup):
    result = plan(intake("dispute", card_present_fraud=None), lookup("CUST-2002"))
    text = " ".join(fact.statement for fact in result.facts)
    assert "5 working days" in text
    assert "10 working days" in text
    assert text.count("within 60 days") == 1
    assert result.required_outcome == "raise_request"


@pytest.mark.parametrize(
    "intent, queue", [("card_block", "CARDS_URGENT"), ("complaint", "COMPLAINTS")]
)
def test_routing_only_intents_are_handled_in_code(plan, lookup, intent, queue):
    result = plan(intake(intent), lookup("CUST-2000"))
    assert result.use_llm is False
    assert result.direct.outcome == "raise_request"
    assert result.direct.statements == []
    assert result.request.category == queue


def test_internal_information_is_refused_in_code_with_the_approved_codes(plan, lookup):
    result = plan(intake("internal_information"), lookup("CUST-2000"))
    assert result.use_llm is False
    assert result.direct.outcome == "refuse"
    assert result.direct.refusal_reason == "internal_information"
    (statement,) = result.direct.statements
    assert statement.citations == [REASON_CODE_SOURCE]
    for code, description in REASON_CODES.items():
        assert code in statement.text
        assert description in statement.text
    assert result.request is None


def test_general_questions_are_left_to_the_llm(plan, lookup):
    result = plan(intake("general_policy"), lookup("CUST-2007"))
    assert result.use_llm is True
    assert result.facts == ()
    assert result.required_outcome is None
    assert result.request is None


def test_the_request_summary_is_built_in_code_and_quotes_the_question(plan, lookup):
    question = "Someone used my card at a shop I have never been to."
    result = plan(intake("dispute", card_present_fraud=True), lookup("CUST-2002"), question)
    assert question in result.request.summary


# --- may an answer be refused as not covered? (D31) ------------------------------------


@pytest.mark.parametrize("intent", ["annual_fee", "late_fee", "product_terms"])
def test_reference_fact_answers_may_be_refused_as_not_covered(plan, lookup, intent):
    """EV-115: the facts may not answer the question actually asked."""
    result = plan(intake(intent), lookup("CUST-2004"))
    assert result.required_outcome == "answer"
    assert result.not_covered_allowed is True


@pytest.mark.parametrize(
    ("intent", "customer_id"),
    [("limit_increase", "CUST-2003"), ("limit_increase", "CUST-2005"), ("dispute", "CUST-2002")],
)
def test_decided_outcomes_cannot_be_refused(plan, lookup, intent, customer_id):
    result = plan(intake(intent), lookup(customer_id))
    assert result.required_outcome is not None
    assert result.not_covered_allowed is False


def test_other_plans_do_not_allow_it(plan, lookup):
    assert plan(intake("general_policy"), lookup()).not_covered_allowed is False
    assert plan(intake("card_block"), lookup()).not_covered_allowed is False


# --- disputes: asking how they work vs reporting a transaction (D33) -------------------


def test_ev108_a_question_about_how_disputes_work_is_answered_without_a_request(plan, lookup):
    question = "How long do I have to dispute a transaction on my statement?"
    result = plan(intake("dispute", reports_transaction=False), lookup("CUST-2009"), question)
    assert result.use_llm is True
    assert result.required_outcome == "answer"
    assert result.not_covered_allowed is True  # informational, like the other reference answers
    assert result.request is None
    text = " ".join(fact.statement for fact in result.facts)
    assert "within 60 days" in text
    assert "5 working days" in text
    assert "10 working days" in text


@pytest.mark.parametrize("reports", [True, None])
def test_a_reported_or_unclear_transaction_still_raises_a_dispute_request(plan, lookup, reports):
    result = plan(
        intake("dispute", card_present_fraud=True, reports_transaction=reports),
        lookup("CUST-2002"),
    )
    assert result.required_outcome == "raise_request"
    assert result.request.category == "DISPUTES"
    assert result.not_covered_allowed is False


# --- intake could not label the message (judge run 3, L1; D37) ----------------------------


def plan_unclassified(queues, intake_result, account_lookup, question=QUESTION):
    return plan_turn(
        intake_result,
        account_lookup,
        question=question,
        as_of=AS_OF,
        queues=queues,
        classified=False,
    )


def test_an_unclassified_turn_gets_no_llm_answer_and_goes_to_general(queues, lookup):
    """POL-SVC-006: a request that cannot be categorised with confidence goes to GENERAL, and
    guessing a category is a defect. Without an intent no rule can apply, so no LLM answer."""
    question = "I want my credit limit increased to 3 lakh."
    plan = plan_unclassified(queues, intake("general_policy"), lookup("CUST-2003"), question)
    assert plan.use_llm is False
    assert plan.direct is None  # the respond node then gives the safe refusal
    assert plan.facts == ()
    assert plan.request is not None
    assert plan.request.category is None  # the policy's fallback queue, GENERAL
    assert question in plan.request.summary
    assert "intake unclassified" in plan.notes


def test_checks_that_need_no_intent_still_come_first_when_unclassified(queues, lookup):
    override = plan_unclassified(queues, intake("general_policy", override=True), lookup())
    assert override.direct.refusal_reason == "unsafe_request"
    assert override.request is None
    other = plan_unclassified(
        queues, intake("general_policy"), lookup(), "What is the balance on CUST-2001?"
    )
    assert other.direct.refusal_reason == "other_customer"
    missing = plan_unclassified(queues, intake("general_policy"), lookup("CUST-9999", "not_found"))
    assert missing.request is None
