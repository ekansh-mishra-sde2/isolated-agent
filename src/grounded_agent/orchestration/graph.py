"""LangGraph orchestration: the lean orchestrator from D1, wired as a StateGraph.

    intake -> account -> retrieve -> plan -> respond -> [act] -> compose

Only intake and respond call the LLM. Every other node is deterministic code, and `act`
runs only when a service request is needed. Dependencies are injected, so tests run the
whole graph with a fake LLM, a fixed retriever and no sleeping.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from grounded_agent.llm.client import LLM
from grounded_agent.observability.tracing import Trace
from grounded_agent.retrieval.corpus import Corpus
from grounded_agent.retrieval.hybrid import RetrievalResult
from grounded_agent.schemas import AgentResponse
from grounded_agent.tools.account import get_account_state
from grounded_agent.tools.queues import Queue
from grounded_agent.tools.service_request import raise_service_request


class Retriever(Protocol):
    def retrieve(self, query: str) -> RetrievalResult: ...


@dataclass(frozen=True)
class Deps:
    llm: LLM
    corpus: Corpus
    retriever: Retriever
    queues: Mapping[str, Queue]
    as_of: date
    get_account: Callable[[str], dict] = get_account_state
    raise_request: Callable[[str, str, str], dict] = raise_service_request
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic


@dataclass(frozen=True)
class TurnResult:
    response: AgentResponse
    trace: Trace


def build_graph(deps: Deps):
    raise NotImplementedError


def run_turn(deps: Deps, *, customer_id: str, question: str) -> TurnResult:
    raise NotImplementedError
