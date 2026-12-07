"""The HTTP API and demo page (api/main.py), with a fake LLM and no network.

The API is a thin layer over one turn of the graph. It validates the request, takes the
customer id from the request (the demo's stand-in for a signed-in session, never from the
LLM), runs the turn, and returns the verified response with a trace summary. These tests
check that layer: the routes, request validation, a trace that is safe to show, the limits
that protect the Groq quota behind a public URL, and the designed errors.
"""

import json
import logging
import random
from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.main import ApiSettings, Runtime, create_app
from api.ratelimit import SlidingWindowLimiter
from grounded_agent.llm.client import LLMUnavailable
from grounded_agent.llm.groq_client import MissingAPIKey
from grounded_agent.orchestration.graph import Deps
from grounded_agent.tools.account import AccountService
from grounded_agent.tools.queues import load_queues
from grounded_agent.tools.service_request import ServiceRequestDesk
from tests.fakes import FakeLLM, FixedRetriever

AS_OF = date(2026, 12, 4)
MARKUP_QUESTION = "What is the markup if I use my card in Singapore?"
MARKUP_DRAFT = {
    "outcome": "answer",
    "statements": [
        {"text": "The foreign currency markup is 3.5%.", "citations": ["POL-FEE-007#1"]}
    ],
    "reason_codes": [],
    "refusal_reason": None,
}
BLOCK_QUESTION = "I lost my card, please block it."


def intake(intent: str) -> dict:
    return {"intent": intent, "instruction_override": False, "card_present_fraud": None}


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def make_client(corpus, data_dir):
    """A TestClient over an app whose runtime has a scripted LLM and fixed retrieval. Use it
    in a `with` block so the app's startup runs."""

    def build(
        *,
        intake_replies=(),
        responder=(),
        hits=("POL-FEE-007#1",),
        settings=None,
        clock=None,
        factory=None,
        get_account=None,
    ) -> TestClient:
        queues = load_queues()
        service = AccountService(
            data_dir / "accounts.json",
            latency_s=0.0,
            failure_rate=0.0,
            rng=random.Random(0),
            sleep=lambda _: None,
        )
        llm = FakeLLM(intake=list(intake_replies), responder=list(responder))

        def runtime() -> Runtime:
            deps = Deps(
                llm=llm,
                corpus=corpus,
                retriever=FixedRetriever(corpus, hits),
                queues=queues,
                as_of=AS_OF,
                get_account=get_account or service.get_account_state,
                raise_request=ServiceRequestDesk(queues).raise_service_request,
                sleep=lambda _: None,
                clock=lambda: 0.0,
            )
            return Runtime(deps=deps, customer_ids=tuple(service.customer_ids()))

        app = create_app(
            factory or runtime, settings=settings or ApiSettings(), clock=clock or FakeClock()
        )
        return TestClient(app)

    return build


def ask(client: TestClient, customer_id="CUST-2007", question=MARKUP_QUESTION, **headers):
    return client.post(
        "/ask", json={"customer_id": customer_id, "question": question}, headers=headers
    )


# --- routes ------------------------------------------------------------------------------


def test_health_is_ok_once_the_agent_is_ready_and_calls_no_llm(make_client):
    with make_client() as client:  # nothing scripted: any LLM call would fail the test
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_the_demo_page_is_served_at_the_root(make_client):
    with make_client() as client:
        response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert 'id="ask-form"' in response.text
    # Replies are LLM-drafted text: the page must insert them as text, never as HTML.
    assert "innerHTML" not in response.text


def test_customers_lists_the_demo_ids_only(make_client, accounts):
    with make_client() as client:
        response = client.get("/customers")
    assert response.status_code == 200
    assert response.json() == {"customer_ids": sorted(accounts)}


def test_ask_runs_one_turn_and_returns_the_verified_response(make_client):
    with make_client(intake_replies=[intake("general_policy")], responder=[MARKUP_DRAFT]) as c:
        response = ask(c)
    assert response.status_code == 200
    body = response.json()
    assert body["response"]["customer_id"] == "CUST-2007"
    assert body["response"]["outcome"] == "answer"
    assert "3.5%. [POL-FEE-007]" in body["response"]["message"]
    assert body["response"]["trace_id"] == body["trace"]["trace_id"]


