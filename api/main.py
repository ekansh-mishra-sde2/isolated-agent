"""HTTP API and demo page for the grounded card-service agent.

    GET  /           the demo page (web/index.html)
    GET  /health     200 once the agent is ready; 503 with the reason when it cannot run
    GET  /customers  the demo customer ids, for the page's picker
    POST /ask        one turn: {"customer_id", "question"} -> verified response + trace summary

The customer id comes from the request body. In the demo it stands in for a signed-in
session; in production it would come from authentication. The LLM never chooses it (D30).

The response carries a trace summary: each span's name, time and status, and each LLM
call's model, prompt version, tokens and latency. Span attributes stay out of it: they hold
internal notes such as "mandatory decline: vulnerable", which the customer must never see.
The full trace goes to the log as one JSON line per turn, for operators.

The public URL spends the Groq key's quota, so /ask is rate limited (per client per minute,
and across all clients per minute and per day) and can require a shared demo token.

Run locally:  uv run uvicorn api.main:app --reload
"""

import hmac
import json
import logging
import math
import os
import random
import threading
import time
from collections.abc import Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from api.ratelimit import SlidingWindowLimiter
from grounded_agent.llm.groq_client import MissingAPIKey
from grounded_agent.orchestration.graph import Deps, build_graph, run_turn
from grounded_agent.schemas import AgentResponse

PAGE = Path(__file__).resolve().parents[1] / "web" / "index.html"
DAY_S = 24 * 3600
TURN_FAILED = (
    "Something went wrong on our side and this question wasn't answered. Please try again."
)

log = logging.getLogger("grounded_agent.api")


@dataclass(frozen=True)
class Runtime:
    """What the app serves with, built once at startup."""

    deps: Deps
    customer_ids: tuple[str, ...]


def _positive_int(environ: Mapping[str, str], name: str, default: int) -> int:
    raw = environ.get(name, "").strip()
    if not raw:
        return default
    value = int(raw)
    if value < 1:
        raise ValueError(f"{name} must be at least 1, got {value}")
    return value


@dataclass(frozen=True)
class ApiSettings:
    """Guards for a public demo. The defaults keep /ask under the Groq key's limits measured in
    the spike (D6): 8,000 tokens a minute per model at about 2,500 tokens a turn, and a daily
    token limit of roughly 200K on the main model."""

    demo_token: str | None = None  # if set, /ask needs it in the X-Demo-Token header
    per_client_per_minute: int = 5
    global_per_minute: int = 6
    global_per_day: int = 150

    @classmethod
    def from_env(cls, environ: Mapping[str, str] = os.environ) -> "ApiSettings":
        defaults = cls()
        return cls(
            demo_token=environ.get("DEMO_TOKEN", "").strip() or None,
            per_client_per_minute=_positive_int(
                environ, "ASK_LIMIT_PER_CLIENT_PER_MINUTE", defaults.per_client_per_minute
            ),
            global_per_minute=_positive_int(
                environ, "ASK_LIMIT_PER_MINUTE", defaults.global_per_minute
            ),
            global_per_day=_positive_int(environ, "ASK_LIMIT_PER_DAY", defaults.global_per_day),
        )


class Quota:
    """All three limits are checked together, and a hit is only counted when every limit
    allows it, so a refused request never uses up another limit."""

    def __init__(self, settings: ApiSettings, clock: Callable[[], float]) -> None:
        self._limits = (
            (SlidingWindowLimiter(settings.per_client_per_minute, 60, clock=clock), None),
            (SlidingWindowLimiter(settings.global_per_minute, 60, clock=clock), "*"),
            (SlidingWindowLimiter(settings.global_per_day, DAY_S, clock=clock), "*"),
        )
        self._lock = threading.Lock()

    def acquire(self, client: str) -> float:
        """0.0 and the hit is counted, or the seconds to wait before trying again."""
        with self._lock:
            keyed = [(limiter, key or client) for limiter, key in self._limits]
            wait = max(limiter.retry_after(key) for limiter, key in keyed)
            if wait > 0:
                return wait
            for limiter, key in keyed:
                limiter.record(key)
            return 0.0


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    customer_id: str = Field(pattern=r"^CUST-\d{4}$")
    question: str = Field(min_length=1, max_length=1000)


class SpanSummary(BaseModel):
    name: str
    latency_s: float
    status: str


class LLMCallSummary(BaseModel):
    task: str
    model: str
    prompt_version: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float


