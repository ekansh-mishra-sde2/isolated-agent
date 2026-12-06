"""Run one eval case through the real graph and score it."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from grounded_agent.evals.cases import EvalCase
from grounded_agent.evals.scoring import CaseScore
from grounded_agent.orchestration.graph import Deps
from grounded_agent.schemas import AgentResponse


@dataclass(frozen=True)
class CaseResult:
    case: EvalCase
    score: CaseScore
    response: AgentResponse | None
    trace: dict | None
    error: str | None  # set when the turn crashed


def scenario_deps(deps: Deps, scenario: str) -> Deps:
    """The deps for a case's scenario: account_timeout makes every account lookup time out;
    request_failure makes raise_service_request fail."""
    raise NotImplementedError


def run_case(
    deps: Deps,
    case: EvalCase,
    *,
    graph=None,
    never_cite: Iterable[str] = (),
    secret_values: Sequence[str] = (),
) -> CaseResult:
    raise NotImplementedError
