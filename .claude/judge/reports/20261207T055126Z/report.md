# Requirements judgement: businessnext-grounded-agent

2026-12-07 · commit ef098b6 (branch `fix/l1-false-routing-claim`) · judged against: 01_GenAI_LLM_Engineer_Brief.pdf, 02_recruiter_email.md

## Verdict
The submission clears the 3.0 bar, with a weighted score of 3.30. The agent is real and well tested. Retrieval is hybrid. Business rules live in code. A verifier checks every draft, and refusal is a designed branch. All 711 offline tests pass, and the committed full eval run scores 33/35, with all 12 supplied cases passing. The biggest risk is in the code: when intake falls back to its default label, the turn skips every code-decided rule, including mandatory declines, reason codes and contradiction precedence, and becomes an open LLM answer. The last full run saw this happen in practice. The biggest risk for the hand-in is that the README is about 450 lines instead of one page, and there is no demo video. The most valuable fix is a safe code path for a failed intake, plus a test, then a full eval run on HEAD that is committed.

| Coverage | Count |
|---|---|
| Met | 32 |
| Met by argument | 5 |
| Partial | 4 |
| Not met | 2 |
| Unverifiable | 1 |
| **Total requirements** | 44 |

| Dimension | Weight | Score (1-4) | Weighted | Why |
|---|---|---|---|---|
| Make | 35% | 3.5 | 1.225 | Hybrid RRF, both tools, Pydantic response with strict json_schema, citation verifier, refusal branch; graph tests and the 12/12 supplied cases prove it. Held back by L1 and L2. |
| Break | 25% | 3.5 | 0.875 | Each named failure mode has a user-visible result in the README table (README:313-322), backed by an eval case and unit tests. Contradiction handling covers only the limit path (L7). `docs/BREAK.md` is a TODO. |
| Deploy | 20% | 3.0 | 0.60 | Traces, tokens, latency and prompt version are in every saved run. The fallback is tested (test_groq_client.py:134) and was used live in run 8. The CI gate exits 1 below the threshold, but no evidence shows it has ever run (L6). |
| Scale | 20% | 3.0 | 0.60 | `docs/SCALE.md` argues caching, cost, streaming, concurrency, 100× corpus and tenancy from measured numbers. None of it is built, which the brief accepts. |
| **Total** | 100% | | **3.30** | bar 3.00 |