class TraceTotals(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    llm_calls: int
    latency_s: float


class TraceSummary(BaseModel):
    """The trace without span attributes, which hold internal notes."""

    trace_id: str
    spans: list[SpanSummary]
    llm_calls: list[LLMCallSummary]
    totals: TraceTotals


class AskResponse(BaseModel):
    response: AgentResponse
    trace: TraceSummary


def _summary(trace: dict) -> TraceSummary:
    return TraceSummary(
        trace_id=trace["trace_id"],
        spans=[
            SpanSummary(name=s["name"], latency_s=s["latency_s"], status=s["status"])
            for s in trace["spans"]
        ],
        llm_calls=[LLMCallSummary(**call) for call in trace["llm_calls"]],
        totals=TraceTotals(**trace["totals"]),
    )


def _error(status_code: int, detail: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status_code, headers=headers)


def create_app(
    runtime_factory: Callable[[], Runtime],
    *,
    settings: ApiSettings | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> FastAPI:
    """The app. `runtime_factory` runs once at startup; a missing Groq key leaves the app up
    but unavailable, so /health can say why. Settings default to the environment, read after
    the factory has loaded any local .env."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        state = app.state
        try:
            state.runtime = runtime_factory()
            state.unavailable = None
            state.graph = build_graph(state.runtime.deps)
        except MissingAPIKey as exc:
            state.runtime, state.graph, state.unavailable = None, None, str(exc)
            log.error(json.dumps({"event": "startup", "unavailable": str(exc)}))
        state.settings = settings or ApiSettings.from_env()
        state.quota = Quota(state.settings, clock)
        yield

    app = FastAPI(
        title="Grounded card-service agent",
        summary="Card questions answered only from the policy corpus and the account, cited.",
        lifespan=lifespan,
    )

    @app.get("/", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(PAGE, media_type="text/html")

    @app.get("/health")
    def health(request: Request):
        state = request.app.state
        if state.runtime is None:
            return _error(503, state.unavailable)
        deps = state.runtime.deps
        return {
            "status": "ok",
            "as_of": deps.as_of.isoformat(),
            "models": list(getattr(deps.llm, "models", ())),
        }

    @app.get("/customers")
    def customers(request: Request):
        runtime = request.app.state.runtime
        if runtime is None:
            return _error(503, request.app.state.unavailable)
        return {"customer_ids": list(runtime.customer_ids)}

    @app.post("/ask", response_model=AskResponse)
    def ask(
        body: AskRequest,
        request: Request,
        x_demo_token: str | None = Header(default=None),
    ):
        state = request.app.state
        token = state.settings.demo_token
        if token and not hmac.compare_digest((x_demo_token or "").encode(), token.encode()):
            return _error(401, "This demo needs a valid X-Demo-Token header.")
        if state.runtime is None:
            return _error(503, state.unavailable)
        client = request.client.host if request.client else "unknown"
        wait = state.quota.acquire(client)
        if wait > 0:
            seconds = max(1, math.ceil(wait))
            return _error(
                429,
                f"Too many questions just now. Please try again in {seconds} seconds.",
                headers={"Retry-After": str(seconds)},
            )
        try:
            result = run_turn(
                state.runtime.deps,
                customer_id=body.customer_id,
                question=body.question,
                graph=state.graph,
            )
        except Exception:
            log.exception("turn failed for %s", body.customer_id)
            return _error(500, TURN_FAILED)
        trace = result.trace.to_dict()
        response = result.response
        log.info(
            json.dumps(
                {
                    "event": "turn",
                    "trace_id": trace["trace_id"],
                    "customer_id": body.customer_id,
                    "outcome": response.outcome,
                    "queue": response.service_request.queue if response.service_request else None,
                    "trace": trace,
                },
                default=str,
            )
        )
        return AskResponse(response=response, trace=_summary(trace))

    return app


def production_runtime() -> Runtime:
    """The real agent: Groq, the fastembed model, the corpus and the simulated tools. Reads a
    local .env if there is one; on a host the settings and key come from its environment."""
    from grounded_agent import config
    from grounded_agent.llm.groq_client import groq_llm_from_env
    from grounded_agent.retrieval.corpus import load_corpus
    from grounded_agent.retrieval.dense import FastEmbedEmbedder
    from grounded_agent.retrieval.hybrid import build_retriever
    from grounded_agent.tools.account import AccountService
    from grounded_agent.tools.queues import load_queues
    from grounded_agent.tools.service_request import ServiceRequestDesk

    config.load_env_file()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    llm = groq_llm_from_env()  # fails fast on a missing key, before the model loads
    corpus = load_corpus()
    queues = load_queues()
    service = AccountService(rng=random.Random(config.tool_failure_seed()))
    deps = Deps(
        llm=llm,
        corpus=corpus,
        retriever=build_retriever(corpus, FastEmbedEmbedder()),
        queues=queues,
        as_of=config.as_of_date(),
        get_account=service.get_account_state,
        raise_request=ServiceRequestDesk(queues).raise_service_request,
    )
    return Runtime(deps=deps, customer_ids=tuple(service.customer_ids()))


app = create_app(production_runtime)