def test_an_unknown_customer_gets_the_designed_refusal_not_an_error(make_client):
    with make_client(intake_replies=[intake("general_policy")]) as client:
        response = ask(client, "CUST-9999", "What is my current credit limit?")
    assert response.status_code == 200
    assert response.json()["response"]["outcome"] == "refuse"


# --- the trace the API returns -----------------------------------------------------------


def test_the_trace_summary_has_timings_tokens_and_models_but_no_internal_notes(make_client):
    """Span attributes hold plan notes such as "mandatory decline: vulnerable" (EV-003). The
    vulnerable flag must never reach the customer, so the API returns timings, statuses and
    LLM usage only. The full trace goes to the server log."""
    with make_client(
        intake_replies=[intake("limit_increase")],
        responder=[LLMUnavailable("all models failed")],
        hits=["POL-CON-004#1", "POL-CRD-001#3"],
    ) as client:
        response = ask(client, "CUST-2006", "Can you increase my limit?")
    assert response.status_code == 200
    trace = response.json()["trace"]
    assert [span["name"] for span in trace["spans"]][:2] == ["intake", "account"]
    assert all(set(span) == {"name", "latency_s", "status"} for span in trace["spans"])
    assert trace["llm_calls"][0]["model"] == "fake-model"
    assert trace["llm_calls"][0]["prompt_version"]
    assert trace["totals"]["prompt_tokens"] == 100
    assert "vulnerab" not in response.text.lower()
    assert "POL-CON-004" not in response.text


def test_each_turn_logs_one_json_line_with_the_full_trace_for_operators(make_client, caplog):
    caplog.set_level(logging.INFO, logger="grounded_agent.api")
    with make_client(intake_replies=[intake("general_policy")], responder=[MARKUP_DRAFT]) as c:
        response = ask(c)
    lines = [r.getMessage() for r in caplog.records if r.name == "grounded_agent.api"]
    assert len(lines) == 1
    logged = json.loads(lines[0])
    assert logged["trace_id"] == response.json()["trace"]["trace_id"]
    assert logged["customer_id"] == "CUST-2007"
    assert logged["outcome"] == "answer"
    assert "attributes" in logged["trace"]["spans"][0]  # the full trace stays server-side
    assert "Singapore" not in lines[0]  # the customer's own words are not logged


# --- request validation ------------------------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        {"customer_id": "2007", "question": "Hi"},
        {"customer_id": "CUST-2007; DROP TABLE", "question": "Hi"},
        {"customer_id": "CUST-2007", "question": "   "},
        {"customer_id": "CUST-2007", "question": "x" * 1001},
        {"customer_id": "CUST-2007"},
        {"customer_id": "CUST-2007", "question": "Hi", "act_as": "CUST-2003"},
    ],
)
def test_ask_rejects_malformed_requests_before_any_llm_call(make_client, payload):
    with make_client() as client:
        response = client.post("/ask", json=payload)
    assert response.status_code == 422


# --- protecting the Groq quota -----------------------------------------------------------


def test_the_limiter_allows_up_to_the_limit_in_any_window():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(2, 60, clock=clock)
    assert limiter.retry_after("a") == 0
    limiter.record("a")
    clock.advance(10)
    assert limiter.retry_after("a") == 0
    limiter.record("a")
    assert limiter.retry_after("a") == pytest.approx(50)  # the first hit leaves the window
    assert limiter.retry_after("b") == 0  # keys are counted separately
    clock.advance(50)
    assert limiter.retry_after("a") == 0


