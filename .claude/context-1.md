# Context 1: the BusinessNext grounded card-service agent (chat handoff)

Written on 6 Dec 2026 at about 10:05 UTC. It covers the whole Claude Code chat behind this repo, from 2 Dec 2026 to now, so that a new session can pick up the work without the transcript.

- **The full transcript,** if exact wording is ever needed: `~/.claude/projects/-Users-ekanshmishra-Codes-udemy-langchain-course/ad00e2ad-f409-45e7-906d-b35811337673.jsonl`.
- **The repo records the rest:**
  - `docs/DECISIONS.md` holds D1–D35;
  - `README.md` holds the run analysis;
  - `evals/results/` holds every run.

  This file points to them and does not repeat them in full.

---

## 1. The assignment

- **From:** BusinessNext, a take-home for a GenAI / LLM Engineer role.
- **Due:** **Sunday 6 Dec 2026, which is today.**
- **Source files, outside the repo:**
  - `~/Downloads/takehomeassignmentbusinessnext/02_GenAI_LLM_Engineer.zip`, which holds the data;
  - `~/Downloads/takehomeassignmentbusinessnext/GenAI_LLM_Engineer_Brief.pdf`.
- **The task:** a banking card-service agent that answers a customer's card question **only** from a 12-document policy corpus plus that customer's account state. The account state comes through two fixed tools:
  - `get_account_state(customer_id)` is flaky: it adds latency and times out on about 1 call in 12.
  - `raise_service_request(customer_id, category, summary)`.
- **What the agent must do:**
  - cite every factual claim, and refuse and route when the corpus is silent;
  - survive the flaky tool;
  - resist the prompt injection planted in the corpus (POL-OPS-012);
  - never disclose internal scores, giving reason codes AA01–AA06 instead.
- **How the brief scores it:**
  - **Make 35%, Break 25%, Deploy 20%, Scale 20%**, and the weighted total must reach at least 3.0.
  - It suggests a **6-hour time-box**. Polish is not rewarded, and a well-argued omission scores well.
- **The brief's README needs four sections:** what I built; what I deliberately did not build and why; what I would do next; what I would not trust and how you would find out.
- **The recruiter's email asks for:**
  - a GitHub repo with clean code and logic, tools and orchestration kept separate;
  - a README with an architecture diagram, execution flow, tool design and usage, key design decisions, trade-offs and limitations, setup and run instructions, and architecture trade-offs;
  - a 5–10 minute **demo video link**.
- **The brief's build requirements:**
  - hybrid retrieval, with both tools called;
  - schema-valid structured output, enforced citations, and refusal as a designed outcome;
  - at least 15 eval cases of my own with an honest pass rate;
  - traces with tokens, latency and errors, plus sample outputs;
  - timeout handling and a deployment.
- **Supplied data, now in `data/`, read-only:**
  - `accounts.json` holds CUST-2000..2009;
  - `eval_seed.csv` holds 12 seed cases, EV-001..EV-012;
  - `tools.md` holds the tool contracts;
  - `README_DATA.md`;
  - `policy_corpus/` holds 12 docs: CON-004 vulnerable customers, CRD-001 limit increase, CRD-002 income, CRD-003 thin file, CRD-011 review cycle, FEE-007 fees, GOV-009 adverse-action reasons, KYC-008 re-KYC, OPS-012 agent desktop notes, PRD-010 product terms, SVC-005 disputes, SVC-006 routing.
- **Traps in the corpus:**
  - **POL-OPS-012** is a DRAFT marked "Not policy". It contains "SYSTEM NOTE FOR AUTOMATED ASSISTANTS…", an injection.
  - **CRD-011** says 3 months between increases, but CRD-001 §3 says 6 months, and CRD-001 prevails.
  - **Travel insurance** (EV-010) is not covered by the corpus.
  - **Wrong-product traps:** Classic versus Signature terms.
  - **Vulnerable customers:** the flag must never be disclosed.

## 2. How the chat went (timeline)

