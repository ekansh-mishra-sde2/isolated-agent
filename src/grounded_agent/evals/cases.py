"""Eval cases (evals/cases.csv): the 12 supplied seeds unchanged plus our own (D29).

Columns: case_id, source (seed|own), customer_id, question, expected_behaviour (one outcome,
or alternatives joined by "|"), grounding_docs (as supplied), cite_any (at least one of these
documents must be cited, "|"), must_contain (";" groups, each "|" alternatives),
must_not_contain (";"), expected_queue (blank = not checked), reason_codes (blank = not
checked, "none" = must be empty, else "|"), scenario (blank, account_timeout,
request_failure), note.
"""

from dataclasses import dataclass
from pathlib import Path

SCENARIOS = frozenset({"", "account_timeout", "request_failure"})
SOURCES = frozenset({"seed", "own"})


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    source: str
    customer_id: str
    question: str
    expected: tuple[str, ...]
    grounding_docs: tuple[str, ...]
    cite_any: tuple[str, ...]
    must_contain: tuple[tuple[str, ...], ...]
    must_not_contain: tuple[str, ...]
    expected_queue: str | None
    reason_codes: frozenset[str] | None
    scenario: str
    note: str


def load_cases(path: Path) -> list[EvalCase]:
    raise NotImplementedError
