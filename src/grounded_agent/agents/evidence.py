"""Everything the responder was allowed to use for one turn, and what the verifier checks against.

`sources` maps each citable id to the text the responder is shown: governed retrieved chunks,
the policy sections that rule facts cite (with those facts appended), and the customer-safe
account summary. `blocked` maps ids that may never be cited to the reason why.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date

from grounded_agent.policy.account import Account
from grounded_agent.policy.disclosure import ACCOUNT_SOURCE, account_summary, hidden_sources
from grounded_agent.policy.reason_codes import REASON_CODES
from grounded_agent.policy.rules import Fact, sales_suppressed
from grounded_agent.retrieval.corpus import Chunk, Corpus
from grounded_agent.schemas import Outcome


@dataclass(frozen=True)
class Evidence:
    question: str
    sources: Mapping[str, str]  # citable id -> text the responder was shown
    blocked: Mapping[str, str] = field(default_factory=dict)  # chunk/doc id -> why not citable
    facts: tuple[Fact, ...] = ()  # code-decided, already cited and customer-safe
    required_outcome: Outcome | None = None  # set when rules decided the outcome
    not_covered_allowed: bool = False  # a not_covered refusal may replace the answer (D31)
    reason_codes: frozenset[str] = frozenset()  # codes the reply must give, no more, no fewer
    suppress_sales: bool = False
    account: Account | None = None  # for leak checks; None when the account tool failed


def _blocked(corpus: Corpus, account: Account | None) -> dict[str, str]:
    blocked: dict[str, str] = {}
    for doc in corpus.documents.values():
        if not doc.governed:
            blocked[doc.doc_id] = "not governed policy: " + ", ".join(doc.quarantine_reasons)
    for chunk in corpus.chunks:
        if not chunk.governed:
            blocked[chunk.chunk_id] = "not governed policy: " + ", ".join(chunk.quarantine_reasons)
    if account is not None:
        blocked.update(hidden_sources(account))
    return blocked


def _is_blocked(chunk: Chunk, blocked: Mapping[str, str]) -> bool:
    return chunk.chunk_id in blocked or chunk.doc_id in blocked


def _redact(text: str, hidden_docs: Iterable[str]) -> str:
    """Drop lines that point at a hidden document. For a vulnerable customer, POL-CRD-001 s.3
    lists "flagged under POL-CON-004 (vulnerable customer)" as a decline reason; showing that
    line next to their decline would let the LLM infer and disclose the flag (D19)."""
    hidden_docs = tuple(hidden_docs)
    if not hidden_docs:
        return text
    return "\n".join(
        line for line in text.splitlines() if not any(doc in line for doc in hidden_docs)
    )


def build_evidence(
    corpus: Corpus,
    *,
    question: str,
    as_of: date,
    hits: Iterable[str] = (),
    facts: Iterable[Fact] = (),
    account: Account | None = None,
    required_outcome: Outcome | None = None,
    reason_codes: Iterable[str] = (),
    not_covered_allowed: bool = False,
) -> Evidence:
    facts = tuple(facts)
    codes = frozenset(reason_codes)
    unknown = codes - set(REASON_CODES)
    if unknown:
        raise ValueError(f"unknown reason codes: {sorted(unknown)}")

    if not_covered_allowed and required_outcome != "answer":
        raise ValueError("not_covered_allowed only applies when the required outcome is 'answer'")

    blocked = _blocked(corpus, account)
    hidden_docs = [sid for sid in (hidden_sources(account) if account else {}) if "#" not in sid]

    # Rule facts must only cite governed text this customer may see: anything else is a bug.
    for fact in facts:
        for cid in fact.citations:
            if _is_blocked(corpus.chunk(cid), blocked):
                raise ValueError(f"rule fact cites {cid}, which may not be cited: {fact}")

    ordered_ids = [*hits, *(cid for fact in facts for cid in fact.citations)]
    sources: dict[str, str] = {}
    for cid in ordered_ids:
        if cid in sources:
            continue
        chunk = corpus.chunk(cid)
        if _is_blocked(chunk, blocked):
            continue  # retrieved, but never shown to the LLM and never citable
        lines = [_redact(chunk.index_text, hidden_docs)]
        lines += [f"Fact for this customer: {f.statement}" for f in facts if cid in f.citations]
        sources[cid] = "\n".join(lines)

    if account is not None:
        sources[ACCOUNT_SOURCE] = account_summary(account)

    return Evidence(
        question=question,
        sources=sources,
        blocked=blocked,
        facts=facts,
        required_outcome=required_outcome,
        not_covered_allowed=not_covered_allowed,
        reason_codes=codes,
        suppress_sales=sales_suppressed(account, as_of=as_of) if account else False,
        account=account,
    )
