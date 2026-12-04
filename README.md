# Grounded Card-Service Agent

> **Status: work in progress.** Sections marked _TODO_ are filled in as each part is built and tested.
> Nothing here claims a result that has not been run.

A banking card-service agent that answers a customer's question using **only** a governed policy
corpus and that customer's account state (fetched through two fixed tools). Every factual claim
carries a citation, refusal is a designed outcome, and upstream failures produce a designed
customer message rather than an invented answer.

---

## 1. What I built
_TODO: one paragraph, written last._

## 2. What I deliberately did not build, and why
_TODO_

## 3. What I would do next, given another day
_TODO_

## 4. What I would not trust about this submission, and how you would find out
_TODO_

---

## Architecture
_TODO: diagram (Mermaid) — full version in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)._

Lean orchestrator built on a LangGraph `StateGraph`. Only two steps call the LLM; every business
rule and safety check is deterministic code.

| # | Agent / node | Calls LLM? | Responsibility |
|---|---|---|---|
| 1 | Intake | Yes | Intent, scope, injection-in-query flag (structured output) |
| 2 | Account agent | No | `get_account_state` with retry + backoff; designed failure state |
| 3 | Retrieval agent | No | Hybrid BM25 + dense (fastembed) fused with RRF; quarantines non-policy docs |
| 4 | Policy rules | No | Mandatory declines, thin-file caps, fee waiver checks, reason codes |
| 5 | Responder | Yes | Structured answer drafted only from facts + retrieved chunks |
| 6 | Verifier | No | Schema, citation membership, score-leak and safety checks; regenerate once, else refuse |
| 7 | Action agent | No | `raise_service_request` with a validated queue category |

## Execution flow
_TODO_

## Tool design and usage
_TODO: `get_account_state`, `raise_service_request` — contracts in [data/tools.md](data/tools.md)._

## Key design decisions
See [docs/DECISIONS.md](docs/DECISIONS.md). _TODO: summary._

## Trade-offs and limitations
_TODO_

## Evaluation
_TODO: case count, pass rate, failing cases and why — results in `evals/results/`._

## Failure modes (Break)
_TODO — see [docs/BREAK.md](docs/BREAK.md): corpus prompt injection, retrieval miss, tool timeout, contradictory policy._

## Scale
_TODO — see [docs/SCALE.md](docs/SCALE.md)._

---

## Setup and run

Requirements: [uv](https://docs.astral.sh/uv/), Python 3.12 (uv installs it), a Groq API key.

```bash
uv sync
cp .env.example .env   # then set GROQ_API_KEY
uv run pytest          # offline unit tests, no API key needed
```

_TODO: run the API, run evals, Docker, Cloud Run deploy._

## Demo video
_TODO: link_
