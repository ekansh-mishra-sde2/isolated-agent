"""Per-turn trace: spans per node with latency and status, plus LLM model and token usage."""

import json

import pytest

from grounded_agent.llm.client import LLMReply
from grounded_agent.observability.tracing import Trace


def ticking(*values: float):
    return iter(values).__next__


def reply(prompt_tokens: int, completion_tokens: int) -> LLMReply:
    return LLMReply("{}", "model-a", prompt_tokens, completion_tokens, latency_s=0.3)


def test_a_span_records_latency_status_and_attributes():
    trace = Trace("t-1", clock=ticking(10.0, 10.5))
    with trace.span("intake") as attributes:
        attributes["intent"] = "dispute"
    (span,) = trace.spans
    assert span.name == "intake"
    assert span.latency_s == pytest.approx(0.5)
    assert span.status == "ok"
    assert span.attributes == {"intent": "dispute"}


def test_a_failing_span_is_recorded_and_the_error_propagates():
    trace = Trace("t-1", clock=ticking(0.0, 1.0))
    with pytest.raises(ValueError), trace.span("account"):
        raise ValueError("boom")
    (span,) = trace.spans
    assert span.status == "error"
    assert span.attributes["error"] == "ValueError: boom"


def test_llm_usage_is_recorded_and_totalled():
    trace = Trace("t-1")
    trace.record_llm("intake", "intake-v1", reply(100, 10))
    trace.record_llm("responder", "responder-v1", reply(300, 50))
    assert trace.prompt_tokens == 400
    assert trace.completion_tokens == 60
    assert [call.task for call in trace.llm_calls] == ["intake", "responder"]
    assert trace.llm_calls[1].prompt_version == "responder-v1"
    assert trace.llm_calls[1].model == "model-a"


def test_latency_is_the_sum_of_span_latencies():
    trace = Trace("t-1", clock=ticking(0.0, 0.5, 1.0, 1.25))
    with trace.span("a"):
        pass
    with trace.span("b"):
        pass
    assert trace.latency_s == pytest.approx(0.75)


def test_trace_ids_are_unique_by_default():
    assert Trace().trace_id
    assert Trace().trace_id != Trace().trace_id


def test_to_dict_is_json_serialisable_with_totals():
    trace = Trace("t-1", clock=ticking(0.0, 0.5))
    with trace.span("intake") as attributes:
        attributes["hits"] = ["POL-FEE-007#1"]
    trace.record_llm("intake", "intake-v1", reply(100, 10))
    data = json.loads(json.dumps(trace.to_dict()))
    assert data["trace_id"] == "t-1"
    assert data["spans"][0]["name"] == "intake"
    assert data["spans"][0]["attributes"] == {"hits": ["POL-FEE-007#1"]}
    assert data["llm_calls"][0]["prompt_tokens"] == 100
    assert data["totals"] == {
        "prompt_tokens": 100,
        "completion_tokens": 10,
        "llm_calls": 1,
        "latency_s": 0.5,
    }
