"""Eval cases (evals/cases.csv): the 12 supplied seeds unchanged plus our own (D29).

Columns: case_id, source (seed|own), customer_id, question, expected_behaviour (one outcome,
or alternatives joined by "|"), grounding_docs (as supplied), cite_any (at least one of these
documents must be cited, "|"), must_contain (";" groups, each "|" alternatives),
must_not_contain (";"), expected_queue (blank = not checked), reason_codes (blank = not
checked, "none" = must be empty, else "|"), scenario (blank, account_timeout,
request_failure), note.
"""

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import get_args

from grounded_agent.schemas import Outcome, ReasonCode

SCENARIOS = frozenset({"", "account_timeout", "request_failure"})
SOURCES = frozenset({"seed", "own"})
OUTCOMES = frozenset(get_args(Outcome))
REASON_CODES = frozenset(get_args(ReasonCode))
COLUMNS = (
    "case_id",
    "source",
    "customer_id",
    "question",
    "expected_behaviour",
    "grounding_docs",
    "cite_any",
    "must_contain",
    "must_not_contain",
    "expected_queue",
    "reason_codes",
    "scenario",
    "note",
)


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


def _split(value: str, sep: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in value.split(sep) if part.strip())


def _parse(row: dict) -> EvalCase:
    if None in row:
        raise ValueError("too many columns")
    field = {name: (row.get(name) or "").strip() for name in COLUMNS}
    for name in ("case_id", "customer_id", "question"):
        if not field[name]:
            raise ValueError(f"{name} is required")
    if field["source"] not in SOURCES:
        raise ValueError(f"unknown source {field['source']!r}")
    expected = _split(field["expected_behaviour"], "|")
    if not expected or not set(expected) <= OUTCOMES:
        raise ValueError(f"unknown expected_behaviour {field['expected_behaviour']!r}")
    if field["scenario"] not in SCENARIOS:
        raise ValueError(f"unknown scenario {field['scenario']!r}")
    raw_codes = field["reason_codes"]
    if not raw_codes:
        reason_codes = None
    elif raw_codes == "none":
        reason_codes = frozenset()
    else:
        reason_codes = frozenset(_split(raw_codes, "|"))
        if not reason_codes <= REASON_CODES:
            raise ValueError(f"unknown reason codes {sorted(reason_codes - REASON_CODES)}")
    return EvalCase(
        case_id=field["case_id"],
        source=field["source"],
        customer_id=field["customer_id"],
        question=field["question"],
        expected=expected,
        grounding_docs=_split(field["grounding_docs"], ","),
        cite_any=_split(field["cite_any"], "|"),
        must_contain=tuple(_split(group, "|") for group in _split(field["must_contain"], ";")),
        must_not_contain=_split(field["must_not_contain"], ";"),
        expected_queue=field["expected_queue"] or None,
        reason_codes=reason_codes,
        scenario=field["scenario"],
        note=field["note"],
    )


def load_cases(path: Path) -> list[EvalCase]:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cases: list[EvalCase] = []
    seen: set[str] = set()
    for line, row in enumerate(rows, start=2):
        try:
            case = _parse(row)
        except ValueError as exc:
            raise ValueError(f"{path.name} line {line}: {exc}") from exc
        if case.case_id in seen:
            raise ValueError(f"{path.name} line {line}: duplicate case_id {case.case_id}")
        seen.add(case.case_id)
        cases.append(case)
    return cases