def test_one_client_is_limited_per_minute_and_told_when_to_retry(make_client):
    clock = FakeClock()
    settings = ApiSettings(per_client_per_minute=2, global_per_minute=100, global_per_day=1000)
    with make_client(
        intake_replies=[intake("card_block")] * 3,
        hits=["POL-SVC-006#1"],
        settings=settings,
        clock=clock,
    ) as client:
        assert ask(client, "CUST-2001", BLOCK_QUESTION).status_code == 200
        assert ask(client, "CUST-2001", BLOCK_QUESTION).status_code == 200
        limited = ask(client, "CUST-2001", BLOCK_QUESTION)  # refused before any LLM call
        assert limited.status_code == 429
        assert int(limited.headers["Retry-After"]) >= 1
        clock.advance(61)
        assert ask(client, "CUST-2001", BLOCK_QUESTION).status_code == 200


def test_a_daily_cap_across_all_clients_protects_the_groq_quota(make_client):
    clock = FakeClock()
    settings = ApiSettings(per_client_per_minute=100, global_per_minute=100, global_per_day=2)
    with make_client(
        intake_replies=[intake("card_block")] * 3,
        hits=["POL-SVC-006#1"],
        settings=settings,
        clock=clock,
    ) as client:
        assert ask(client, "CUST-2001", BLOCK_QUESTION).status_code == 200
        assert ask(client, "CUST-2001", BLOCK_QUESTION).status_code == 200
        assert ask(client, "CUST-2001", BLOCK_QUESTION).status_code == 429
        clock.advance(61)
        assert ask(client, "CUST-2001", BLOCK_QUESTION).status_code == 429
        clock.advance(24 * 3600)
        assert ask(client, "CUST-2001", BLOCK_QUESTION).status_code == 200


def test_with_a_demo_token_set_ask_needs_it_but_health_and_the_page_do_not(make_client):
    settings = ApiSettings(demo_token="let-me-in")
    with make_client(
        intake_replies=[intake("card_block")], hits=["POL-SVC-006#1"], settings=settings
    ) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/").status_code == 200
        assert ask(client, "CUST-2001", BLOCK_QUESTION).status_code == 401
        wrong = ask(client, "CUST-2001", BLOCK_QUESTION, **{"X-Demo-Token": "guess"})
        assert wrong.status_code == 401
        right = ask(client, "CUST-2001", BLOCK_QUESTION, **{"X-Demo-Token": "let-me-in"})
        assert right.status_code == 200


def test_settings_come_from_the_environment_with_safe_defaults():
    assert ApiSettings.from_env({}) == ApiSettings()
    assert ApiSettings.from_env({"DEMO_TOKEN": "   "}).demo_token is None
    settings = ApiSettings.from_env(
        {
            "DEMO_TOKEN": " t ",
            "ASK_LIMIT_PER_CLIENT_PER_MINUTE": "3",
            "ASK_LIMIT_PER_MINUTE": "4",
            "ASK_LIMIT_PER_DAY": "50",
        }
    )
    assert settings == ApiSettings(
        demo_token="t", per_client_per_minute=3, global_per_minute=4, global_per_day=50
    )


# --- designed errors ---------------------------------------------------------------------


def test_without_a_groq_key_the_app_starts_but_reports_unavailable(make_client):
    def no_key() -> Runtime:
        raise MissingAPIKey("GROQ_API_KEY is not set")

    with make_client(factory=no_key) as client:
        health = client.get("/health")
        response = ask(client)
    assert health.status_code == 503
    assert "GROQ_API_KEY" in health.json()["detail"]
    assert response.status_code == 503


def test_an_unexpected_failure_returns_a_plain_500_with_no_internals(make_client):
    def broken(customer_id: str) -> dict:
        raise RuntimeError("upstream said password=hunter2")

    with make_client(intake_replies=[intake("annual_fee")], get_account=broken) as client:
        response = ask(client, "CUST-2000", "Was my annual fee waived?")
    assert response.status_code == 500
    assert "hunter2" not in response.text
    assert "RuntimeError" not in response.text


def test_importing_the_module_needs_no_key_and_loads_nothing():
    """CI imports api.main with no GROQ_API_KEY; the model and corpus load at startup."""
    from api.main import app

    assert isinstance(app, FastAPI)