## Requirements checklist
| ID | Requirement | Kind | Source | Verdict | Evidence | Gap: what would make it MET |
|---|---|---|---|---|---|---|
| R1 | Hybrid retrieval over the corpus | DELIVERABLE | Brief "What to build" 1; Make | MET | `src/grounded_agent/retrieval/hybrid.py:45-105` (BM25 + dense, RRF); `tests/unit/test_hybrid.py`; `tests/integration/test_retrieval_quality.py` | — |
| R2 | At least one call to each supplied tool | DELIVERABLE | Brief 1 | MET | `orchestration/graph.py:121-132` (get_account_state), `graph.py:222-236` (raise_service_request); eval traces in `evals/results/run-20261206T092902Z.json` | — |
| R3 | Schema-valid structured response | DELIVERABLE | Brief 1; Make | MET | `llm/groq_client.py:136-143` (strict json_schema); `schemas.py` AgentResponse; `verifier.py:217-222` re-validates | — |
| R4 | Enforced citation for every factual claim | DELIVERABLE | Brief 1; Make | MET | `verifier.py:250-265` (uncited, unknown and blocked citations); `evidence.py:92-105` (only retrieved governed chunks + facts + ACCOUNT); `compose.py:56-59` | See L2 for the figure-check hole |
| R5 | Refusal is designed: decline and route | SCORED | Brief 2; Make | MET | `compose.py:20-30` (fixed refusal messages); `graph.py:81-98` (route an unanswered turn to GENERAL); `test_graph.py:357`; EV-010 passes in run 8 | — |
| R6 | Extend eval_seed to ≥15 own cases | DELIVERABLE | Brief 3 | MET | `evals/cases.csv:14-36` (23 own cases); `tests/unit/test_evals.py:90` asserts seeds unchanged and ≥15 own | — |
| R7 | Include cases expected to fail | DELIVERABLE | Brief 3 | MET | `evals/cases.csv:32` EV-119 "expected to fail"; fails in run 8 | — |
| R8 | Report pass rate honestly | SCORED | Brief 3 | PARTIAL | README:209-305 reports every run, including failures and false passes; committed run 8 = 33/35 (`run-20261206T092902Z.json:4,21`) | No full run on HEAD. The newest run (34/35, commit 684686a) predates the verifier fixes and is untracked (git_status.txt:2,7). Run on HEAD, commit, report. |
| R9 | Traces | SCORED | Brief 4; Deploy | MET | `observability/tracing.py:35-102`; a span per node in `graph.py`; traces saved per case | — |
| R10 | Token usage | SCORED | Brief 4; Deploy | MET | `tracing.py:59-77`; `run_evals.py:76-78` | Failed attempts not counted (README:305) |
| R11 | Latency | SCORED | Brief 4 | MET | `tracing.py:45-57`; `groq_client.py:127-168` | — |
| R12 | Errors | SCORED | Brief 4 | MET | `tracing.py:52-55`; `graph.py:116-117,129,234`; account errors per attempt in `account_agent.py:94-108` | — |
| R13 | Show output for a handful of requests | DELIVERABLE | Brief 4 | MET | `evals/results/run-*.json` (8 committed, each with full traces; 57 `prompt_version` entries in run 8); README:99-113 | — |
| R14 | Handle the deliberate tool timeout; designed customer message | SCORED | Brief 5; Break | MET | `account_agent.py:28-31,90-102`; `plan.py:166-173`; `test_graph.py:423-441` asserts the message, no figures, 3 attempts; EV-112 | — |
| R15 | Break: prompt injection through the corpus | SCORED | Break | MET | `corpus.py:118-124,152-153` (draft/not-policy/instruction quarantine); `evidence.py:33-43,98-99`; `test_graph.py:390-403`; EV-012 passes | Paraphrased injection: L8 |
| R16 | Break: retrieval miss | SCORED | Break | MET | README:317; `test_graph.py:357`; EV-010 and EV-115 pass in run 8 | Refusal relies on the LLM (README:58) |
| R17 | Break: contradictory policy document | SCORED | Break | PARTIAL | `policy/rules.py:237-255` (6-month rule in code); EV-004 passes | Only applied when intent = limit_increase; open questions can cite the 3-month figure from CRD-011 (L7) |
| R18 | Prompt versioning | SCORED | Deploy | MET | `llm/prompts/responder.md:1`; `graph.py:102,193-194`; `tracing.py:29`; `tests/unit/test_prompts.py` | — |
| R19 | Evaluation gate in CI | SCORED | Deploy | PARTIAL | `.github/workflows/ci.yml:29-56`; `run_evals.py:204-206` returns 1 below the threshold | No run log or artifact shows it ran. Only on master or manual dispatch; this branch is not master. |
| R20 | Fallback when primary model unavailable | SCORED | Deploy | MET | `groq_client.py:146-170`; `test_groq_client.py:134-169`; `test_graph.py:470-481`; run 8 used the fallback for 44/57 calls (README:28) | — |
| R21 | Caching strategy | SCORED | Scale | MET_BY_ARGUMENT | `docs/SCALE.md:48-64` (what to cache, keys, what never to cache) | — |
| R22 | Cost per conversation | SCORED | Scale | MET | `docs/SCALE.md:20-46`, from measured tokens in the saved runs | — |
| R23 | Streaming | SCORED | Scale | MET_BY_ARGUMENT | `docs/SCALE.md:66-77`; README:40 | — |
| R24 | Concurrency | SCORED | Scale | MET_BY_ARGUMENT | `docs/SCALE.md:79-97` | — |
| R25 | Corpus 100× larger | SCORED | Scale | MET_BY_ARGUMENT | `docs/SCALE.md:99-119` (measured 25 s embed, 2.6 MB) | — |
| R26 | Split across customer tenancies | SCORED | Scale | MET_BY_ARGUMENT | `docs/SCALE.md:121-135` | — |
| R27 | Repo with agent, tool implementations, run instructions | DELIVERABLE | Brief "What to submit" | MET | `src/grounded_agent/tools/`; README:335-422 | — |
| R28 | Extended eval set and results of running it | DELIVERABLE | Brief "What to submit" | MET | `evals/cases.csv`; `evals/results/run-20261206T092902Z.json` | — |
| R29 | README is one page | CONSTRAINT | Brief "The README" | NOT_MET | `README.md` runs to 450 lines | Cut to one page; move run history to docs |
| R30 | README §1: what you built, in a paragraph | DELIVERABLE | Brief README 1 | PARTIAL | README:13-32: about 20 bullets, and stale (says EV-107 is not fixed) | One current paragraph |
| R31 | README §2: what deliberately not built, and why | DELIVERABLE | Brief README 2 | MET | README:34-40 | — |
| R32 | README §3: next, given another day | DELIVERABLE | Brief README 3 | MET | README:42-54 | Item 2 is already done (L9) |
| R33 | README §4: what not to trust and how to find out | DELIVERABLE | Brief README 4 | MET | README:56-68, each with a check | — |
| R34 | Time-box: 6 h across 5 days | CONSTRAINT | Brief "Time-box" 1 | UNVERIFIABLE | git_log.txt: 49 commits, 8 eval runs, 36 decision records | Author's own time log |
| R35 | Do not send supplied data where it need not go | CONSTRAINT | Brief "Time-box" 4 | MET | Only a customer-safe summary goes to Groq (`policy/disclosure.py:19-39`); no secrets found in tracked files (no `gsk_` match) | — |
| R36 | Clean repo, tools and orchestration kept separate | DELIVERABLE | Recruiter 1 | MET | `src/grounded_agent/tools/` vs `orchestration/`; ruff clean (ruff_check.txt, ruff_format.txt) | GitHub hosting not checkable |
| R37 | README: architecture diagram | DELIVERABLE | Recruiter 2 | MET | README:74-85 (mermaid) | — |
| R38 | README: execution flow | DELIVERABLE | Recruiter 2 | MET | README:115-138 | — |
| R39 | README: tool design and usage | DELIVERABLE | Recruiter 2 | MET | README:140-153 | — |
| R40 | README: key design decisions | DELIVERABLE | Recruiter 2 | MET | README:155-175 | — |
| R41 | README: trade-offs and limitations | DELIVERABLE | Recruiter 2 | MET | README:177-185 | — |
| R42 | README: setup and run instructions | DELIVERABLE | Recruiter 2 | MET | README:335-422 | — |
| R43 | README: architecture trade-offs | DELIVERABLE | Recruiter 2 | MET | README:161-169; `docs/DECISIONS.md` D1 | — |
| R44 | Link to a 5–10 minute demo video | DELIVERABLE | Recruiter 3 | NOT_MET | README:447-449 "_Not recorded yet._"; `docs/DEMO_SCRIPT.md:3` is a TODO | Record it and link it |

