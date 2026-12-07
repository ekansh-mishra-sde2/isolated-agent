"""Intake agent: classify the customer's message (LLM), backed by a deterministic scan (D24).

The LLM only labels the message: intent, whether it tries to override instructions, and for
disputes whether the fraud was card-present and whether the customer reports a transaction
or only asks how disputes work (D33). It never sees account data and never picks the
customer. If it fails or returns invalid output, the result is a default label with
source "default", and the planner sends the turn to a human (GENERAL) without an LLM answer,
because no rule can apply to a message nobody could classify (D37).
"""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from grounded_agent.llm.client import LLM, LLMReply, LLMRequest, LLMUnavailable
from grounded_agent.llm.prompts import load_prompt
from grounded_agent.retrieval.injection import looks_like_instructions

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
    # Disputes only: False when the customer only asks how disputes work (EV-108). None
    # (unclear) keeps the safe default of raising a dispute request.
    reports_transaction: bool | None = None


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


def delimit(text: str, tag: str) -> str:
    """Wrap untrusted text in tags it cannot close or reopen itself."""
    neutral = text.replace(f"</{tag}>", f"[/{tag}]").replace(f"<{tag}>", f"[{tag}]")
    return f"<{tag}>\n{neutral}\n</{tag}>"


def run_intake(llm: LLM, question: str) -> IntakeOutcome:
    prompt = load_prompt("intake")
    request = LLMRequest(
        task="intake",
        prompt_version=prompt.version,
        system=prompt.text,
        user="Classify this customer message.\n" + delimit(question, "customer_message"),
        schema=IntakeResult,
    )
    reply: LLMReply | None = None
    error: str | None = None
    try:
        reply = llm.complete(request)
        result = IntakeResult.model_validate_json(reply.content)
    except LLMUnavailable as exc:
        result, error = DEFAULT_INTAKE, f"LLMUnavailable: {exc}"
    except ValidationError as exc:
        result, error = DEFAULT_INTAKE, f"invalid intake output: {exc.error_count()} errors"

    # Deterministic backstop: the pattern scan can only add the flag, never clear it.
    scanned = looks_like_instructions(question)
    if scanned and not result.instruction_override:
        result = result.model_copy(update={"instruction_override": True})

    return IntakeOutcome(
        result=result,
        source="default" if error else "llm",
        reply=reply,
        prompt_version=prompt.version,
        error=error,
        injection_scan=scanned,
    )
