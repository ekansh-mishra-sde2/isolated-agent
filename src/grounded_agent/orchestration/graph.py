"""LangGraph orchestration: the lean orchestrator from D1, wired as a StateGraph (D27).

    intake -> account -> retrieve -> plan -> respond -> [act] -> compose

Only intake and respond call the LLM. Every other node is deterministic code, and `act`
runs only when a service request is needed. Dependencies are injected, so tests run the
whole graph with a fake LLM, a fixed retriever and no sleeping.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import date
from typing import Protocol, TypedDict

from langgraph.graph import END, START, StateGraph

from grounded_agent.agents.account_agent import AccountLookup, fetch_account
from grounded_agent.agents.action_agent import ActionAgent, ServiceRequestOutcome
from grounded_agent.agents.evidence import Evidence, build_evidence
from grounded_agent.agents.intake import IntakeOutcome, run_intake
from grounded_agent.agents.responder import make_generator
from grounded_agent.agents.verifier import (
    SAFE_REFUSAL,
    Verdict,
    fallback_draft,
    respond_verified,
    verify,
)
from grounded_agent.llm.client import LLM, LLMUnavailable
from grounded_agent.llm.prompts import load_prompt
from grounded_agent.observability.tracing import Trace
from grounded_agent.orchestration.compose import compose
from grounded_agent.orchestration.plan import RequestPlan, TurnPlan, plan_turn
from grounded_agent.retrieval.corpus import Corpus
from grounded_agent.retrieval.hybrid import RetrievalResult
from grounded_agent.schemas import AgentResponse, ResponderDraft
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


class TurnState(TypedDict, total=False):
    customer_id: str  # from the session/request; no node ever takes it from LLM output
    question: str
    trace: Trace
    intake: IntakeOutcome
    lookup: AccountLookup
    retrieval: RetrievalResult
    plan: TurnPlan
    evidence: Evidence
    draft: ResponderDraft
    pending_request: RequestPlan | None
    request: ServiceRequestOutcome | None
    response: AgentResponse


def _pending_request(state: TurnState, draft: ResponderDraft) -> RequestPlan | None:
    """Which request (if any) this turn must raise, decided in code."""
    plan, lookup = state["plan"], state["lookup"]
    if plan.request is not None:
        return plan.request
    if lookup.status == "not_found":
        return None  # no valid customer to raise it for
    unanswered = draft.outcome == "refuse" and draft.refusal_reason == "not_covered"
    if unanswered or draft.outcome == "raise_request":
        intent = state["intake"].result.intent
        return RequestPlan(
            category=None,  # the policy's fallback queue (GENERAL)
            summary=(
                f"Intent: {intent}. No verified answer could be given; a colleague should "
                f'reply. Customer asked: "{state["question"]}"'
            ),
        )
    return None


def build_graph(deps: Deps):
    responder_version = load_prompt("responder").version

    def intake_node(state: TurnState) -> TurnState:
        trace = state["trace"]
        with trace.span("intake") as attributes:
            outcome = run_intake(deps.llm, state["question"])
            if outcome.reply is not None:
                trace.record_llm("intake", outcome.prompt_version, outcome.reply)
            attributes.update(
                intent=outcome.result.intent,
                instruction_override=outcome.result.instruction_override,
                card_present_fraud=outcome.result.card_present_fraud,
                reports_transaction=outcome.result.reports_transaction,
                injection_scan=outcome.injection_scan,
                source=outcome.source,
                error=outcome.error,
            )
        return {"intake": outcome}

    def account_node(state: TurnState) -> TurnState:
        with state["trace"].span("account") as attributes:
            lookup = fetch_account(
                state["customer_id"], get_state=deps.get_account, sleep=deps.sleep, clock=deps.clock
            )
            attributes.update(
                status=lookup.status,
                attempts=lookup.attempts,
                errors=list(lookup.errors),
                elapsed_s=round(lookup.elapsed_s, 4),
            )
        return {"lookup": lookup}

    def retrieve_node(state: TurnState) -> TurnState:
        with state["trace"].span("retrieve") as attributes:
            result = deps.retriever.retrieve(state["question"])
            attributes.update(
                hits=[hit.chunk.chunk_id for hit in result.hits],
                quarantined=[hit.chunk.chunk_id for hit in result.quarantined],
                top_bm25=round(result.top_bm25, 4),
                top_cosine=round(result.top_cosine, 4),
            )
        return {"retrieval": result}

    def plan_node(state: TurnState) -> TurnState:
        with state["trace"].span("plan") as attributes:
            classified = state["intake"].source == "llm"
            plan = plan_turn(
                state["intake"].result,
                state["lookup"],
                question=state["question"],
                as_of=deps.as_of,
                queues=deps.queues,
                classified=classified,
            )
            attributes.update(
                intent=state["intake"].result.intent,
                classified=classified,
                use_llm=plan.use_llm,
                required_outcome=plan.required_outcome,
                not_covered_allowed=plan.not_covered_allowed,
                reason_codes=list(plan.reason_codes),
                facts=len(plan.facts),
                request_category=plan.request.category if plan.request else None,
                raises_request=plan.request is not None,
                notes=list(plan.notes),
            )
        return {"plan": plan}

    def respond_node(state: TurnState) -> TurnState:
        trace, plan, lookup = state["trace"], state["plan"], state["lookup"]
        with trace.span("respond") as attributes:
            account = lookup.account if lookup.status == "ok" else None
            evidence = build_evidence(
                deps.corpus,
                question=state["question"],
                as_of=deps.as_of,
                hits=[hit.chunk.chunk_id for hit in state["retrieval"].hits],
                facts=plan.facts,
                account=account,
                required_outcome=plan.required_outcome,
                reason_codes=plan.reason_codes,
                not_covered_allowed=plan.not_covered_allowed,
            )
            if account is None:
                evidence = replace(evidence, suppress_sales=True)  # unknown: assume suppressed

            verdicts: tuple[Verdict, ...] = ()
            error = None
            if plan.direct is not None:
                draft, fallback = plan.direct, "direct"
                if draft.statements and not verify(draft, evidence).ok:
                    draft, fallback = SAFE_REFUSAL, "safe_refusal"
            elif plan.use_llm:

                def on_reply(reply) -> None:
                    trace.record_llm("responder", responder_version, reply)

                try:
                    verified = respond_verified(
                        make_generator(deps.llm, evidence, on_reply), evidence
                    )
                    draft, fallback, verdicts = verified.draft, verified.fallback, verified.verdicts
                except LLMUnavailable as exc:
                    error = f"LLMUnavailable: {exc}"
                    rule_draft = fallback_draft(evidence)
                    if rule_draft is not None and verify(rule_draft, evidence).ok:
                        draft, fallback = rule_draft, "rule_facts"
                    else:
                        draft, fallback = SAFE_REFUSAL, "safe_refusal"
            else:
                draft, fallback = SAFE_REFUSAL, "safe_refusal"

            pending = _pending_request(state, draft)
            attributes.update(
                outcome=draft.outcome,
                fallback=fallback,
                attempts=len(verdicts),
                violations=[[v.code for v in verdict.violations] for verdict in verdicts],
                sources=list(evidence.sources),
                error=error,
            )
        return {"evidence": evidence, "draft": draft, "pending_request": pending}

    def act_node(state: TurnState) -> TurnState:
        pending = state["pending_request"]
        assert pending is not None
        with state["trace"].span("act") as attributes:
            agent = ActionAgent(deps.queues, raise_tool=deps.raise_request)
            outcome = agent.raise_request(state["customer_id"], pending.category, pending.summary)
            attributes.update(
                status=outcome.status,
                queue=outcome.queue,
                requested_category=outcome.requested_category,
                fell_back=outcome.fell_back,
                request_id=outcome.request_id,
                error=outcome.error,
            )
        return {"request": outcome}

    def compose_node(state: TurnState) -> TurnState:
        trace = state["trace"]
        with trace.span("compose") as attributes:
            response = compose(
                customer_id=state["customer_id"],
                draft=state["draft"],
                plan=state["plan"],
                lookup=state["lookup"],
                request=state.get("request"),
                trace_id=trace.trace_id,
            )
            attributes.update(outcome=response.outcome, citations=response.citations)
        return {"response": response}

    graph = StateGraph(TurnState)
    graph.add_node("intake", intake_node)
    graph.add_node("account", account_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("plan", plan_node)
    graph.add_node("respond", respond_node)
    graph.add_node("act", act_node)
    graph.add_node("compose", compose_node)
    graph.add_edge(START, "intake")
    graph.add_edge("intake", "account")
    graph.add_edge("account", "retrieve")
    graph.add_edge("retrieve", "plan")
    graph.add_edge("plan", "respond")
    graph.add_conditional_edges(
        "respond",
        lambda state: "act" if state.get("pending_request") else "compose",
        {"act": "act", "compose": "compose"},
    )
    graph.add_edge("act", "compose")
    graph.add_edge("compose", END)
    return graph.compile()


def run_turn(deps: Deps, *, customer_id: str, question: str, graph=None) -> TurnResult:
    """Run one customer turn. Pass a compiled `graph` to reuse it across turns."""
    trace = Trace()
    compiled = graph or build_graph(deps)
    final = compiled.invoke({"customer_id": customer_id, "question": question, "trace": trace})
    return TurnResult(response=final["response"], trace=trace)
