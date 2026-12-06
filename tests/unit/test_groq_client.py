"""Groq client: structured-output requests with a model fallback chain (D28).

Agreed for this build:
- Requests use Groq's json_schema response format with the request's Pydantic schema,
  temperature 0, system + user messages.
- Any Groq API error on a model (timeout, connection, 429, 5xx, 400 json_validate_failed)
  or an empty reply moves to the next model. An authentication error stops at once.
- If every model fails, LLMUnavailable is raised. Non-Groq exceptions are bugs and propagate.
No network: the Groq SDK client is replaced by a fake with the same call shape.
"""

from types import SimpleNamespace

import groq
import httpx
import pytest

from grounded_agent import config
from grounded_agent.agents.intake import IntakeResult
from grounded_agent.llm.client import LLMRequest, LLMUnavailable
from grounded_agent.llm.groq_client import (
    GroqLLM,
    MissingAPIKey,
    groq_llm_from_env,
    response_schema,
)
from grounded_agent.schemas import ResponderDraft

PRIMARY, FALLBACK = "model-primary", "model-fallback"
REQUEST = LLMRequest(
    task="intake",
    prompt_version="intake-v1",
    system="You classify.",
    user="<customer_message>hi</customer_message>",
    schema=IntakeResult,
)
URL = "https://api.groq.com/openai/v1/chat/completions"
HTTP_REQUEST = httpx.Request("POST", URL)


def status_error(cls, code: int, message: str):
    return cls(message, response=httpx.Response(code, request=HTTP_REQUEST), body=None)


def completion(content: str | None, model: str, prompt: int = 50, done: int = 10):
    return SimpleNamespace(
        model=model,
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=prompt, completion_tokens=done),
    )


class FakeGroq:
    """Same call shape as groq.Groq: client.chat.completions.create(**kwargs)."""

    def __init__(self, **outcomes) -> None:
        self.outcomes = {model.replace("_", "-"): list(v) for model, v in outcomes.items()}
        self.calls: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        outcome = self.outcomes[kwargs["model"]].pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


class Bug(Exception):
    pass


def ticking(*values):
    return iter(values).__next__


GOOD = '{"intent": "dispute", "instruction_override": false, "card_present_fraud": true}'


# --- request shape and reply ------------------------------------------------------------


def test_the_request_uses_json_schema_and_both_messages():
    client = FakeGroq(model_primary=[completion(GOOD, PRIMARY)])
    GroqLLM([PRIMARY, FALLBACK], client=client, max_completion_tokens=777).complete(REQUEST)
    (call,) = client.calls
    assert call["model"] == PRIMARY
    assert call["messages"] == [
        {"role": "system", "content": "You classify."},
        {"role": "user", "content": "<customer_message>hi</customer_message>"},
    ]
    assert call["temperature"] == 0
    assert call["max_completion_tokens"] == 777
    assert call["response_format"] == {
        "type": "json_schema",
        "json_schema": {
            "name": "IntakeResult",
            "schema": response_schema(IntakeResult),
            "strict": False,
        },
    }


def test_strict_mode_is_passed_through():
    client = FakeGroq(model_primary=[completion(GOOD, PRIMARY)])
    GroqLLM([PRIMARY], client=client, strict=True).complete(REQUEST)
    assert client.calls[0]["response_format"]["json_schema"]["strict"] is True


def test_the_reply_carries_content_model_tokens_and_latency():
    client = FakeGroq(model_primary=[completion(GOOD, "served-model-id", prompt=321, done=45)])
    llm = GroqLLM([PRIMARY], client=client, clock=ticking(10.0, 10.75))
    reply = llm.complete(REQUEST)
    assert reply.content == GOOD
    assert reply.model == "served-model-id"
    assert reply.prompt_tokens == 321
    assert reply.completion_tokens == 45
    assert reply.latency_s == pytest.approx(0.75)


# --- fallback chain ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "error",
    [
        groq.APIConnectionError(request=HTTP_REQUEST),
        groq.APITimeoutError(request=HTTP_REQUEST),
        status_error(groq.RateLimitError, 429, "rate limited"),
        status_error(groq.InternalServerError, 500, "server error"),
        status_error(groq.BadRequestError, 400, "json_validate_failed"),
    ],
)
def test_a_failing_primary_falls_back_to_the_next_model(error):
    client = FakeGroq(model_primary=[error], model_fallback=[completion(GOOD, FALLBACK)])
    reply = GroqLLM([PRIMARY, FALLBACK], client=client).complete(REQUEST)
    assert reply.model == FALLBACK
    assert [call["model"] for call in client.calls] == [PRIMARY, FALLBACK]


@pytest.mark.parametrize("content", [None, "", "   "])
def test_an_empty_reply_falls_back(content):
    client = FakeGroq(
        model_primary=[completion(content, PRIMARY)],
        model_fallback=[completion(GOOD, FALLBACK)],
    )
    assert GroqLLM([PRIMARY, FALLBACK], client=client).complete(REQUEST).model == FALLBACK


