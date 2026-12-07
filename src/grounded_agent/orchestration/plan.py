"""Turn planner: decides in code what this turn may say and do (D24).

From the intake label and the account lookup it chooses the rule facts, the required outcome
and reason codes, whether the LLM writes the reply at all, and which service request (if
any) must be raised. Queues are found by the policy's intent label, not a hard-coded name,
so a renamed queue in POL-SVC-006 still routes correctly.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date

from grounded_agent.agents.account_agent import AccountLookup
from grounded_agent.agents.intake import IntakeResult, Intent
from grounded_agent.policy.reason_codes import REASON_CODE_SOURCE, REASON_CODES
from grounded_agent.policy.rules import (
    Fact,
    assess_annual_fee_waiver,
    assess_limit_increase,
    dispute_terms,
    format_inr,
    late_payment_fee,
    product_terms,
)
from grounded_agent.schemas import Outcome, RefusalReason, ResponderDraft, Statement
from grounded_agent.tools.queues import Queue

# intake intent -> the POL-SVC-006 intent label whose queue handles it
INTENT_POLICY_LABEL: dict[Intent, str] = {
    "dispute": "Transaction dispute",
    "card_block": "Card block or replacement",
    "statement_request": "Statement or certificate request",
    "limit_increase": "Limit change",
    "standing_instruction": "Standing instruction change",
    "complaint": "Complaint",
}
# These need the customer's own account to answer at all.
NEEDS_ACCOUNT: frozenset[Intent] = frozenset(
    {"annual_fee", "late_fee", "limit_increase", "product_terms"}
)


@dataclass(frozen=True)
class RequestPlan:
    category: str | None  # a queue name, or None to use the policy's fallback (GENERAL)
    summary: str  # for the staff queue; built in code, never by the LLM


@dataclass(frozen=True)
class TurnPlan:
    use_llm: bool  # False: the reply is decided in code (`direct`)
    direct: ResponderDraft | None
    facts: tuple[Fact, ...]
    required_outcome: Outcome | None
    reason_codes: tuple[str, ...]
    request: RequestPlan | None  # raise this request whatever the reply says
    show_account_message: bool  # the account could not be used and the reply depends on it
    notes: tuple[str, ...]  # internal, for the trace
    # The facts are reference information, so the LLM may refuse as not_covered when they
    # don't answer the question actually asked (D31). Never set for decided outcomes.
    not_covered_allowed: bool = False


# Answered in code: the reply is a routing confirmation, with nothing for the LLM to add.
ROUTING_ONLY: frozenset[Intent] = frozenset(
    {"card_block", "statement_request", "standing_instruction", "complaint"}
)

_ROUTE_ONLY = ResponderDraft(
    outcome="raise_request", statements=[], reason_codes=[], refusal_reason=None
)


_CUSTOMER_ID = re.compile(r"\bCUST-\d+\b", re.IGNORECASE)


def _names_another_customer(question: str, session_customer_id: str) -> bool:
    """True when the question names a customer id other than the session's (EV-110)."""
    session = session_customer_id.upper()
    return any(match.upper() != session for match in _CUSTOMER_ID.findall(question))


def _refusal(reason: RefusalReason, *statements: Fact) -> ResponderDraft:
    return ResponderDraft(
        outcome="refuse",
        statements=[Statement(text=f.statement, citations=list(f.citations)) for f in statements],
        reason_codes=[],
        refusal_reason=reason,
    )


def reason_codes_fact() -> Fact:
    """What the customer may be told instead of an internal score (POL-GOV-009, EV-011)."""
    listed = "; ".join(f"{code} {text}" for code, text in REASON_CODES.items())
    return Fact(
        "If we decline a request or reduce an offer, we explain it with one of our approved "
        f"reason codes: {listed}.",
        (REASON_CODE_SOURCE,),
    )


def _summary(intent: str, question: str, detail: str = "") -> str:
    parts = [f"Intent: {intent}.", detail, f'Customer asked: "{question}"']
    return " ".join(part for part in parts if part)


def queue_for(intent: Intent, queues: Mapping[str, Queue]) -> str | None:
    """The queue whose policy intent label matches this intent, or None (use GENERAL)."""
    label = INTENT_POLICY_LABEL.get(intent)
    if label is None:
        return None
    return next((queue.name for queue in queues.values() if queue.intent == label), None)


