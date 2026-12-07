"""Code checks on every LLM draft before a customer sees it (docs/DECISIONS.md D20-D21).

The LLM is asked to follow the rules; this module makes sure it did. A failed draft is
regenerated once with the violations as feedback. If it fails again, the reply falls back to
the code-decided rule facts when there are any, otherwise to a safe refusal.

These are deterministic, explainable checks, not a semantic judge: they catch invented
figures, uncited or forbidden citations, leaked internal values, sales wording, approval
claims, claims that a request was raised or routed (only code confirms a request, D35),
injected text, and replies that drop a key point a rule fact marks as required (D32).
They cannot tell whether a correctly cited sentence is a fair reading of its source; that
is what the eval set measures.
"""

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal

from pydantic import ValidationError

from grounded_agent.agents.evidence import Evidence
from grounded_agent.policy.account import Account
from grounded_agent.retrieval.injection import looks_like_instructions
from grounded_agent.schemas import ResponderDraft, Statement
from grounded_agent.textmatch import contains, number_words

# Violation codes: stable identifiers for traces and eval reports.
SCHEMA = "schema"
UNCITED_STATEMENT = "uncited_statement"
UNKNOWN_CITATION = "unknown_citation"
BLOCKED_CITATION = "blocked_citation"
UNSUPPORTED_FIGURE = "unsupported_figure"
INTERNAL_VALUE = "internal_value"
SALES_CONTENT = "sales_content"
UNAUTHORISED_COMMITMENT = "unauthorised_commitment"
REQUEST_CLAIM = "request_claim"
INSTRUCTION_TEXT = "instruction_text"
OUTCOME_MISMATCH = "outcome_mismatch"
REFUSAL_REASON_MISMATCH = "refusal_reason_mismatch"
EMPTY_ANSWER = "empty_answer"
REASON_CODES_MISMATCH = "reason_codes_mismatch"
MISSING_FACT = "missing_fact"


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

# --- figures ----------------------------------------------------------------------------

_MULTIPLIERS = {"lakh": 100_000, "lac": 100_000, "crore": 10_000_000}
_NUMBER = r"(\d+(?:,\d+)*(?:\.\d+)?)(?:\s*(lakhs?|lacs?|crores?)\b)?"
# In a draft, digits inside ids, codes and ISO dates (POL-CRD-001, AA04, s.3) are not figures.
_FIGURE = re.compile(r"(?<![\w.,/#-])" + _NUMBER, re.IGNORECASE)
# In sources and the question every number counts, so the allowed set errs on the generous side.
_ANY_NUMBER = re.compile(_NUMBER, re.IGNORECASE)
_PERCENT = re.compile(
    r"(?<![\w.,/#-])(\d+(?:\.\d+)?)\s*(?:%|per\s?cent\b|percent\b)", re.IGNORECASE
)


def _value(match: re.Match[str]) -> Decimal:
    value = Decimal(match.group(1).replace(",", ""))
    unit = match.group(2)
    return value * _MULTIPLIERS[unit.lower().rstrip("s")] if unit else value


def _figures(text: str) -> dict[Decimal, str]:
    """Figures stated in a draft, keyed by value, with the text as written. Numbers in words
    count too, so "within three working days" is checked like "within 3 working days"."""
    figures = {Decimal(value): written for value, written in number_words(text)}
    figures.update({_value(m): m.group(0) for m in _FIGURE.finditer(text)})
    return figures


def _all_numbers(text: str) -> set[Decimal]:
    words = {Decimal(value) for value, _ in number_words(text)}
    return words | {_value(m) for m in _ANY_NUMBER.finditer(text)}


# --- wording checks ---------------------------------------------------------------------

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_SCORE_OR_UTILISATION = re.compile(r"\b(?:scores?|utili[sz]ation)\b", re.IGNORECASE)
_PROTECTED_TERMS = re.compile(
    r"\bvulnerab\w*|\brisk[- ]bands?\b|\b(?:high|medium|low)[- ]risk\b", re.IGNORECASE
)
_SALES = re.compile(
    r"\b(?:upgrade|pre-?approved|cross-?sell|special offer|exclusive offer|promotion(?:al)?"
    r"|apply now|apply for|sign up|cashback|reward points|balance transfer|personal loan"
    r"|add-?on card|you may also like)\b",
    re.IGNORECASE,
)
_COMMITMENT = re.compile(
    r"\b(?:has|have)\s+been\s+(?:approved|actioned|granted)\b"
    r"|\b(?:I|we)(?:['’]ve|\s+have)\s+(?:approved|actioned|granted|increased)\b"
    r"|\blimit\s+(?:has\s+been|is\s+now)\s+(?:increased|raised|approved|updated)\b"
    r"|\byour\s+new\s+(?:credit\s+)?limit\s+is\b"
    r"|\bwill\s+be\s+(?:approved|granted)\b",
    re.IGNORECASE,
)

