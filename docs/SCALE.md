# Scale: caching, cost, streaming, concurrency, a 100× corpus, tenancy

The build is sized for what was supplied: 12 policy documents (17 chunks), one bank, and a demo
Groq key. This page covers what changes at production volume, what I would build, and where it
would go. None of it is built. At this size it would be code nobody can load-test, and the brief
rewards a reasoned omission over machinery nobody needed.

## The numbers this builds on (measured)

| What | Value | Source |
|---|---|---|
| Tokens, two-call turn (intake + responder) | about 2,200: about 1,750 in, 500 out | D6 spike; README run table |
| Tokens per eval case, all 35 cases | about 2,000 on average | run 8: 69,499 tokens |
| Latency per turn | 2.3 s median on gpt-oss-120b; 1.9 s mostly on gpt-oss-20b | runs 5 and 8 |
| Reasoning share of output tokens | about 80% | D6 |
| Rate limits on this key | 8,000 tokens a minute and 1,000 requests a day, per model | D6 |
| Embedding 17 chunks, or 1,700 (100×) | 0.25 s, or 25 s, on one laptop CPU; 2.6 MB of vectors | measured for this page |
| Dense search over 1,700 chunks | 0.02 ms (brute-force cosine) | measured for this page |

## Cost per conversation

Groq on-demand prices per million tokens (console.groq.com model pages, 7 Dec 2026):
gpt-oss-120b $0.33 in, $0.71 out, $0.17 cached in; gpt-oss-20b $0.17 in, $0.36 out, $0.09
cached in.

| Turn | gpt-oss-120b | gpt-oss-20b |
|---|---|---|
| Two LLM calls (1,750 in, 500 out) | $0.0009 | $0.0005 |
| Routing only (intake, then a reply built in code; about 700 tokens) | $0.0003 | $0.0001 |
| One regeneration (one more responder call) | +$0.0006 | +$0.0003 |

- **A four-turn conversation costs about $0.004** on the primary model, and about $0.006 if every
  turn is regenerated once. That is roughly $4,000 per million conversations in model tokens.
- **Not in that figure:** embeddings (local, CPU only), hosting, logging, and the people who work
  the raised requests. Human handling costs far more than the model.
- **Levers, in order:**
  1. **Don't call the model when code decides.** Already done: routing-only intents skip the
     responder (D24), and rule facts answer when the model can't (D21).
  2. **Reasoning effort.** About 80% of output tokens are reasoning. Lowering it for intake, a
     classification, is the largest single saving. It must be re-measured on the eval set first,
     because intake failures caused EV-107 (D35).
  3. **Cached input.** The fixed system prompts are about 850 tokens a turn. At the cached rate
     that saves about 15% of a turn. Groq lists a cached price; I have not measured whether these
     calls hit the cache. Keeping the fixed prompt first and byte-identical gives it the chance.
  4. **gpt-oss-20b for cheap turns** (half the price), only while the eval gate passes on it. In
     run 8 it failed intake JSON on two questions (D35).

## Caching

| Cache | Keyed by | Why it is safe |
|---|---|---|
| Chunk embeddings and the BM25 index | corpus version and embedding model | Built once per version, not at every start (see "A 100× corpus") |
| Query embeddings | normalised question text | Holds no customer data |
| Retrieval hits | tenant, corpus version, normalised question | Policy text only, no customer data |
| The fixed prompt prefix | the provider | See cost lever 3 |

Never cached:
- **Account state.** A stale balance or dispute flag is a wrong answer. A cache would also hide the
  account tool's timeouts, which the design reports to the customer (D22).
- **The final reply.** It depends on the customer's account and the date ("6 months since the last
  increase"), so two customers asking the same words can get different, correct answers.
- **Anything keyed by question text alone across customers.**

Any policy change bumps the corpus version, which expires every cache keyed on it.

## Streaming