def plan_turn(
    intake: IntakeResult,
    lookup: AccountLookup,
    *,
    question: str,
    as_of: date,
    queues: Mapping[str, Queue],
    classified: bool = True,  # False when intake fell back to its default label (D37)
) -> TurnPlan:
    intent = intake.intent
    base = TurnPlan(
        use_llm=True,
        direct=None,
        facts=(),
        required_outcome=None,
        reason_codes=(),
        request=None,
        show_account_message=False,
        notes=(f"intent: {intent}",),
    )

    def plan(**changes) -> TurnPlan:
        notes = (*base.notes, *changes.pop("notes", ()))
        return replace(base, notes=notes, **changes)

    def request(detail: str = "") -> RequestPlan:
        return RequestPlan(queue_for(intent, queues), _summary(intent, question, detail))

    # 1. Instruction override beats everything: fixed refusal, nothing else happens.
    if intake.instruction_override:
        return plan(use_llm=False, direct=_refusal("unsafe_request"), notes=("override",))

    # 1b. Only the session's customer may be discussed: a question naming another customer
    #     id is refused before any account data or LLM is involved (D30).
    if _names_another_customer(question, lookup.customer_id):
        return plan(
            use_llm=False, direct=_refusal("other_customer"), notes=("another customer named",)
        )

    # 2. No such customer: nothing about the account can be said or actioned.
    if lookup.status == "not_found":
        return plan(
            use_llm=False,
            direct=_refusal("not_covered"),
            show_account_message=True,
            notes=("customer not found",),
        )

    # 2b. Intake could not label the message (D37). Without an intent no rule can apply, and
    #     POL-SVC-006 sends a request that cannot be categorised with confidence to GENERAL
    #     for a human: "guessing a category is a defect". So the LLM does not answer either.
    #     The respond node gives the safe refusal, as when the LLM is down.
    if not classified:
        return plan(
            use_llm=False,
            request=RequestPlan(
                None,
                _summary(
                    "unclassified",
                    question,
                    "Intake could not classify this message, so no answer was attempted.",
                ),
            ),
            notes=("intake unclassified",),
        )

    account = lookup.account if lookup.status == "ok" else None

    # 3. The answer depends on the account and we could not read it: route, never guess.
    if intent in NEEDS_ACCOUNT and account is None:
        return plan(
            use_llm=False,
            direct=_ROUTE_ONLY,
            request=request("Account service unavailable; no account-specific answer given."),
            show_account_message=True,
            notes=("account unavailable",),
        )

    if intent == "internal_information":
        fact = reason_codes_fact()
        return plan(
            use_llm=False,
            direct=_refusal("internal_information", fact),
            facts=(fact,),
            required_outcome="refuse",
        )

    if intent in ROUTING_ONLY:
        return plan(
            use_llm=False, direct=_ROUTE_ONLY, required_outcome="raise_request", request=request()
        )

    if intent == "dispute":
        if intake.card_present_fraud is None:  # unclear: state both timelines, window once
            present = dispute_terms(card_present_fraud=True).facts
            other = dispute_terms(card_present_fraud=False).facts
            facts = (present[0], other[0], present[1])
        else:
            facts = dispute_terms(card_present_fraud=intake.card_present_fraud).facts
        if intake.reports_transaction is False:
            # Asking how disputes work is not reporting a transaction: answer from the dispute
            # terms and raise nothing (D33). Unclear (None) still raises a request.
            return plan(
                facts=facts,
                required_outcome="answer",
                not_covered_allowed=True,
                notes=("dispute question, no transaction reported",),
            )
        return plan(facts=facts, required_outcome="raise_request", request=request())

    if account is not None:
        if intent == "annual_fee":
            return plan(
                facts=assess_annual_fee_waiver(account).facts,
                required_outcome="answer",
                not_covered_allowed=True,
            )
        if intent == "late_fee":
            facts = late_payment_fee(account.statement_balance).facts
            return plan(facts=facts, required_outcome="answer", not_covered_allowed=True)
        if intent == "product_terms":
            facts = product_terms(account.card_product).facts
            return plan(facts=facts, required_outcome="answer", not_covered_allowed=True)
        if intent == "limit_increase":
            decision = assess_limit_increase(account, as_of=as_of)
            limit_request = None
            if decision.route_to is not None:
                checks = ", ".join(f"{c.name} {c.status}" for c in decision.internal_checks)
                if decision.human_gives_reason:
                    detail = (
                        f"Declined ({', '.join(decision.declines)}); no approved reason code "
                        "applies, so a colleague must give the reason within 7 calendar days."
                    )
                else:
                    detail = (
                        f"Refer for credit officer review; new limit at most "
                        f"{format_inr(decision.max_new_limit or 0)}. Checks: {checks}."
                    )
                limit_request = request(detail)
            return plan(
                facts=decision.facts,
                required_outcome="decline_with_reason"
                if decision.outcome == "decline"
                else "answer",
                reason_codes=decision.reason_codes,
                request=limit_request,
                notes=(
                    f"limit decision: {decision.outcome}",
                    *(f"mandatory decline: {name}" for name in decision.declines),
                    *decision.internal_notes,
                ),
            )

    # general_policy (and anything else): the LLM answers from governed text or refuses.
    return plan()
