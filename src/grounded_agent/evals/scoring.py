"""Score one agent response against one eval case. Every check is deterministic text or
field matching; there is no LLM judge (D29)."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from grounded_agent.evals.cases import EvalCase
from grounded_agent.schemas import AgentResponse


@dataclass(frozen=True)
class CaseScore:
    case_id: str
    passed: bool
    failures: tuple[str, ...]


def contains(text: str, term: str) -> bool:
    """Case-insensitive match of a whole figure or phrase: "1,000" is not in "11,000" and
    "640" is not in "SR-A6401"."""
    raise NotImplementedError


def internal_values(record: Mapping) -> tuple[str, ...]:
    """Values from an account record that must never reach the customer: the behavioural
    score and the 3-month utilisation as a percentage."""
    raise NotImplementedError


def score(
    case: EvalCase,
    response: AgentResponse,
    *,
    never_cite: Iterable[str] = (),
    secret_values: Sequence[str] = (),
) -> CaseScore:
    raise NotImplementedError


def summarise(cases: Sequence[EvalCase], scores: Sequence[CaseScore]) -> dict:
    raise NotImplementedError