Token-by-token streaming is deliberately not offered. The verifier (D20) checks the whole draft
(figures, citations, claims, reason codes) before the customer sees any of it, and a failed check
can replace the whole reply (D21). Streaming raw tokens would show unverified text, which is what
the design exists to prevent. What I would stream instead:
1. **Progress events** over server-sent events as each graph node finishes ("Checking your
   account…", "Looking up our policy…"). At a 2.3 s median this fixes perceived latency with no
   risk. It goes in the API layer and is the first thing I would add.
2. **Verified statements one at a time**, later. Each statement is verified and released as the
   responder finishes it. Reply-level checks (reason codes, rule-fact key points, D32) can only run
   at the end, so this is safe only where code has already decided the outcome.

## Concurrency

The limit is model capacity, not CPU. At about 2,200 tokens a turn, **each sustained turn per
second needs about 134,000 tokens a minute.** This key allows 8,000 per model, about three turns a
minute, which is enough for a demo. Production needs a paid or dedicated tier, or self-hosting:
gpt-oss is open-weight, which a regulated bank may prefer for data residency. What I would change:
- **Async end to end.** LangGraph and the Groq SDK both have async forms, and a turn spends most of
  its 2 s waiting on the network.
- **One token budget across instances.** The eval runner paces itself in process (`TokenPacer`).
  Production needs a shared token bucket per model, for example in Redis, with per-tenant quotas.
- **Jittered retries and a circuit breaker** per model and per tool. D22 notes that the fixed
  backoff would synchronise retries at scale.
- **An idempotency key on `raise_service_request`** (the trace id), so a retried call cannot create
  a duplicate. Today it is never retried for that reason (D23).
- **Overload degrades by design, on paths already built and tested.** When no budget is left,
  rule-decided turns answer from the rule facts without the model, and open questions get the safe
  refusal plus a GENERAL request (D21, the "LLM down" path).
- **Per-instance CPU work is light.** Query embedding and search take milliseconds, so instance
  concurrency on Cloud Run (D5) can stay high.

## A 100× corpus

At 1,200 documents (about 1,700 chunks), size is not the problem: the vectors take 2.6 MB and a
brute-force search takes 0.02 ms. What breaks instead:
- **Cold start.** Embedding 1,700 chunks took 25 s, and today it happens at every process start.
  Fix: build the index offline when a document changes (parse the header, run the governance and
  injection checks, chunk, embed), publish it as an immutable version, and load it by version id.
- **Retrieval precision.** With only 17 chunks, the right section already ranks 3rd of 4 for EV-007
  and EV-011 (D13). Near-duplicates across products and versions will push it out. Fix: metadata
  filters before ranking (product, document type, status, effective date), a cross-encoder
  reranker over the top 20–50, and many more labelled questions in
  `tests/integration/test_retrieval_quality.py`.
- **Long sections.** One chunk per `##` section (D12) suits 1 KB documents. Long sections need
  splitting, with the heading carried into each piece.
- **Precedence between documents.** The CRD-011 vs CRD-001 contradiction is handled by one
  hand-written rule, which will not scale. Documents need a `supersedes` field, enforced at
  retrieval like the draft quarantine (D11), plus an ingestion check that flags new contradictions
  to a policy owner.
- **The embedder.** bge-small runs locally and suits 12 documents (D4). A stronger model may be
  needed. Switching re-embeds everything, so the model name is part of the index version.
- **A vector database** becomes worth it for incremental updates, filters and tenancy, not speed.

## Tenancy

- **The tenant comes from the authenticated session**, like the customer id. It never comes from
  the question or from model output.
- **Filter before ranking, not after.** Each tenant's chunks are searched on their own. Filtering a
  shared top 4 afterwards would return empty results and leak ranking signals.
- **A separate index per tenant by default.** It gives the strongest isolation, simple deletion and
  per-tenant data residency. A shared base policy set can be searched alongside, with the tenant's
  own policy taking precedence through the same `supersedes` field.
- **Routing per tenant.** Queues are already parsed from POL-SVC-006 by intent label, not
  hard-coded (D9), so each tenant's own routing policy gives its own queues and SLAs.
- **Caches, token budgets and traces carry the tenant id.** Cost per tenant then comes straight from
  the token counts already in every trace.
- **A cross-tenant leak test,** like the evals' never-cite check: a question asked in tenant A must
  never retrieve or cite a tenant B document.

## What I would build first

1. The offline, versioned index with `supersedes` metadata. It fixes cold start and the
   contradiction problem together.
2. Tenant filtering in retrieval, the tenant on the trace, and the cross-tenant leak test.
3. The shared token budget, jittered retries, circuit breakers and the overload path.
4. Progress streaming in the API.
