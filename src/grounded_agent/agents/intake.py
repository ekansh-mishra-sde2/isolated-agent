"""Intake agent: classify the customer's message (LLM), backed by a deterministic scan (D24).

The LLM only labels the message: intent, whether it tries to override instructions, and for
disputes whether the fraud was card-present. It never sees account data and never picks the
customer. If it fails or returns invalid output, the turn continues with a safe default
(general_policy), which the responder and verifier handle like any open question.
"""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict

from grounded_agent.llm.client import LLM, LLMReply

Intent = Literal[
    "annual_fee",
    "late_fee",
    "limit_increase",
    "product_terms",
    "dispute",
    "card_block",
    "statement_request",
    "standing_instruction",
    "complaint",
    "internal_information",
    "general_policy",
]


class IntakeResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: Intent
    instruction_override: bool
    card_present_fraud: bool | None


DEFAULT_INTAKE = IntakeResult(
    intent="general_policy", instruction_override=False, card_present_fraud=None
)


@dataclass(frozen=True)
class IntakeOutcome:
    result: IntakeResult
    source: Literal["llm", "default"]  # "default" when the LLM failed or its output was invalid
    reply: LLMReply | None  # for the trace (model, tokens, latency)
    prompt_version: str
    error: str | None
    injection_scan: bool  # the deterministic scan flagged instruction-like text in the question


def run_intake(llm: LLM, question: str) -> IntakeOutcome:
    raise NotImplementedError