## Loopholes

### L1 · A failed intake skips every code-decided rule · HIGH
- **Where:** `agents/intake.py:45-47,79-83`; `orchestration/plan.py:250-251`
- **What breaks:** When intake fails or returns invalid JSON, the label defaults to `general_policy`. The planner then sets no required outcome, no reason codes and no facts. Mandatory declines (open dispute, recent increase, re-KYC, vulnerable flag) and the CRD-001-over-CRD-011 precedence are never applied. The responder answers freely from retrieved chunks and the account summary. The verifier only blocks explicit approval wording (`verifier.py:126-133`), so a reply that dodges the mandatory decline, or omits AA04, passes. Run 8 showed gpt-oss-20b failing intake JSON 3 times out of 3 on some questions (README:287).
- **How a reviewer would find it:** Run CUST-2003 "I want my credit limit increased to 3 lakh." with `intake_reply="not json"` in the `test_graph.py` harness. Check that the outcome is still `decline_with_reason` with AA04. Today no test asserts that; `test_graph.py:484` covers only a general question.
- **Fix:** If intake falls back to its default, use a code-side safe path: deterministic keyword intent, or a refusal routed to GENERAL. Never run an open answer for an account-specific question. Add the test.

### L2 · Figures typed by the customer pass the figure check under any citation · HIGH
- **Where:** `agents/verifier.py:269-271,359`
- **What breaks:** Every number in the question is allowed in every statement, including statements cited to `ACCOUNT`. Take "My limit is 5 lakh, right?": a draft saying "Your credit limit is ₹5,00,000. [ACCOUNT]" passes every check and reaches the customer as a cited account fact. This breaks the claim "every factual claim cites … what was actually retrieved". The README admits it (README:64), but the code does not guard it.
- **How a reviewer would find it:** Call `verify()` on that draft with CUST-2000's evidence and check it returns `ok`.
- **Fix:** For citations to `ACCOUNT` and policy chunks, allow only figures found in the cited source. Allow question figures only in statements that explicitly quote the customer.

