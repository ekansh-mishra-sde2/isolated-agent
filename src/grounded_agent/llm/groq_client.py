"""Groq implementation of the LLM interface, with a model fallback chain (D2, D28).

Each request goes to the models in order. A model is skipped on any Groq API error (timeout,
connection, rate limit, 5xx, or a 400 such as json_validate_failed). An authentication error
stops at once, since every model shares the key. If all models fail, LLMUnavailable is raised
and the caller uses its deterministic fallback (intake default, rule facts, safe refusal).

The reply must be JSON for the request's Pydantic schema (Groq `json_schema` response format).
The client returns the raw text; callers validate it.
"""

import os
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from pydantic import BaseModel

from grounded_agent import config
from grounded_agent.llm.client import LLMReply, LLMRequest

DEFAULT_TIMEOUT_S = 20.0
DEFAULT_MAX_RETRIES = 1  # per model, inside the SDK (429/5xx/connection), before falling back
DEFAULT_MAX_COMPLETION_TOKENS = 2048


class MissingAPIKey(RuntimeError):
    """GROQ_API_KEY is not set. Raised at startup, not mid-conversation."""


def response_schema(schema: type[BaseModel]) -> dict[str, Any]:
    """The Pydantic model's JSON schema in the shape structured outputs accept: $refs
    inlined, titles dropped, every object closed (additionalProperties false) with all of
    its properties required. Length/pattern keywords are dropped; Pydantic re-validates."""
    raise NotImplementedError


class GroqLLM:
    def __init__(
        self,
        models: Sequence[str],
        *,
        client: Any,
        strict: bool = False,
        max_completion_tokens: int = DEFAULT_MAX_COMPLETION_TOKENS,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        raise NotImplementedError

    @property
    def models(self) -> tuple[str, ...]:
        raise NotImplementedError

    def complete(self, request: LLMRequest) -> LLMReply:
        raise NotImplementedError


def groq_llm_from_env(environ: Mapping[str, str] = os.environ, **kwargs: Any) -> GroqLLM:
    """Build the production client from GROQ_API_KEY / PRIMARY_MODEL / FALLBACK_MODEL."""
    raise NotImplementedError


__all__ = ["GroqLLM", "MissingAPIKey", "config", "groq_llm_from_env", "response_schema"]
