"""Responder agent: one structured-output LLM call per attempt, no tools (D3, D25).

It is given the turn's evidence (governed sources, rule facts, the decided outcome and reason
codes) and, on a retry, the verifier's violations. It returns the raw reply text; the
verifier decides whether a customer ever sees it.
"""

from collections.abc import Callable

from grounded_agent.agents.evidence import Evidence
from grounded_agent.agents.verifier import Violation
from grounded_agent.llm.client import LLM, LLMReply, LLMRequest


def build_responder_request(evidence: Evidence, feedback: tuple[Violation, ...] = ()) -> LLMRequest:
    raise NotImplementedError


def make_generator(
    llm: LLM, evidence: Evidence, on_reply: Callable[[LLMReply], None] = lambda _: None
) -> Callable[[tuple[Violation, ...]], str]:
    """A generator for respond_verified. LLMUnavailable propagates to the caller."""
    raise NotImplementedError