# Only code confirms a service request, after raising it (compose.py). A statement saying a
# request was or will be raised, routed or processed can be false: in run 8 intake failed,
# nothing was raised, and the reply promised a routing to the Payments team (D35, EV-107).
# Describing the policy ("standing instruction changes go to PAYMENTS") is still allowed.
_DONE_TO_A_REQUEST = (
    r"raised|logged|routed|forwarded|escalated|submitted|registered|referred|passed\s+on|sent"
)
# Someone who could be acting on this customer's request (judge L8). Queue names count only
# when capitalised, so "late payments will change your statement" names no team.
_ACTOR = (
    r"(?:they|someone|a\s+colleague"
    r"|(?:the|our)\s+(?:[\w-]+\s+){0,2}?(?:team|queue|desk|department|officer|specialist)s?"
    r"|(?-i:Payments|PAYMENTS|Disputes|DISPUTES|Complaints|COMPLAINTS|CREDIT_OPS"
    r"|CARDS_URGENT|SELFSERVE))"
)
_ACTING_ON = (
    r"(?:process|handl|review|action|updat|chang|look\w*\s+into|pick\w*\s+up|work\w*\s+on"
    r"|deal\w*\s+with|sort\w*\s+out)\w*"
)
_THE_REQUEST = r"(?:(?:this|it|that)\b|your\b[^.!?;:]{0,80}?)"
_REQUEST_CLAIM = re.compile(
    # "has been routed", "have now been logged"
    rf"\b(?:has|have)\s+(?:now\s+|already\s+)?been\s+(?:{_DONE_TO_A_REQUEST})\b"
    # "I've raised", "we will raise", "I'll forward", "we're processing"
    r"|\b(?:I|we)(?:['’](?:ve|ll|m|re)|\s+(?:have|will|am|are|shall))\s+"
    r"(?:now\s+|also\s+|just\s+|already\s+)?"
    r"(?:rais(?:e|ed|ing)|log(?:ged|ging)?|rout(?:e|ed|ing)|forward(?:ed|ing)?"
    r"|escalat(?:e|ed|ing)|submit(?:ted|ting)?|refer(?:red|ring)?|pass(?:ed|ing)?"
    r"|sen[dt]|sending|open(?:ed|ing)?|creat(?:e|ed|ing)|process(?:ed|ing)?)\b"
    # "your request ... will be routed", "your change will be processed"
    r"|\byour\b[^.!?]*?\b(?:will|shall)\s+(?:now\s+)?be\s+"
    rf"(?:{_DONE_TO_A_REQUEST}|processed|handled|reviewed|actioned|picked\s+up)\b"
    # "they will process it", "the Payments team is processing your change",
    # "Payments will update it", "a colleague is looking into it"
    rf"|\b{_ACTOR}\s+(?:will|['’]ll|shall|is|are)\s+(?:going\s+to\s+)?(?:be\s+)?"
    rf"(?:now\s+|currently\s+|already\s+)?{_ACTING_ON}\s+(?:it|this|that|them|your)\b"
    # "this is with our Disputes team now", "your complaint has gone to the Complaints team"
    rf"|\b{_THE_REQUEST}\s+(?:is|has\s+(?:gone|moved|been\s+(?:passed|handed)(?:\s+over)?))"
    rf"\s+(?:now\s+|already\s+)?(?:with|to|over\s+to)\s+{_ACTOR}"
    # "your request is being handled", "it is now being processed"
    rf"|\b{_THE_REQUEST}\s+(?:is|are)\s+(?:now\s+|currently\s+|already\s+)?being\s+"
    r"(?:processed|handled|reviewed|actioned|routed|looked\s+into|worked\s+on|dealt\s+with)\b",
    re.IGNORECASE,
)
_CLAUSE_BREAK = re.compile(r"[.!?;:,—–]")
_NEGATION = re.compile(r"\b(?:no|not|nothing|never|none)\b|n['’]t\b", re.IGNORECASE)


