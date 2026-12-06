"""Code checks on every LLM draft before a customer sees it (docs/DECISIONS.md D20-D21).

The LLM is asked to follow the rules; this module makes sure it did. A failed draft is
regenerated once with the violations as feedback. If it fails again, the reply falls back to
the code-decided rule facts when there are any, otherwise to a safe refusal.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from grounded_agent.agents.evidence import Evidence
from grounded_agent.schemas import ResponderDraft


@dataclass(frozen=True)
class Violation:
    code: str  # stable identifier, e.g. "unknown_citation"; logged in the trace
    detail: str  # human-readable; sent back to the LLM as regeneration feedback
    statement: int | None = None  # index into draft.statements, if statement-level


@dataclass(frozen=True)
class Verdict:
    draft: ResponderDraft | None  # None when the output did not match the schema
    violations: tuple[Violation, ...]

    @property
    def ok(self) -> bool:
        return self.draft is not None and not self.violations


Fallback = Literal["none", "rule_facts", "safe_refusal"]


@dataclass(frozen=True)
class VerifiedResponse:
    draft: ResponderDraft
    verdicts: tuple[Verdict, ...]  # one per LLM attempt, for the trace
    fallback: Fallback


RawDraft = str | Mapping[str, Any] | ResponderDraft
Generator = Callable[[tuple[Violation, ...]], RawDraft]

SAFE_REFUSAL = ResponderDraft(
    outcome="refuse", statements=[], reason_codes=[], refusal_reason="not_covered"
)


def verify(raw: RawDraft, evidence: Evidence) -> Verdict:
    raise NotImplementedError


def fallback_draft(evidence: Evidence) -> ResponderDraft | None:
    raise NotImplementedError


def respond_verified(
    generate: Generator, evidence: Evidence, *, max_regenerations: int = 1
) -> VerifiedResponse:
    raise NotImplementedError