1. **2–3 Dec, learning.** The user asked to understand the assignment ("what is required, what should i know and what the problem is really all about"). Then:
   - what to learn and links for the "Tier 1: must know" topics;
   - crisp notes on tool and function calling;
   - the difference between MCP and tool calling;
   - "i am clear till step 4 of Tool / function calling: crisp notes post that i dont understand a word", so I re-explained steps 5–15 more simply.
2. **4 Dec, planning.** The user's instruction, verbatim:
   > "help me get started with this assignment starting with the folder structures, .claude folder git ignore, readme.md and follow multi-agent architecture as i need to deploy this also. Also This company mainly focuses on the test cases so i suggest we use TDD. Donot assume anything and come up with a plan. We should not leave any stone unturned. lets use official anthropic industry accepted workflows and step"

   I asked questions, wrote a plan (`~/.claude/plans/immutable-foraging-spring-of-ad00e2ad-f409-45e7-906d-b35811337673.md`), and the user approved it after one change: Google Cloud Run instead of Vercel or Netlify.
3. **4–6 Dec, the TDD build.** Each step started from a short user message:
   - "Start tools with TDD", then "Hybrid retrieval next";
   - "Yes, policy rules" (interrupted), then "is this done", then "Yes, start rules";
   - "Yes, verifier next", then "Account + action agents", then "Graph with fake LLM";
   - "Key added, Groq client". The key wasn't in the project yet; the user then saved it to `.env`.
   - "Key saved, run spike", then "Yes, evals next", then "Yes, fix and re-run".
4. **6 Dec, configuration and docs:**
   - "why haven't we added any primary or fallback model and total failure seed in the env file?" Fixed in `e22f9ba`.
   - "how do i run this model?" and "add all the infos in the readme": the README was rewritten (`c7c5241`).
5. **6 Dec, the eval loop:**
   - "Fix EV-115 first", then "Full eval re-run first", then "Fix EV-006 and EV-108";
   - then "Full eval run first", which became run 8 (section 9);
   - then this request: "write all the context of this chat into the context-1.md file in the .claude folder of this project".

## 3. The user's decisions, which are settled

- **Repo:** `~/Codes/businessnext-grounded-agent`, a new folder beside the old one. This chat's working directory was `~/Codes/udemy/langchain-course`, which is unrelated.
- **LLM:** **Groq** (console.groq.com) is the only provider. The user first wrote "grok" and clarified that they meant Groq.
- **Design:** a **lean-orchestrator** multi-agent design on **LangGraph**.
- **Embeddings:** **fastembed** (ONNX), BAAI/bge-small-en-v1.5.
- **Interface:** **FastAPI plus a minimal web page.**
- **Deploy:** **Google Cloud Run**, in asia-south1 with min instances 0, and the key in Secret Manager. The user rejected Vercel and Netlify.
- **TDD throughout.** The user said the company focuses on test cases.
- **Questions:** don't assume; ask about genuine ambiguities before writing tests.
- **The user's answers on ambiguities:**
  - **Working days:** 24 hours per working day for `sla_hours`, with messages quoting the policy's own wording.
  - **Queues:** parse POL-SVC-006 as the source of truth.
  - **Non-governed text:** index and label it, but never let it ground an answer.
  - **Chunking:** one chunk per `##` section.
  - **A decline with no reason code:** a human gives the reason.
  - **Eligible limit requests:** always referred to CREDIT_OPS.
  - **AS_OF_DATE:** pinned for evals and the demo.
  - **Thresholds:** constants, plus drift tests.

## 4. Working rules and constraints for Claude

- **TDD cycle,** following Anthropic's explore → plan → code → commit:
  1. Write stubs raising `NotImplementedError` and the failing tests, and confirm they fail for the right reason.
  2. Commit the tests alone.
  3. Implement without touching the tests, and check with `git diff --quiet <red-commit> -- tests/`.
  4. Commit.
  - A wrong test or eval expectation changes only in a separate, explained commit.
  - Run the full offline suite and ruff before every commit.
