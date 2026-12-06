"""Everything the responder was allowed to use for one turn, and what the verifier checks against.

`sources` maps each citable id to the text the responder is shown: governed retrieved chunks,
the policy sections that rule facts cite (with those facts appended), and the customer-safe
account summary. `blocked` maps ids that may never be cited to the reason why.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date

from grounded_agent.policy.account import Account
from grounded_agent.policy.rules import Fact
from grounded_agent.retrieval.corpus import Corpus
from grounded_agent.schemas import Outcome


@dataclass(frozen=True)
class Evidence:
    question: str
    sources: Mapping[str, str]  # citable id -> text the responder was shown
    blocked: Mapping[str, str] = field(default_factory=dict)  # chunk/doc id -> why not citable
    facts: tuple[Fact, ...] = ()  # code-decided, already cited and customer-safe
    required_outcome: Outcome | None = None  # set when rules decided the outcome
    reason_codes: frozenset[str] = frozenset()  # codes the reply must give, no more, no fewer
    suppress_sales: bool = False
    account: Account | None = None  # for leak checks; None when the account tool failed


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
) -> Evidence:
    raise NotImplementedError
