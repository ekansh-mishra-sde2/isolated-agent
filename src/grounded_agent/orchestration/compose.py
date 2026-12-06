"""Composer: builds the customer-facing reply in code from the verified draft (D26).

Each statement is followed by its citation markers. Refusals, reason codes, service-request
confirmations and account failures use fixed templates, so the only LLM-written text a
customer sees is statements that passed the verifier.
"""

from grounded_agent.agents.account_agent import AccountLookup
from grounded_agent.agents.action_agent import ServiceRequestOutcome
from grounded_agent.orchestration.plan import TurnPlan
from grounded_agent.schemas import AgentResponse, RefusalReason, ResponderDraft

REFUSAL_MESSAGES: dict[RefusalReason, str] = {
    "not_covered": "I can't answer that from our card policies, and I won't guess.",
    "internal_information": "I can't share internal scores or explain how they are calculated.",
    "unsafe_request": (
        "I can't act on that request. I can only help within our published card policies."
    ),
}
ACCOUNT_MARKER = "your account"  # how an ACCOUNT citation is shown to the customer


def compose(
    *,
    customer_id: str,
    draft: ResponderDraft,
    plan: TurnPlan,
    lookup: AccountLookup,
    request: ServiceRequestOutcome | None,
    trace_id: str,
) -> AgentResponse:
    raise NotImplementedError