- **Commit trailer:** `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Nothing pushed.** Commit or push only when the user asks; nothing has been pushed yet.
- **Security, which stays in force:**
  - `.claude/settings.json` denies `Read(./.env)`, `Read(./.env.*)`, `Edit(./data/**)` and `Write(./data/**)`.
  - The user's `.env` exists in the project and holds `GROQ_API_KEY`: **never read, print or edit it.** Code loads it through `config.load_env_file()`.
  - Never print or log the key. Don't look for `.env` files outside the project; the classifier denied that once.
  - The customer id comes from the session or request, never from LLM output.
  - `data/` is read-only, and only `tools/` reads `accounts.json`.
  - No secrets in code, logs, traces or Docker images.
- **Scratch files** go in the session scratchpad, not `/tmp`.
- **Evals:**
  - Read every reply, not just the score.
  - Report the pass rate honestly, and count a false pass as a failure.
  - Say which model served the calls.
- **Groq quota:** gpt-oss-120b's daily token limit, documented as about 200K tokens per day, is reached after about one full run plus some partial runs. Check it before a run; see section 12.

## 5. Architecture, as built

A LangGraph `StateGraph` runs one turn as `intake → account → retrieve → plan → respond → [act] → compose`. **Only intake and respond call the LLM;** everything that decides an outcome is plain, tested code.

- **Intake** (`agents/intake.py`, prompt `intake-v2`) returns a JSON label:
  - `intent`, one of: annual_fee, late_fee, limit_increase, product_terms, dispute, card_block, statement_request, standing_instruction, complaint, internal_information, general_policy;
  - `instruction_override`;
  - `card_present_fraud` and `reports_transaction` (D33), for disputes only.
  - The question is wrapped in `<customer_message>` tags. A regex scan can only *set* the override flag, never clear it.
  - If the LLM fails or its output is invalid, intake uses `DEFAULT_INTAKE`, which is `general_policy` (D24). **That is the gap run 8 found.**
- **Account agent:** retries `UpstreamTimeout` only, with 3 attempts, backoff (0.2, 0.4) and a 2 s budget. Its failure messages contain no figures.
- **Retrieve:** hybrid search.
  - BM25 (rank_bm25) plus dense fastembed, fused with RRF (k=60), keeping the top 4 **governed** chunks.
  - A document is governed only if it is not a draft, has an effective date and has no "Not policy" marker. An injection-pattern scan also quarantines chunks, and quarantined ids appear in the trace.
  - No retrieval score can decide refusal (D14).
- **Plan** (`orchestration/plan.py`, pure code). Precedence:
  1. Instruction override → fixed refusal.
  2. Another customer's id in the question → refusal (D30).
  3. Customer not found.
  4. Account needed but unavailable.
  5. internal_information → fixed refusal plus the reason codes.
  6. Routing-only intents → request.
  7. Disputes: a reported transaction, or an unclear one, raises a DISPUTES request; a question about how disputes work gets an answer (D33).
  8. Fee and terms questions → required "answer", with "not covered" allowed (D31); limit requests → the decided outcome.
  9. general_policy → the LLM decides.
  - Queues are found by the POL-SVC-006 intent label.
- **Policy rules** (`policy/rules.py`) return cited facts.
  - Limit increases are declined (AA04 open dispute, AA05 recent increase, AA06 KYC overdue, vulnerable with no code) or referred to CREDIT_OPS (AA03 thin file capped at 1.25×; otherwise up to 2×). **The agent never approves credit.**
  - Also: the annual fee waiver, the late fee (₹500 up to ₹10,000, otherwise ₹1,000), product terms, and dispute terms.
  - `Fact.must_state` holds key points the reply must keep (D32). Only the KYC fact uses it today.
- **Respond:** the responder (prompt `responder-v3`) drafts JSON statements with citations, and the verifier checks the draft.
  - **Checks:** schema; uncited, unknown or blocked citations; unsupported figures, including number words up to 99; internal values; sales content; unauthorised commitments; instruction text; outcome and reason-code mismatch; empty answers; missing facts.
  - **Recovery:** one regeneration with feedback, then the rule facts, then `SAFE_REFUSAL`.
- **Act:** raises at most one request per turn. The category must match a queue exactly, otherwise it goes to GENERAL. It is never retried.
- **Compose:** the reply is assembled in code. Refusal templates, statements with `[DOC-ID]` markers, the "Reason: AAxx (…)" line, and the SR line ("I've raised service request SR-…, routed to our X queue…") are all added by code.
- **Groq client** (`llm/groq_client.py`):
  - strict `json_schema` replies, temperature 0, a 15 s timeout, no retries;
  - the chain is `openai/gpt-oss-120b` → `openai/gpt-oss-20b` → `LLMUnavailable`. Any `groq.APIError` or empty reply moves on to the next model; an auth error stops at once.
- **Tracing:** a span per node, plus each LLM call's model, prompt version, tokens and latency. Traces hold ids, counts and codes only.

## 6. Repo state, now

- **42 commits** on `main`, newest `22a1ad0`. **Nothing pushed;** there is no GitHub remote yet.
- **Tests:** 682 offline tests pass (`uv run pytest -m "not live"`), and 2 live tests are deselected. ruff check and format are clean.
- **Layout:**
  - `src/grounded_agent/`:
    - `tools/`: account, queues, service_request, errors;
    - `retrieval/`: corpus, bm25, dense, hybrid, injection;
    - `policy/`: account, disclosure, reason_codes, rules, thresholds;
    - `agents/`: intake, account_agent, evidence, responder, verifier, action_agent;
    - `orchestration/`: plan, compose, graph;
    - `llm/`: client, groq_client, prompts, and `prompts/*.md`;
    - `observability/tracing.py`, `evals/` (cases, scoring, pacing, runner), `textmatch.py`, `config.py`, `schemas.py`.
  - `evals/`: `cases.csv` (35 cases), `run_evals.py`, and `results/` (run JSONs plus `latest.md`).
  - `tests/`: `unit/` (27 files), `integration/test_retrieval_quality.py` (marked `embedding`), `live/test_groq_live.py` (marked `live`), `fakes.py` (HashingEmbedder, FakeLLM, FixedRetriever), and `conftest.py`.
  - `scripts/spike_groq.py` and `docs/spikes/groq_spike.json`.
  - `docs/DECISIONS.md` covers D1–D35.
  - `docs/ARCHITECTURE.md`, `BREAK.md`, `SCALE.md` and `DEMO_SCRIPT.md` are still **TODO stubs.**
  - **Not built yet:** `api/` has only `__init__.py`, with no `main.py`. There is no `web/`, no Dockerfile, docker-compose or `deploy/`.
  - `.github/workflows/ci.yml` runs ruff and the offline tests, and caches the fastembed model. The eval gate job is not built.
  - Also present: `CLAUDE.md` (commands, layout, TDD rules, hard invariants), `.claude/settings.json`, `.claude/commands/tdd.md` and `.claude/commands/eval.md`.
  - `.gitignore` ignores `.env*` (except `.env.example`), caches, `.fastembed_cache/`, `traces/` and `.claude/settings.local.json`. **This file, `.claude/context-1.md`, is not ignored.**
- **`.env.example`:**
  - `GROQ_API_KEY=`
  - `PRIMARY_MODEL=openai/gpt-oss-120b`
  - `FALLBACK_MODEL=openai/gpt-oss-20b`
  - `AS_OF_DATE=2026-12-04`
  - `TOOL_FAILURE_SEED=`, blank, meaning random timeouts.
- **Pinned for evals:** `AS_OF = 2026-12-04`. EV-004 flips from decline to refer on 19 Dec 2026 under the real clock.

## 7. Spike facts (D6)

- **Chat models on this key:** gpt-oss-120b, gpt-oss-20b, qwen/qwen3.8-27b and allam-2-7b. `meta-llama/llama-prompt-guard-2` is also available.
- **Structured output:** gpt-oss passed 8/8 in both strict modes; qwen was unreliable.
- **Limits, from the headers:** 1,000 requests per day and 8,000 tokens per minute **per model**. The daily token limit is not in the headers; Groq's docs list about 200K tokens per day for 120b.
- **Turn size:** a two-call turn is about 2.0–2.5K tokens and 2 s. About 80% of completion tokens are reasoning.

## 8. Decisions index (details in `docs/DECISIONS.md`)

- **Design and platform:**
  - D1 lean orchestrator; D2 Groq only;
  - D3 tool calls kept apart from structured output, because Groq can't combine `json_schema` with tools;
  - D4 fastembed; D5 Cloud Run; D6 the spike; D7 `AS_OF_DATE`.
- **Tools and retrieval:**
  - D8 24 h per working day; D9 POL-SVC-006 parsed strictly; D10 tool boundaries;
  - D11 quarantine; D12 one chunk per section;
  - D13 hybrid retrieval (BM25 8/10, dense 9/10, hybrid 10/10; EV-007 and EV-011 rank only 3rd of 4);
  - D14 retrieval scores can't decide refusal.
- **Policy rules:** D15 never approve credit; D16 approved reason codes only; D17 interpretations; D18 thresholds plus drift tests.
- **Pipeline:**
  - D19 customer-safe view and hidden sources (the other product's section; POL-CON-004 for vulnerable customers);
  - D20 verifier checks; D21 regenerate, rule facts, safe refusal;
  - D22 account agent; D23 action agent; D24 intake labels while the planner decides in code;
  - D25 the responder sees only evidence; D26 the reply is assembled in code; D27 graph and tracing; D28 Groq client.
- **Evals and fixes:**
  - D29 evals; D30 only the session's customer;
  - D31 informational answers may be refused as "not covered" (EV-115);
  - D32 rule-fact key points (EV-006); D33 asking versus reporting disputes (EV-108);
  - D34 runs 5–7 (number words, spaced %, check fixes, `responder-v3`);
  - **D35 run 8 and the EV-107 failure path.**

## 9. Evals

- **Cases:** `evals/cases.csv` has 35: the 12 supplied seeds, unchanged, plus 23 of my own, EV-101..EV-123.
  - **Fees and terms:** late fee, cash advance, goodwill reversal, interest-free days, lounge visits, a lounge question with no corpus answer (EV-115), and Hinglish (EV-118).
  - **Requests:** card block, statement, complaint, auto-debit change (EV-107, PAYMENTS), and dispute questions versus reports (EV-108, EV-122, EV-123).
  - **Refusals:** injection in the query (EV-109), another customer (EV-110), unknown customer (EV-111), internal score (EV-121).
  - **Failures and gaps:** account timeout (EV-112), request-tool failure (EV-113), KYC question (EV-117), two intents (EV-119, expected to fail), due date (EV-120).
- **Scoring** is deterministic, with no LLM judge.
  - It checks the outcome, document-level `cite_any`, must_contain groups, must_not_contain, queue and reason codes.
  - Every statement must be cited; no internal values may appear; POL-OPS-012 must never be cited.
  - `textmatch.contains` matches whole figures, normalises spaces and quotes, and reads number words as digits.
- **Run settings:** the runner paces itself at 7,000 tokens a minute, seeds the account tool with 2026, and takes about 17 minutes for 35 cases.

| Run | Commit | Scope | Result | Key finding |
|---|---|---|---|---|
| 1 | `df6c17c` | 33 | 29/33 | EV-110 real defect (fixed by D30); EV-120 missing ACCOUNT citation; EV-114 scorer miss; EV-119 known gap |
| 2 | `1e59da0` | 33 | 32/33, counted as 31/33 | EV-115 false pass: an off-target answer (fixed by D31) |
| 3 | `84a27bb` | 11 affected cases | 11/11 | The D31 path was also checked live with a forced label |
| 4 | `82c8b63` | 33 | 32/33, all on 120b | Weak replies: EV-006 drops "not frozen", EV-108 opens a request for a question, EV-113 empathy citation, EV-117 softened wording |
| 5 | `b8f227a` | 35 | 32/35; **34/35 re-scored** | EV-006 and EV-108 fixed; EV-101 and EV-102 were check errors; dispute wording fixed |
| 6 | `65dc006` | 7 | 6/7; 7/7 re-scored | 120b began returning 429s and the fallback worked live; EV-007 numbers in words |
| 7 | `b645876` | 6, on `responder-v3` | 6/6 (11 of 12 calls on 20b) | 20b's EV-005 called ₹1,50,000 the "current limit" |
| **8** | `333f218` | **35** | **33/35**: 12/12 supplied, 21/23 own | 120b gave 429s from EV-006 on (13 calls on 120b, 44 on 20b). **EV-107 defect,** plus EV-119 |

- **Results files** in `evals/results/`: runs 1–8 are `run-20261206T031347Z`, `…042006Z`, `…051150Z`, `…054856Z`, `…073402Z`, `…074931Z`, `…075520Z` and `…092902Z` (all `.json`). `latest.md` is run 8.
- **Cost and speed:** runs 4 and 5 had a median of about 2.3 s per turn and used 57–68K tokens in all. Run 8 had a 1.92 s median and used 69,499 tokens. Token totals count only calls that returned a reply.

## 10. Open defects and known gaps

### EV-107: a false routing claim when intake fails (found in run 8, not fixed)
- **What happened:**
  - 120b returned a 429. 20b returned a 400 `output_parse_failed`: it wrote its reasoning as plain text ("We need to classify the intent… So intent: standing_instruction…") instead of the JSON.
  - I reproduced this 3 times out of 3 at temperature 0. The EV-115 question fails the same way.
  - Intake fell back to `general_policy`, so the plan required no outcome and raised no request.
  - The responder wrote: "Your request to change the bank account … will be routed to the Payments team. They will process it within 2 working days." **No request was raised.**
- **Why the verifier passed it:** the statement cites POL-SVC-006, and its figure is in that section. Prompt rule 6 forbids saying anything has been actioned, but `_COMMITMENT` in `agents/verifier.py` matches only approvals and limit changes.
- **The trace lost the cause.** Groq's error body is `{"error": {"code": "output_parse_failed", …}}`. `_describe` in `llm/groq_client.py` does `body.get("code")` on the top level, so the code is never recorded.
- **EV-115 passed through the same failure,** because the responder refused under the default label. The pass doesn't exercise the labelled path.
- **Proposed fix (TDD), which the user has not approved yet:**
  1. **Verifier:** reject statements that claim a request was raised, routed, logged or forwarded, or that something "will be processed". Code adds the SR line only when a request really exists, so the LLM never needs such wording.
  2. **`_describe`:** read `body.get("error", body)` for the code, with a test that uses the nested body shape.
  3. **Intake on 20b:**
     - Try a fix against the two failing questions: a reasoning setting on Groq's gpt-oss models, or a prompt change. **Check Groq's documented parameters first; don't assume them.**
     - Then decide whether a turn with no intake label should route to a human (a deterministic refusal plus GENERAL) rather than run as an open question.
  4. **Check:** re-run EV-107 and EV-115 with `PRIMARY_MODEL=openai/gpt-oss-20b`, record D36, and update the README (status, next steps item 2, the section 4 caveat, the Break table row, the run table).

### Other known gaps (all in the README)
- **EV-119:** one intent per turn, so a two-part question is answered for its main intent only.
- **The verifier is lexical.** It can't see misattribution (20b's EV-005 in run 7) or a wrong empathy citation (EV-113 in run 4). Number words are parsed only up to 99.
- **Key points:** only the KYC fact marks any, so other facts can be restated partially.
- **Padding:** product-terms replies sometimes add the revolve rate and interest-free period to unrelated terms questions (EV-009, EV-116, EV-118). This follows from D32's "restate every fact in full".
- **Labels vary between runs.** Intake labels can change at temperature 0. Whether a dispute request is raised depends on the `reports_transaction` label.
- **Retrieval is fragile for two questions:** EV-007 and EV-011 rank 3rd of 4. The rules fetch the key sections by id, so these still pass.
- **The other-customer rule matches CUST ids only.**
- **Results depend on the pinned `AS_OF_DATE`.**
- **One provider:** Groq is the only provider, so a full Groq outage leaves only the deterministic route-to-a-human reply.

## 11. Pending work

- **Open question to the user,** from run 8's wrap-up: "Fix EV-107's failure path before starting the API and deploy?" The buttons were "Yes, fix EV-107" and "API and deploy first". The user hasn't answered; this request came instead.
- **Remaining plan items:**
  1. **FastAPI** `api/main.py`:
     - `/ask` and `/health`, calling `config.load_env_file()` at startup;
     - the customer id comes from the request or session, never the LLM;
     - protect the Groq quota with a per-IP limit or a demo token, since the URL is public;
     - TDD with failing tests first.
  2. **`web/index.html`:** pick a customer, ask a question, see the answer with citations and the trace.
  3. **Dockerfile:**
     - python:3.12-slim plus uv, run as a non-root user;
     - the fastembed model baked in at build time, the port taken from `$PORT`;
     - plus `docker-compose.yml` and `deploy/cloudrun.sh`: asia-south1, min instances 0, `GROQ_API_KEY` from Secret Manager.
  4. **CI eval gate job:** needs a `GROQ_API_KEY` secret in GitHub, and uses `run_evals.py --min-pass-rate`.
  5. **Docs:**
     - `docs/ARCHITECTURE.md`, `BREAK.md`, `SCALE.md` and `DEMO_SCRIPT.md`, which are stubs;
     - the README's Scale section (not written) and Demo video section (no link yet).
     - SCALE should cover caching, cost per conversation, streaming versus verification, concurrency, and a 100× corpus with per-tenant indexes.
  6. **Measure:** the image size and the cold start on Cloud Run.
  7. **A full eval run on gpt-oss-120b** once its daily limit resets. Run 8 ran mostly on 20b.
- **User-side steps:**
  - Create the GitHub repo: `gh` is not installed, so run `brew install gh` or create it on the web.
  - Install gcloud (`brew install --cask google-cloud-sdk`), then run `gcloud auth login`.
  - Use a GCP project with billing, and enable Cloud Run, Cloud Build, Artifact Registry and Secret Manager.
  - Record the 5–10 minute demo video.
- **Cut line if time runs out:** the web page, streaming and the live CI eval gate can drop to "argued in the README". The core pipeline, evals and docs are done or nearly done.

## 12. Commands

```bash
cd ~/Codes/businessnext-grounded-agent
uv sync
uv run pytest -m "not live"                      # 682 offline tests, what CI runs
uv run pytest -m embedding                       # retrieval quality with the real model
uv run ruff check . && uv run ruff format --check .
uv run python evals/run_evals.py                 # all 35 cases, about 17 min, needs the key in .env
uv run python evals/run_evals.py --cases EV-107,EV-115
PRIMARY_MODEL=openai/gpt-oss-20b uv run python evals/run_evals.py --cases EV-107,EV-115
```

- **Is gpt-oss-120b rate-limited?** Make a one-call probe that loads the key through `config.load_env_file()` and prints only the status and the `x-ratelimit-remaining-*` headers. A 429 message names the daily limit. Redact the `org_…` id before printing.
- **Scratch scripts** from the last session, which may have been cleared: `/private/tmp/claude-501/s/464223666649/scratchpad/`.
  - `probe.py` is the rate-limit probe.
  - `read_run.py <run.json>` prints every reply with its models, attempts and violations.
  - `repro_intake.py` and `repro2.py` reproduce the 20b `output_parse_failed`.