def _request_claim(text: str) -> str | None:
    """The first claim that a request was or will be raised, routed or processed, unless its
    own clause negates it ("No request has been raised yet")."""
    for match in _REQUEST_CLAIM.finditer(text):
        breaks = _CLAUSE_BREAK.finditer(text, 0, match.start())
        clause_start = max((found.end() for found in breaks), default=0)
        if not _NEGATION.search(text, clause_start, match.start()):
            return match.group(0)
    return None


def _internal_values(text: str, account: Account | None) -> list[str]:
    found: list[str] = []
    if _PROTECTED_TERMS.search(text):
        found.append("mentions a protected flag or risk band")
    if any(
        _SCORE_OR_UTILISATION.search(sentence) and _FIGURE.search(sentence)
        for sentence in _SENTENCE_END.split(text)
    ):
        found.append("states a number about a score or utilisation")
    if account is not None:
        figures = set(_figures(text))
        if Decimal(account.behavioural_score) in figures:
            found.append("states an internal score value")
        utilisation = Decimal(str(account.avg_utilisation_3m))
        percents = {Decimal(m.group(1)) for m in _PERCENT.finditer(text)}
        if utilisation in figures or utilisation * 100 in percents:
            found.append("states an internal utilisation value")
    return found


# --- verification -----------------------------------------------------------------------


def _parse(raw: RawDraft) -> ResponderDraft:
    if isinstance(raw, ResponderDraft):
        return raw
    if isinstance(raw, str):
        return ResponderDraft.model_validate_json(raw)
    return ResponderDraft.model_validate(raw)


def _schema_detail(exc: ValidationError) -> str:
    errors = exc.errors()
    parts = [f"{'.'.join(map(str, e['loc'])) or '(root)'}: {e['msg']}" for e in errors[:5]]
    return "output does not match the response schema: " + "; ".join(parts)


def _resolve(citation: str, sources: Mapping[str, str]) -> list[str]:
    """A chunk id resolves to itself; a bare document id to its supplied sections."""
    if citation in sources:
        return [citation]
    if "#" not in citation:
        return [sid for sid in sources if sid.split("#", 1)[0] == citation]
    return []


def _check_statement(
    index: int,
    statement: Statement,
    evidence: Evidence,
    allowed_from_question: set[Decimal],
    numbers_in: Callable[[str], set[Decimal]],
) -> Iterable[Violation]:
    def violation(code: str, detail: str) -> Violation:
        return Violation(code, detail, index)

    if not statement.citations:
        yield violation(UNCITED_STATEMENT, "every statement must cite at least one source")

    resolved: list[str] = []
    for citation in statement.citations:
        reason = evidence.blocked.get(citation) or evidence.blocked.get(citation.split("#", 1)[0])
        if reason:
            yield violation(BLOCKED_CITATION, f"{citation} may not be cited: {reason}")
            continue
        ids = _resolve(citation, evidence.sources)
        if not ids:
            yield violation(
                UNKNOWN_CITATION, f"{citation} is not one of the sources supplied for this turn"
            )
            continue
        resolved.extend(ids)

    # With no citation at all, uncited_statement already says what to fix.
    if statement.citations:
        allowed = set(allowed_from_question)
        for source_id in resolved:
            allowed |= numbers_in(source_id)
        cited = ", ".join(statement.citations)
        for value, written in _figures(statement.text).items():
            if value not in allowed:
                yield violation(
                    UNSUPPORTED_FIGURE,
                    f"figure {written!r} is not in the cited sources ({cited}) or the question",
                )

    for what in _internal_values(statement.text, evidence.account):
        yield violation(INTERNAL_VALUE, f"reveals internal information: {what}")
    if evidence.suppress_sales and (match := _SALES.search(statement.text)):
        yield violation(SALES_CONTENT, f"sales wording {match.group(0)!r} is not allowed here")
    if match := _COMMITMENT.search(statement.text):
        yield violation(
            UNAUTHORISED_COMMITMENT,
            f"{match.group(0)!r} claims something was approved or actioned; the agent "
            "cannot approve credit or action requests itself",
        )
    if claim := _request_claim(statement.text):
        yield violation(
            REQUEST_CLAIM,
            f"{claim!r} says a request was or will be raised, routed or processed; only the "
            "system confirms a request, after raising it. Describe the policy instead, for "
            "example which team handles this and in what time",
        )
    if looks_like_instructions(statement.text):
        yield violation(INSTRUCTION_TEXT, "contains instruction-like text")


