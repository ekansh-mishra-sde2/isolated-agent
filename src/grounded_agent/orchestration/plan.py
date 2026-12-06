"""Turn planner: decides in code what this turn may say and do (D24).

From the intake label and the account lookup it chooses the rule facts, the required outcome
and reason codes, whether the LLM writes the reply at all, and which service request (if
any) must be raised. Queues are found by the policy's intent label, not a hard-coded name,
so a renamed queue in POL-SVC-006 still routes correctly.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

from grounded_agent.agents.account_agent import AccountLookup
from grounded_agent.agents.intake import IntakeResult, Intent
from grounded_agent.policy.rules import Fact
from grounded_agent.schemas import Outcome, ResponderDraft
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


def queue_for(intent: Intent, queues: Mapping[str, Queue]) -> str | None:
    """The queue whose policy intent label matches this intent, or None (use GENERAL)."""
    raise NotImplementedError


def plan_turn(
    intake: IntakeResult,
    lookup: AccountLookup,
    *,
    question: str,
    as_of: date,
    queues: Mapping[str, Queue],
) -> TurnPlan:
    raise NotImplementedError