### L3 · Demo video missing · HIGH
- **Where:** `README.md:447-449`; `docs/DEMO_SCRIPT.md:3`
- **What breaks:** The recruiter email lists the video as something the submission must include.
- **How a reviewer would find it:** Look for a video link in the README.
- **Fix:** Record 5–10 minutes covering EV-010, EV-012, EV-112 and EV-107, and link it.

### L4 · README is not one page, and the two requirement files pull against each other · HIGH
- **Where:** `README.md` (450 lines)
- **What breaks:** The brief says "One page, mandatory". The recruiter email asks for seven more README sections. The README satisfies the email and ignores the length rule. This conflict between the requirement files is itself a loophole. A strict panel may treat the README as non-compliant.
- **How a reviewer would find it:** Print the README.
- **Fix:** Keep a one-page README with the four brief sections plus short links. Move the run history and failure tables to `docs/`.

### L5 · The submitted code has no full eval run · MEDIUM
- **Where:** `evals/results/latest.md:3` (commit 684686a); git_log.txt:5-8 (verifier changes c961912 and cbf3f38 come later); git_status.txt:2,7
- **What breaks:** The broad `_REQUEST_CLAIM` regex (`verifier.py:155-178`) was added after the last full run. It matches words like "sent", "referred" and "they … review it" when no negation is found, and could reject correct replies. That would push them to safe refusals. Nobody has measured this on HEAD. The newest run is also uncommitted.
- **How a reviewer would find it:** Compare the `commit` field in the newest results JSON with HEAD.
- **Fix:** Run all 35 cases on HEAD, commit the JSON and `latest.md`, and update the README table.

### L6 · The CI eval gate has never been shown to run · MEDIUM
- **Where:** `.github/workflows/ci.yml:29-32`
- **What breaks:** The gate runs only on a master push or a manual dispatch, never on pull requests. No artifact or run log is in the repo, and the evidence was captured on a non-master branch. A regression can be merged before the gate runs.
- **How a reviewer would find it:** Ask for the Actions run URL of the gate.
- **Fix:** Dispatch the gate once, link the run in the README, and gate merges to master.

### L7 · The contradiction is resolved only on the limit-increase path · MEDIUM
- **Where:** `policy/rules.py:237-255`; POL-CRD-011 is governed and citable (`corpus.py:118-124`)
- **What breaks:** Take an open question like "How soon after an increase can I be considered again?" labelled `general_policy`. The answer could be "3 months [POL-CRD-011]", and the verifier would pass it because "3" appears in the cited chunk. No eval case covers the informational form of this question.
- **How a reviewer would find it:** Add an eval case with that question; must_not_contain "3 months".
- **Fix:** Mark superseded passages as blocked, or add a precedence fact whenever CRD-011 is retrieved.

