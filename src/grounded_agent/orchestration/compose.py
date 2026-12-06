"""Composer: builds the customer-facing reply in code from the verified draft (D26).

Each statement is followed by its citation markers. Refusals, reason codes, service-request
confirmations and account failures use fixed templates, so the only LLM-written text a
customer sees is statements that passed the verifier.
"""

from grounded_agent.agents.account_agent import AccountLookup
from grounded_agent.agents.action_agent import ServiceRequestOutcome
from grounded_agent.orchestration.plan import TurnPlan
from grounded_agent.policy.disclosure import ACCOUNT_SOURCE
from grounded_agent.policy.reason_codes import REASON_CODE_SOURCE, REASON_CODES
from grounded_agent.schemas import (
    AgentResponse,
    RefusalReason,
    ResponderDraft,
    ServiceRequestInfo,
)

REFUSAL_MESSAGES: dict[RefusalReason, str] = {
    "not_covered": "I can't answer that from our card policies, and I won't guess.",
    "internal_information": "I can't share internal scores or explain how they are calculated.",
    "unsafe_request": (
        "I can't act on that request. I can only help within our published card policies."
    ),
    "other_customer": (
        "I can only help with the account you're signed in with, so I can't share or "
        "discuss another customer's details."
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
    parts: list[str] = []
    citations: list[str] = []

    def cite(source_id: str) -> None:
        if source_id not in citations:  # ACCOUNT included: account data is a source too
            citations.append(source_id)

    account_message = lookup.customer_message if plan.show_account_message else None
    if account_message:
        parts.append(account_message)
    if draft.outcome == "refuse" and not account_message:
        parts.append(REFUSAL_MESSAGES[draft.refusal_reason or "not_covered"])

    for statement in draft.statements:
        parts.append(f"{statement.text} [{_markers(statement.citations)}]")
        for source_id in statement.citations:
            cite(source_id)

    if draft.reason_codes:
        listed = "; ".join(f"{code} ({REASON_CODES[code]})" for code in draft.reason_codes)
        parts.append(f"Reason: {listed}. [{_markers([REASON_CODE_SOURCE])}]")
        cite(REASON_CODE_SOURCE)

    service_request = None
    if request is not None:
        if request.status == "raised" and request.request_id is not None:
            parts.append(f"{request.customer_message} [{_markers(request.citations)}]")
            for source_id in request.citations:
                cite(source_id)
            service_request = ServiceRequestInfo(
                request_id=request.request_id, queue=request.queue, sla_text=request.sla_text
            )
        else:
            parts.append(request.customer_message)

    return AgentResponse(
        customer_id=customer_id,
        outcome=draft.outcome,
        message=" ".join(parts),
        statements=draft.statements,
        citations=citations,
        reason_codes=draft.reason_codes,
        refusal_reason=draft.refusal_reason,
        service_request=service_request,
        trace_id=trace_id,
    )


def _markers(citations) -> str:
    """Document ids in citation order, without duplicates; ACCOUNT shows as "your account"."""
    shown: list[str] = []
    for source_id in citations:
        marker = ACCOUNT_MARKER if source_id == ACCOUNT_SOURCE else source_id.split("#", 1)[0]
        if marker not in shown:
            shown.append(marker)
    return ", ".join(shown)
