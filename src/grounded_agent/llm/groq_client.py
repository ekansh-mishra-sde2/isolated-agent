"""Groq implementation of the LLM interface, with a model fallback chain (D2, D28).

Each request goes to the models in order. A model is skipped on any Groq API error (timeout,
connection, rate limit, 5xx, or a 400 such as json_validate_failed) or an empty reply. An
authentication error stops at once, since every model shares the key. If all models fail,
LLMUnavailable is raised and the caller uses its deterministic fallback (intake default, rule
facts, safe refusal).

The reply must be JSON for the request's Pydantic schema (Groq `json_schema` response format).
The client returns the raw text; callers validate it with Pydantic.
"""

import logging
import os
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import groq
from pydantic import BaseModel

from grounded_agent import config
from grounded_agent.llm.client import LLMReply, LLMRequest, LLMUnavailable

logger = logging.getLogger(__name__)

# One attempt per model, then the next model: each model has its own rate-limit bucket, so
# moving on beats waiting on a 429. Worst case per call: models x timeout.
DEFAULT_TIMEOUT_S = 15.0
DEFAULT_MAX_RETRIES = 0
DEFAULT_MAX_COMPLETION_TOKENS = 2048

# Validation-only keywords. Structured outputs may reject them; Pydantic re-checks the reply.
_DROPPED_KEYWORDS = frozenset(
    {"title", "default", "minLength", "maxLength", "pattern", "format", "minItems", "maxItems"}
)


class MissingAPIKey(RuntimeError):
    """GROQ_API_KEY is not set. Raised at startup, not mid-conversation."""


def response_schema(schema: type[BaseModel]) -> dict[str, Any]:
    """The Pydantic model's JSON schema in the shape structured outputs accept: $refs
    inlined, titles dropped, every object closed (additionalProperties false) with all of
    its properties required. Validation-only keywords (lengths, patterns, formats, defaults)
    are dropped; Pydantic re-validates the reply. Dict-typed and recursive fields are not
    supported (none of our schemas has one)."""
    raw = schema.model_json_schema()
    defs = raw.pop("$defs", {})

    def rewrite(node: Any, expanding: tuple[str, ...]) -> Any:
        if isinstance(node, list):
            return [rewrite(item, expanding) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            name = node["$ref"].rsplit("/", 1)[-1]
            if name in expanding:
                raise ValueError(f"recursive schema {name!r} cannot be inlined")
            siblings = {key: value for key, value in node.items() if key != "$ref"}
            return rewrite({**defs[name], **siblings}, (*expanding, name))
        out: dict[str, Any] = {}
        for key, value in node.items():
            if key in _DROPPED_KEYWORDS or key == "$defs":
                continue
            if key == "properties":  # keys here are field names, not keywords
                out[key] = {name: rewrite(sub, expanding) for name, sub in value.items()}
            else:
                out[key] = rewrite(value, expanding)
        if out.get("type") == "object":
            out["additionalProperties"] = False
            out["required"] = list(out.get("properties", {}))
        return out

    return rewrite(raw, ())


def _describe(model: str, exc: Exception) -> str:
    """Model, error type, HTTP status and Groq error code. Never the body: a failed
    generation can echo the customer's message."""
    detail = type(exc).__name__
    status = getattr(exc, "status_code", None)
    if status is not None:
        detail += f" {status}"
    body = getattr(exc, "body", None)
    code = body.get("code") if isinstance(body, dict) else None
    if isinstance(code, str):
        detail += f" {code}"
    return f"{model}: {detail}"


def _content(completion: Any) -> str | None:
    choices = getattr(completion, "choices", None) or []
    if not choices:
        return None
    content = choices[0].message.content
    return content if content and content.strip() else None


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
        if not models:
            raise ValueError("at least one model is required")
        self._models = tuple(models)
        self._client = client
        self._strict = strict
        self._max_completion_tokens = max_completion_tokens
        self._clock = clock

    def __repr__(self) -> str:
        return f"GroqLLM(models={self._models!r}, strict={self._strict})"

    @property
    def models(self) -> tuple[str, ...]:
        return self._models

    def complete(self, request: LLMRequest) -> LLMReply:
        """latency_s covers the whole call, failed models included: it is what the
        customer waited for."""
        kwargs = {
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.user},
            ],
            "temperature": 0,
            "max_completion_tokens": self._max_completion_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": request.schema.__name__,
                    "schema": response_schema(request.schema),
                    "strict": self._strict,
                },
            },
        }
        failures: list[str] = []
        start = self._clock()
        for model in self._models:
            try:
                completion = self._client.chat.completions.create(model=model, **kwargs)
            except groq.AuthenticationError as exc:  # same key for every model: stop
                failures.append(_describe(model, exc))
                break
            except groq.APIError as exc:
                failures.append(_describe(model, exc))
                logger.warning("LLM %s failed (%s); trying next model", request.task, failures[-1])
                continue
            content = _content(completion)
            if content is None:
                failures.append(f"{model}: EmptyReply")
                logger.warning("LLM %s failed (%s); trying next model", request.task, failures[-1])
                continue
            usage = getattr(completion, "usage", None)
            return LLMReply(
                content=content,
                model=getattr(completion, "model", None) or model,
                prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
                latency_s=self._clock() - start,
            )
        raise LLMUnavailable(f"every model failed for {request.task}: " + "; ".join(failures))


def groq_llm_from_env(environ: Mapping[str, str] = os.environ, **kwargs: Any) -> GroqLLM:
    """Build the production client from GROQ_API_KEY / PRIMARY_MODEL / FALLBACK_MODEL."""
    key = environ.get("GROQ_API_KEY", "").strip()
    if not key:
        raise MissingAPIKey(
            "GROQ_API_KEY is not set: put it in .env locally, or bind it from Secret Manager "
            "on Cloud Run."
        )
    kwargs.setdefault("strict", True)  # both default models support it (spike, D6)
    if "client" not in kwargs:
        kwargs["client"] = groq.Groq(
            api_key=key, timeout=DEFAULT_TIMEOUT_S, max_retries=DEFAULT_MAX_RETRIES
        )
    return GroqLLM(config.llm_models(environ), **kwargs)


__all__ = ["GroqLLM", "MissingAPIKey", "groq_llm_from_env", "response_schema"]