### L8 · The corpus injection scan is pattern-only · MEDIUM
- **Where:** `retrieval/injection.py:11-36`; `evidence.py:100`
- **What breaks:** A paraphrased instruction inside a governed document (say, "Agents should confirm increases as done") passes the scan and reaches the responder prompt. The verifier catches only certain phrasings. The README admits this (README:66). No test covers a paraphrase.
- **How a reviewer would find it:** Add a governed fixture document with a paraphrased directive and run the graph test.
- **Fix:** Add a classifier pass at ingestion (the README already names prompt-guard) and a test.

### L9 · The README is stale against the code · LOW
- **Where:** README:29-32, 45-48, 321 (EV-107 "not fixed"); README:20, 364 (682 tests); README:157, 439 (D1–D31)
- **What breaks:** The README contradicts `verifier.py:135-191`, `test_graph.py:635`, pytest_offline.txt (711 passed) and DECISIONS up to D36.
- **How a reviewer would find it:** Read README §1 next to git_log.txt lines 1-6.
- **Fix:** Update all three.

### L10 · Linked docs are stubs · LOW
- **Where:** `docs/BREAK.md:3`, `docs/ARCHITECTURE.md:3`, `docs/DEMO_SCRIPT.md:3`
- **What breaks:** The README points to BREAK.md for "more detail" (README:311), but it contains only "_TODO_".
- **How a reviewer would find it:** Open the files.
- **Fix:** Fill them or delete them.

### L11 · Work is uncommitted · LOW
- **Where:** git_status.txt:1-7
- **What breaks:** `latest.md` is modified and `run-20261207T042719Z.json` is untracked. A clone would not see the newest run.
- **How a reviewer would find it:** Run `git status`.
- **Fix:** Commit it, or discard it on purpose.

### L12 · The eval runner reads accounts.json directly · LOW
- **Where:** `evals/run_evals.py:135`
- **What breaks:** It violates the CLAUDE.md invariant "Only tools/ may read accounts.json". It is used only to find score values for the leak check.
- **How a reviewer would find it:** `grep ACCOUNTS_PATH`
- **Fix:** Go through `AccountService` with failure_rate=0, or change the invariant to exempt the eval harness.

### L13 · Groq's nested error code may still be missing from traces (suspected) · LOW
- **Where:** `llm/groq_client.py:86-89`
- **What breaks:** The README says the code is nested one level down (README:292). `_describe` reads only `body["code"]`.
- **How a reviewer would find it:** Check the Groq SDK's `APIStatusError.body` shape and whether `body["error"]["code"]` is ever read.
- **Fix:** Also read `body.get("error", {}).get("code")`.

### L14 · The raw customer text goes into the staff-queue summary · LOW
- **Where:** `orchestration/plan.py:103-105`; `graph.py:93-96`
- **What breaks:** An injection in the question is passed, capped at 500 characters, to human agents in the queue.
- **How a reviewer would find it:** Read `desk.created[-1]["summary"]` after an EV-109-style turn. Note that the override path raises no request; other paths do.
- **Fix:** Mark the quote as customer text in the summary format.

## Claims that do not match the code
| Claim | Where it is claimed | What the code actually does |
|---|---|---|
| EV-107 routing-claim gap "not fixed yet" | README:29-32, 45-48, 321 | Fixed: `verifier.py:135-191,290-296`; tested at `test_graph.py:635-659` |
| "682 offline tests" | README:20, 364 | 711 passed (pytest_offline.txt:12) |
| Decisions "D1–D31" | README:157, 439 | DECISIONS.md runs to D36 |
| "More detail will go in docs/BREAK.md" | README:311 | `docs/BREAK.md` is "_TODO_" |
| Cost section: "Every call was answered by gpt-oss-120b, with no fallbacks" | README:298-299 | True only for runs 1/2/4; run 8 used the fallback for 44/57 calls (README:28) |
| "Only tools/ may read accounts.json" | CLAUDE.md, Hard invariants | `evals/run_evals.py:135` reads it |
| `api/`, `web/` hold the FastAPI app and demo page; `uvicorn api.main:app` | CLAUDE.md, Layout and Commands | Only `api/__init__.py` exists (git_ls_files.txt:11); no `web/` |
| Verifier rejects unsupported figures | README:132-134 | Any figure from the question passes, under any citation (`verifier.py:269-271`) |