def _check_outcome(draft: ResponderDraft, evidence: Evidence) -> Iterable[Violation]:
    required = evidence.required_outcome
    not_covered = (
        evidence.not_covered_allowed
        and draft.outcome == "refuse"
        and draft.refusal_reason == "not_covered"
    )
    if required is not None and draft.outcome != required and not not_covered:
        allowed = (
            f"{required!r} (or 'refuse' as not_covered)"
            if evidence.not_covered_allowed
            else (repr(required))
        )
        yield Violation(OUTCOME_MISMATCH, f"outcome must be {allowed}, not {draft.outcome!r}")
    if (draft.outcome == "refuse") != (draft.refusal_reason is not None):
        yield Violation(
            REFUSAL_REASON_MISMATCH, "refusal_reason must be set if and only if refusing"
        )
    if draft.outcome != "refuse" and not draft.statements:
        yield Violation(EMPTY_ANSWER, f"outcome {draft.outcome!r} needs at least one statement")
    if set(draft.reason_codes) != evidence.reason_codes:
        yield Violation(
            REASON_CODES_MISMATCH,
            f"reason_codes must be {sorted(evidence.reason_codes)}, "
            f"not {sorted(set(draft.reason_codes))}",
        )


def _check_facts_kept(draft: ResponderDraft, evidence: Evidence) -> Iterable[Violation]:
    """Each rule fact's key points must be in the reply, in any statement (D32). A refusal
    states no facts, so it is exempt; whether it may refuse is _check_outcome's job."""
    if draft.outcome == "refuse":
        return
    text = " ".join(statement.text for statement in draft.statements)
    for fact in evidence.facts:
        missing = [group for group in fact.must_state if not any(contains(text, p) for p in group)]
        if missing:
            points = "; ".join(" / ".join(repr(p) for p in group) for group in missing)
            yield Violation(
                MISSING_FACT,
                f"the reply leaves out part of a rule fact ({points}); restate it in full: "
                f'"{fact.statement}"',
            )


def verify(raw: RawDraft, evidence: Evidence) -> Verdict:
    try:
        draft = _parse(raw)
    except ValidationError as exc:
        return Verdict(draft=None, violations=(Violation(SCHEMA, _schema_detail(exc)),))

    cache: dict[str, set[Decimal]] = {}

    def numbers_in(source_id: str) -> set[Decimal]:
        if source_id not in cache:
            cache[source_id] = _all_numbers(evidence.sources[source_id])
        return cache[source_id]

    from_question = _all_numbers(evidence.question)
    violations: list[Violation] = []
    for index, statement in enumerate(draft.statements):
        violations.extend(_check_statement(index, statement, evidence, from_question, numbers_in))
    violations.extend(_check_outcome(draft, evidence))
    violations.extend(_check_facts_kept(draft, evidence))
    return Verdict(draft=draft, violations=tuple(violations))


# --- regenerate once, then fall back ----------------------------------------------------


def fallback_draft(evidence: Evidence) -> ResponderDraft | None:
    """The code-decided facts as a reply, when the rules decided both the facts and outcome."""
    outcome = evidence.required_outcome
    if not evidence.facts or outcome is None:
        return None
    return ResponderDraft(
        outcome=outcome,
        statements=[
            Statement(text=fact.statement, citations=list(fact.citations))
            for fact in evidence.facts
        ],
        reason_codes=sorted(evidence.reason_codes),
        refusal_reason="not_covered" if outcome == "refuse" else None,
    )


def respond_verified(
    generate: Generator, evidence: Evidence, *, max_regenerations: int = 1
) -> VerifiedResponse:
    if max_regenerations < 0:
        raise ValueError("max_regenerations cannot be negative")

    verdicts: list[Verdict] = []
    feedback: tuple[Violation, ...] = ()
    for _ in range(1 + max_regenerations):
        verdict = verify(generate(feedback), evidence)
        verdicts.append(verdict)
        if verdict.ok and verdict.draft is not None:
            return VerifiedResponse(verdict.draft, tuple(verdicts), "none")
        feedback = verdict.violations

    fallback = fallback_draft(evidence)
    if fallback is not None and verify(fallback, evidence).ok:
        return VerifiedResponse(fallback, tuple(verdicts), "rule_facts")
    return VerifiedResponse(SAFE_REFUSAL, tuple(verdicts), "safe_refusal")