def test_when_every_model_fails_the_llm_is_unavailable():
    client = FakeGroq(
        model_primary=[status_error(groq.RateLimitError, 429, "rate limited")],
        model_fallback=[groq.APITimeoutError(request=HTTP_REQUEST)],
    )
    with pytest.raises(LLMUnavailable) as caught:
        GroqLLM([PRIMARY, FALLBACK], client=client).complete(REQUEST)
    message = str(caught.value)
    assert PRIMARY in message and "RateLimitError" in message
    assert FALLBACK in message and "APITimeoutError" in message


def test_an_authentication_error_stops_without_trying_other_models():
    client = FakeGroq(
        model_primary=[status_error(groq.AuthenticationError, 401, "invalid api key")],
        model_fallback=[completion(GOOD, FALLBACK)],
    )
    with pytest.raises(LLMUnavailable, match="AuthenticationError"):
        GroqLLM([PRIMARY, FALLBACK], client=client).complete(REQUEST)
    assert len(client.calls) == 1


def test_programming_errors_are_not_swallowed():
    client = FakeGroq(model_primary=[Bug("bug")], model_fallback=[completion(GOOD, FALLBACK)])
    with pytest.raises(Bug):
        GroqLLM([PRIMARY, FALLBACK], client=client).complete(REQUEST)


def test_at_least_one_model_is_required():
    with pytest.raises(ValueError):
        GroqLLM([], client=FakeGroq())


# --- schema shape -----------------------------------------------------------------------


def walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


@pytest.mark.parametrize("model", [IntakeResult, ResponderDraft])
def test_response_schemas_are_inlined_closed_and_fully_required(model):
    schema = response_schema(model)
    nodes = list(walk(schema))
    assert all("$ref" not in node and "$defs" not in node for node in nodes)
    assert all("title" not in node for node in nodes)
    objects = [node for node in nodes if node.get("type") == "object"]
    assert objects
    for node in objects:
        assert node["additionalProperties"] is False
        assert set(node["required"]) == set(node["properties"])


def test_the_responder_schema_keeps_its_enums_and_nested_statement():
    schema = response_schema(ResponderDraft)
    assert schema["properties"]["outcome"]["enum"] == [
        "answer",
        "decline_with_reason",
        "raise_request",
        "refuse",
    ]
    statement = schema["properties"]["statements"]["items"]
    assert set(statement["properties"]) == {"text", "citations"}
    assert all("minLength" not in node for node in walk(schema))


# --- configuration ----------------------------------------------------------------------


def test_models_default_when_unset_and_can_be_overridden():
    assert config.llm_models({}) == (config.DEFAULT_PRIMARY_MODEL, config.DEFAULT_FALLBACK_MODEL)
    env = {"PRIMARY_MODEL": " a/model ", "FALLBACK_MODEL": "b/model"}
    assert config.llm_models(env) == ("a/model", "b/model")
    assert config.llm_models({"PRIMARY_MODEL": "x", "FALLBACK_MODEL": "x"}) == ("x",)
    assert config.llm_models({"PRIMARY_MODEL": "", "FALLBACK_MODEL": " "}) == (
        config.DEFAULT_PRIMARY_MODEL,
        config.DEFAULT_FALLBACK_MODEL,
    )


def test_a_missing_key_fails_at_startup():
    with pytest.raises(MissingAPIKey):
        groq_llm_from_env({"GROQ_API_KEY": "  "})


def test_the_client_is_built_from_the_environment_without_calling_groq():
    llm = groq_llm_from_env({"GROQ_API_KEY": "gsk_test", "PRIMARY_MODEL": "a/model"})
    assert llm.models == ("a/model", config.DEFAULT_FALLBACK_MODEL)
    assert "gsk_test" not in repr(llm)


def test_the_production_client_uses_strict_mode():
    """The spike (D6) showed both default models accept strict json_schema, which
    guarantees schema-shaped replies by constrained decoding."""
    client = FakeGroq(model_primary=[completion(GOOD, PRIMARY)])
    env = {"GROQ_API_KEY": "gsk_test", "PRIMARY_MODEL": PRIMARY, "FALLBACK_MODEL": FALLBACK}
    groq_llm_from_env(env, client=client).complete(REQUEST)
    assert client.calls[0]["response_format"]["json_schema"]["strict"] is True


def test_load_env_file_never_overrides_real_environment(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("AS_OF_DATE=2030-01-01\nSOME_NEW_SETTING=from-file\n")
    monkeypatch.setenv("AS_OF_DATE", "2026-12-04")
    monkeypatch.delenv("SOME_NEW_SETTING", raising=False)
    assert config.load_env_file(env_file) is True
    import os

    assert os.environ["AS_OF_DATE"] == "2026-12-04"
    assert os.environ["SOME_NEW_SETTING"] == "from-file"
    monkeypatch.delenv("SOME_NEW_SETTING")
    assert config.load_env_file(tmp_path / "missing.env") is False