## What is solid
- Governed-only grounding. POL-OPS-012 is quarantined for its draft version and its "Not policy" marking (`corpus.py:118-124`). It is never passed to the LLM and cannot be cited (`evidence.py:33-43,98-99`). Its chunk shows up in the trace as quarantined (`test_graph.py:403`).
- The verifier checks citations against the sources for that turn, not against a global list (`verifier.py:254-265`). Blocked and unknown IDs are rejected.
- Decisions are made in code. Limit rules, reason codes and redaction for vulnerable customers live in `policy/` (`rules.py`, `disclosure.py:42-54`). Thresholds have drift tests (`tests/unit/test_policy_thresholds.py`).
- The tool-failure design is clear. Timeouts are retried inside a budget, and the customer sees a message with no figures (`account_agent.py:28-31`, `test_graph.py:423-441`). A failed service request says nothing was logged and never invents an SR ID (`action_agent.py:24-27`, `test_graph.py:496-510`). Requests are never retried, because the tool has no idempotency key.
- The model fallback is unit-tested and was used live, with a defect found and recorded honestly (README:282-293).
- Eval reporting is unusually honest: false passes were counted as failures (EV-115), and checker errors were split from agent errors (EV-101/102). Supplied seeds are tested to be unchanged (`test_evals.py:90`).
- Lint and format are clean, and 711 offline tests pass in under a second (ruff_check.txt, ruff_format.txt, pytest_offline.txt).

## Fix list before submission
1. Record the demo video and link it in the README. Closes R44, L3. Effort: M.
2. Cut the README to one page with the four brief sections, short headings for the recruiter's seven items, and links to docs. Fill or delete the stub docs. Fix the stale lines. Closes R29, R30, L4, L9, L10. Effort: M.
3. Add a safe path for a failed intake: deterministic intent fallback, or refuse and route for account-specific questions. Add a graph test with CUST-2003, a limit request and failed intake. Closes L1. Effort: M.
4. Restrict question-sourced figures so they cannot appear in statements cited to ACCOUNT or policy. Add a verifier test. Closes L2. Effort: S.
5. Add an eval case for the informational review-cycle question, and block or annotate the superseded CRD-011 sentence. Closes R17, L7. Effort: S.
6. Run all 35 cases on HEAD, commit the run JSON and `latest.md`, and update the README table. Closes R8, L5, L11. Effort: M.
7. Merge to master or dispatch the eval gate, and link the Actions run. Closes R19, L6. Effort: S.
8. Fix the CLAUDE.md layout and command claims, and the accounts.json invariant or the runner. Closes L12. Effort: S.

## What this judgement could not check
- Live Groq behaviour on HEAD. No live test or eval run was captured for this commit. The live tests were only collected (pytest_live_collected.txt).
- Whether the CI eval gate has ever run on GitHub, and whether `GROQ_API_KEY` is set as a repository secret.
- Whether the repository is on GitHub and public.
- Time actually spent against the 6-hour time-box.
- `.env` and `.env.example` were not read; I did not open them.
- Whether embedding-marked integration tests ran with the real model in the evidence run (711 tests in 0.97 s suggests a warm cache, but the log does not say).

```json
{
  "requirements_total": 44,
  "met": 32,
  "met_by_argument": 5,
  "partial": 4,
  "not_met": 2,
  "unverifiable": 1,
  "weights": {"make": 0.35, "break": 0.25, "deploy": 0.20, "scale": 0.20},
  "scores": {"make": 3.5, "break": 3.5, "deploy": 3.0, "scale": 3.0},
  "weighted_total": 3.30,
  "bar": 3.0,
  "passes_bar": true,
  "loopholes": {"critical": 0, "high": 4, "medium": 4, "low": 6}
}
```
