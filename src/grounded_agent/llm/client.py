"""The LLM interface the agents depend on. The Groq implementation (fallback chain) comes next.

Agents never import a provider SDK: they call `LLM.complete` with a versioned prompt and the
Pydantic schema the reply must match, and get the raw text back. Tests inject a fake.
"""

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel


@dataclass(frozen=True)
class LLMRequest:
    task: str  # "intake" | "responder"; also the trace label
    prompt_version: str  # from the prompt file header, logged in every trace
    system: str
    user: str
    schema: type[BaseModel]  # the reply must be JSON matching this


@dataclass(frozen=True)
class LLMReply:
    content: str  # raw text as returned; callers validate it
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float


class LLMUnavailable(Exception):
    """Every model in the fallback chain failed. Callers use their deterministic fallback."""


class LLM(Protocol):
    def complete(self, request: LLMRequest) -> LLMReply: ...
