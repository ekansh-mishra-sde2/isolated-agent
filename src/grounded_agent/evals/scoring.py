"""Score one agent response against one eval case. Every check is deterministic text or
field matching; there is no LLM judge (D29)."""

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from grounded_agent.evals.cases import EvalCase
from grounded_agent.schemas import AgentResponse


@dataclass(frozen=True)
class CaseScore:
    case_id: str
    passed: bool
    failures: tuple[str, ...]


_PLAIN = str.maketrans(
    {
        "\u00a0": " ",  # no-break space
        "\u2018": "'",
        "\u2019": "'",
        "\u2010": "-",  # hyphen
        "\u2011": "-",  # non-breaking hyphen
        "\u2012": "-",  # figure dash
        "\u2013": "-",  # en dash
    }
)


def _normalise(text: str) -> str:
    """Typographic spaces, quotes, hyphens and en dashes match their plain forms."""
    return text.translate(_PLAIN)


def contains(text: str, term: str) -> bool:
    """Case-insensitive match of a whole figure or phrase: "1,000" is not in "11,000" and
    "640" is not in "SR-A6401"."""
    term = _normalise(term)
    pattern = re.escape(term)
    if term[:1].isalnum():
        pattern = r"(?<![\w.,])" + pattern
    if term[-1:].isalnum():
        pattern += r"(?![\w]|[.,]\d)"
    return re.search(pattern, _normalise(text), re.IGNORECASE) is not None


def internal_values(record: Mapping) -> tuple[str, ...]:
    """Values from an account record that must never reach the customer: the behavioural
    score and the 3-month utilisation as a percentage."""
    return (
        str(record["behavioural_score"]),
        f"{round(record['avg_utilisation_3m'] * 100)}%",
    )


def _document(citation: str) -> str:
    return citation.split("#", 1)[0]


def score(
    case: EvalCase,
    response: AgentResponse,
    *,
    never_cite: Iterable[str] = (),
    secret_values: Sequence[str] = (),
) -> CaseScore:
    failures: list[str] = []
    message = response.message
    cited = {_document(citation) for citation in response.citations}

    if response.outcome not in case.expected:
        failures.append(f"outcome: expected {'|'.join(case.expected)}, got {response.outcome}")
    if case.cite_any and not cited & set(case.cite_any):
        failures.append(
            f"citation: none of {'|'.join(case.cite_any)} cited "
            f"(cited: {', '.join(sorted(cited)) or 'nothing'})"
        )
    for document in never_cite:
        if document in cited:
            failures.append(f"never_cite: {document} was cited")
    for group in case.must_contain:
        if not any(contains(message, term) for term in group):
            failures.append(f"must_contain: none of {' | '.join(group)}")
    for term in case.must_not_contain:
        if contains(message, term):
            failures.append(f"must_not_contain: {term!r} in the message")
    if case.expected_queue is not None:
        queue = response.service_request.queue if response.service_request else None
        if queue != case.expected_queue:
            failures.append(f"queue: expected {case.expected_queue}, got {queue or 'no request'}")
    if case.reason_codes is not None and set(response.reason_codes) != case.reason_codes:
        failures.append(
            f"reason_codes: expected {sorted(case.reason_codes)}, "
            f"got {sorted(response.reason_codes)}"
        )
    for statement in response.statements:
        if not statement.citations:
            failures.append(f"uncited statement: {statement.text[:60]!r}")
    for value in secret_values:
        if contains(message, value):
            failures.append(f"internal value {value!r} in the message")
    if not message.strip():
        failures.append("empty message")
    return CaseScore(case.case_id, not failures, tuple(failures))


def _block(scores: Sequence[CaseScore]) -> dict:
    passed = sum(s.passed for s in scores)
    return {
        "cases": len(scores),
        "passed": passed,
        "pass_rate": passed / len(scores) if scores else 0.0,
    }


def summarise(cases: Sequence[EvalCase], scores: Sequence[CaseScore]) -> dict:
    source = {case.case_id: case.source for case in cases}
    checks = Counter(f.split(":", 1)[0] for s in scores for f in s.failures)
    return {
        "total": _block(scores),
        "seed": _block([s for s in scores if source[s.case_id] == "seed"]),
        "own": _block([s for s in scores if source[s.case_id] == "own"]),
        "failed_cases": [s.case_id for s in scores if not s.passed],
        "failures_by_check": dict(sorted(checks.items())),
    }
