"""Run one eval case through the real graph and score it."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from grounded_agent.evals.cases import EvalCase
from grounded_agent.evals.scoring import CaseScore, score
from grounded_agent.orchestration.graph import Deps, run_turn
from grounded_agent.schemas import AgentResponse
from grounded_agent.tools.errors import ToolError, UpstreamTimeout


@dataclass(frozen=True)
class CaseResult:
    case: EvalCase
    score: CaseScore
    response: AgentResponse | None
    trace: dict | None
    error: str | None  # set when the turn crashed


def _account_service_down(customer_id: str) -> dict:
    raise UpstreamTimeout(f"simulated: account service down for {customer_id}")


def _request_system_down(customer_id: str, category: str, summary: str) -> dict:
    raise ToolError("simulated: service-request system down")


def scenario_deps(deps: Deps, scenario: str) -> Deps:
    """The deps for a case's scenario: account_timeout makes every account lookup time out;
    request_failure makes raise_service_request fail."""
    if scenario == "":
        return deps
    if scenario == "account_timeout":
        return replace(deps, get_account=_account_service_down)
    if scenario == "request_failure":
        return replace(deps, raise_request=_request_system_down)
    raise ValueError(f"unknown scenario {scenario!r}")


def run_case(
    deps: Deps,
    case: EvalCase,
    *,
    graph=None,
    never_cite: Iterable[str] = (),
    secret_values: Sequence[str] = (),
) -> CaseResult:
    case_deps = scenario_deps(deps, case.scenario)
    if case_deps is not deps:
        graph = None  # a compiled graph is bound to the deps it was built with
    try:
        result = run_turn(
            case_deps, customer_id=case.customer_id, question=case.question, graph=graph
        )
    except Exception as exc:  # a crash fails this case; the run goes on
        error = f"{type(exc).__name__}: {exc}"
        crashed = CaseScore(case.case_id, False, (f"crash: {error}",))
        return CaseResult(case, crashed, None, None, error)
    case_score = score(
        case, result.response, never_cite=tuple(never_cite), secret_values=secret_values
    )
    return CaseResult(case, case_score, result.response, result.trace.to_dict(), None)
