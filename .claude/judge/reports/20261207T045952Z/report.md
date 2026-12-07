# Requirements judgement: businessnext-grounded-agent

2026-12-07 · commit 684686a · judged against: 01_GenAI_LLM_Engineer_Brief.pdf, 02_recruiter_email.md

## Verdict
The submission does not clear the bar. It scores 2.90 against a bar of 3.00. The agent itself (Make) and its failure handling (Break) are strong, well tested and backed by saved eval runs. Deploy is weakened because the CI eval gate is only a comment. Scale is close to empty: `docs/SCALE.md` is a TODO stub. The biggest risk is a confirmed defect, seen in a saved run, where the customer was told a request "will be routed to the Payments team" but no request was raised (EV-107, run 8). The most valuable fix is to write the Scale section with real arguments. That alone lifts the total to about 3.20. Wiring the eval gate into CI is the next fix.

| Coverage | Count |
|---|---|
| Met | 35 |
| Met by argument | 0 |
| Partial | 4 |
| Not met | 6 |
| Unverifiable | 2 |
| **Total requirements** | 47 |

| Dimension | Weight | Score (1-4) | Weighted | Why |
|---|---|---|---|---|
| Make | 35% | 3.5 | 1.225 | Hybrid RRF retrieval, both tools, strict schema and a citation verifier are all tested (682 tests pass, `pytest_offline.txt`). Saved runs back them (`evals/results/run-20261206T092902Z.json`). The EV-107 false-routing defect is still open. |
| Break | 25% | 3.5 | 0.875 | Each of the four named failures has an eval case and a unit test, and what the user sees is shown (README:313-322, test_graph.py:390-511). `docs/BREAK.md` is a stub. |
| Deploy | 20% | 2.5 | 0.50 | Traces, tokens, prompt versions and the model fallback are tested and appear in saved traces. The CI eval gate does not exist (`.github/workflows/ci.yml:24-25`). |
| Scale | 20% | 1.5 | 0.30 | `docs/SCALE.md:3` is "_TODO_" and README:326 says "Not written yet". Only streaming is argued (README:40), and per-turn token counts are given. |
| **Total** | 100% | | **2.90** | bar 3.00 |

## Requirements checklist
| ID | Requirement | Kind | Source | Verdict | Evidence | Gap: what would make it MET |
|---|---|---|---|---|---|---|
| R1 | Hybrid retrieval over the supplied corpus | DELIVERABLE/SCORED | Brief p1 "What to build" 1; Make | MET | `src/grounded_agent/retrieval/hybrid.py:73-105` (BM25 + dense, RRF); `tests/unit/test_hybrid.py`; `tests/integration/test_retrieval_quality.py:15` | — |
| R2 | At least one call to `get_account_state` | DELIVERABLE | Brief p1 §1 | MET | `orchestration/graph.py:121-132` calls it on every turn; account spans appear in saved run traces | — |
| R3 | At least one call to `raise_service_request` | DELIVERABLE | Brief p1 §1 | MET | `graph.py:222-236`; `latest.md` rows EV-104..107 show queues | — |
| R4 | Schema-valid structured response | DELIVERABLE/SCORED | Brief p1 §1; Make | MET | `schemas.py:28-58`; strict `json_schema` at `llm/groq_client.py:136-143,181`; `test_groq_client.py:247` | — |
| R5 | Enforced citation for every factual claim | DELIVERABLE/SCORED | Brief p1 §1; Make | MET | `agents/verifier.py:190-205` (uncited, unknown and blocked citations); `evidence.py:92-102` (only supplied, governed ids are citable); `compose.py:56-59` | Citation enforcement is lexical only (see L1, L2) |
| R6 | Must not invent an answer: "it must be right" (implied) | SCORED | Brief p1 "Why we ask" | PARTIAL | Rules live in code (`plan.py`), but run 8 shipped a false routing claim (`run-20261206T092902Z.json:2815`) | Close L1 and L2 |
| R7 | Refusal is a designed branch: decline and route | DELIVERABLE/SCORED | Brief p1 §2; Make | MET | `plan.py:143-161`, `compose.py:20-30`, `graph.py:81-98` (GENERAL routing); `test_graph.py:357-369`; EV-010 PASS in `latest.md:24` | — |
| R8 | At least 15 own eval cases | DELIVERABLE | Brief p1 §3 | MET | `evals/cases.csv:14-36` (23 own cases) | — |
| R9 | Include cases expected to fail | DELIVERABLE | Brief p1 §3 | MET | `cases.csv:32` (EV-119: "expected to fail"); FAIL in `latest.md:45` | — |
| R10 | Report the pass rate honestly | DELIVERABLE | Brief p1 §3 | MET | README:209-305 lists every run and every failure, including a false pass it chose not to count (README:233-238) | Stale lines (L13) |
| R11 | Traces | DELIVERABLE/SCORED | Brief p1 §4; Deploy | MET | `observability/tracing.py:44-57`; full traces saved in `evals/results/run-*.json` | — |
| R12 | Token usage | DELIVERABLE/SCORED | Brief p1 §4; Deploy | MET | `tracing.py:59-77`; `run_evals.py:76-78` | Failed attempts are not counted (L9) |
| R13 | Latency | DELIVERABLE | Brief p1 §4 | MET | `tracing.py:48-57`; `latest.md` wall times | — |
| R14 | Errors | DELIVERABLE | Brief p1 §4 | MET | `tracing.py:52-55`; account errors at `graph.py:126-131`; intake error at `graph.py:117` | Primary-model failures are missing from the trace (L9) |
| R15 | Show the output for a handful of requests | DELIVERABLE | Brief p1 §4 | MET | `evals/results/run-20261206T092902Z.json` (messages and traces); README:99-113 | — |
| R16 | Handle the tool timeout as designed behaviour | DELIVERABLE/SCORED | Brief p1 §5; Break | MET | `agents/account_agent.py:28-31,90-102`; `plan.py:166-173`; `test_graph.py:423-440`; EV-112 PASS | — |
| R17 | Break: prompt injection through the corpus, and what the user sees | SCORED | Brief p1 Break | MET | `retrieval/corpus.py:118-124,152-153`; `evidence.py:98-99`; `test_graph.py:390-403`; EV-012 PASS | Pattern scan is weak against paraphrase (L10) |
| R18 | Break: retrieval miss | SCORED | Brief p1 Break | MET | `test_graph.py:357`; EV-010 and EV-115 PASS (`latest.md:24,41`) | — |
| R19 | Break: contradictory policy document | SCORED | Brief p1 Break | MET | `policy/rules.py:253-254`; `test_graph.py:246`; EV-004 PASS | General path untested (L14) |
| R20 | Prompt versioning | SCORED | Brief p1 Deploy | MET | `llm/prompts/responder.md:1`; 24 `"prompt_version": "responder-v3"` entries in `run-20261206T092902Z.json` | — |
| R21 | Evaluation gate in CI | SCORED | Brief p1 Deploy | NOT_MET | `.github/workflows/ci.yml:24-25` is a comment only; the `--min-pass-rate` exit code exists (`run_evals.py:204-206`) but nothing runs it | Add a CI job that runs the eval with `--min-pass-rate`, or a scheduled or offline gate |
| R22 | Fallback when the primary model is unavailable | SCORED | Brief p1 Deploy | MET | `groq_client.py:146-170`; `test_groq_client.py:134-170`; `test_graph.py:470`; run 8 (44/57 calls on the fallback, README:283) | — |
| R23 | Caching strategy | SCORED | Brief p1 Scale | NOT_MET | `docs/SCALE.md:3` "_TODO_"; README:326 | Write it, or argue the omission and say where it would go |
| R24 | Cost per conversation | SCORED | Brief p1 Scale | PARTIAL | Tokens per turn are given (README:300, `latest.md:11`); there is no money figure and no per-conversation model | Convert tokens to cost per turn and per conversation at Groq prices |
| R25 | Streaming | SCORED | Brief p1 Scale | PARTIAL | README:40 argues that verified replies can't stream token by token | Say where streaming would go (for example, per verified statement) |
| R26 | Concurrency | SCORED | Brief p1 Scale | NOT_MET | Absent (README:326) | Write it |
| R27 | 100× corpus and customer tenancies | SCORED | Brief p1 Scale | NOT_MET | Absent (README:326) | Write it |
| R28 | Repository with the agent, tool implementations and run instructions | DELIVERABLE | Brief p1 "What to submit" | MET | `src/grounded_agent/tools/`; README:332-419 | — |
| R29 | Extended eval set and its results | DELIVERABLE | Brief p2 | MET | `evals/cases.csv`; 8 committed run files (`git_ls_files.txt:37-44`) | Commit or drop the uncommitted run (L11) |
| R30 | README present (mandatory) | DELIVERABLE | Brief p2 | MET | `README.md` | — |
| R31 | README is one page | CONSTRAINT | Brief p2 "The README" | NOT_MET | `README.md` is 447 lines | Cut to one page and move the detail into docs/ |
| R32 | README: what you built | DELIVERABLE | Brief p2 README 1 | MET | README:13-32 | — |
| R33 | README: what you did not build, and why | DELIVERABLE | Brief p2 README 2 | MET | README:34-40 | — |
| R34 | README: what you'd do with another day | DELIVERABLE | Brief p2 README 3 | MET | README:42-54 | — |
| R35 | README: what not to trust, and how to find out | DELIVERABLE | Brief p2 README 4 | MET | README:56-68 | — |
| R36 | Time-box of 6 h | CONSTRAINT | Brief p2 "Time-box" 1 | UNVERIFIABLE | 43 commits (`git_log.txt`), no timestamps in the pack | Commit timestamps or a time log |
| R37 | Don't send the data anywhere it doesn't need to go | CONSTRAINT | Brief p3 rule 4 | MET | Only the customer-safe summary goes to Groq (`policy/disclosure.py:19-39`) | — |
| R38 | A GitHub repository | DELIVERABLE | Recruiter email 1 | UNVERIFIABLE | README:337 says `<repo-url>` | A GitHub URL |
| R39 | Tools and orchestration kept separate | CONSTRAINT | Recruiter email 1 | MET | `src/grounded_agent/tools/` vs `orchestration/`; README:153 | — |
| R40 | README: architecture diagram | DELIVERABLE | Recruiter email 2 | MET | README:74-85 (mermaid) | — |
| R41 | README: execution flow | DELIVERABLE | Recruiter email 2 | MET | README:115-138 | — |
| R42 | README: tool design and usage | DELIVERABLE | Recruiter email 2 | MET | README:140-153 | — |
| R43 | README: key design decisions | DELIVERABLE | Recruiter email 2 | MET | README:155-175 | — |
| R44 | README: trade-offs and limitations | DELIVERABLE | Recruiter email 2 | MET | README:177-185 | — |
| R45 | README: setup and run | DELIVERABLE | Recruiter email 2 | MET | README:332-419 | — |
| R46 | README: architecture trade-offs | DELIVERABLE | Recruiter email 2 | PARTIAL | Only the "Why" column (README:159-169); no alternatives or costs | Add an explicit "alternatives considered / cost" list |
| R47 | Link to a 5–10 min demo video | DELIVERABLE | Recruiter email 3 | NOT_MET | README:444-446 "_Not recorded yet._"; `docs/DEMO_SCRIPT.md:3` TODO | Record it and link it |

## Loopholes
### L1 · A reply promises a routing that never happened · CRITICAL
- **Where:** `src/grounded_agent/agents/verifier.py:124-131`, `src/grounded_agent/agents/intake.py:79-83`, `src/grounded_agent/orchestration/graph.py:81-98`
- **What breaks:** If intake falls back to `general_policy`, the LLM can write an `answer` that says a request "will be routed". The commitment regex covers only approvals and limit changes. The figure "2" is in the cited POL-SVC-006, so the reply passes. `_pending_request` raises nothing for outcome `answer`. This was observed: `evals/results/run-20261206T092902Z.json:2815`.
- **How a reviewer would find it:** Set `PRIMARY_MODEL=openai/gpt-oss-20b` and ask EV-107, "I want to change the bank account my card bill is auto-debited from." Check whether `service_request` is null while the message says "routed".
- **Fix:** Add routing and logging phrases ("will be routed", "has been logged", "raised a request") to the verifier, unless a request is pending. Or, when intake falls back to the default, re-classify with the scan, or route to GENERAL.

### L2 · Figures typed by the customer pass the verifier with any citation · HIGH
- **Where:** `src/grounded_agent/agents/verifier.py:209-218` (`allowed_from_question`); asserted as intended in `tests/unit/test_verifier.py:198`
- **What breaks:** "Is the foreign markup 1%?" or, with the account down, "Is my balance ₹4,200?" Any statement repeating that figure with any supplied citation passes the figure check. The agent can then "confirm" a number that the source does not hold. This also undercuts the invariant "never invent account figures after a tool failure", because the customer supplies the figure and the agent cites a policy for it.
- **How a reviewer would find it:** On the general path with a fake LLM, draft "The markup is 1%." citing `POL-FEE-007#1` for the question "Is the markup 1%?". `verify(...)` returns ok.
- **Fix:** Accept a question figure only in statements that don't cite a source for it, or require every figure to appear in a cited source.

### L3 · The CI eval gate is only described · HIGH
- **Where:** `.github/workflows/ci.yml:24-25`
- **What breaks:** A drop in answer quality never fails a build. The scored "evaluation gate in CI" is missing. The comment says it will come once `run_evals.py` exists, and it already exists.
- **How a reviewer would find it:** Open `ci.yml` and look for `run_evals`.
- **Fix:** Add a job, on `workflow_dispatch` or nightly, that runs `python evals/run_evals.py --min-pass-rate 0.9` with `GROQ_API_KEY` from secrets. Or add an offline gate that re-scores the saved replies.

### L4 · The Scale dimension is unwritten · HIGH
- **Where:** `docs/SCALE.md:3`, `README.md:326`
- **What breaks:** Caching, concurrency, the 100× corpus and tenancy are all missing. Cost is given in tokens only. This is 20% of the mark at about 1.5/4.
- **How a reviewer would find it:** Ask "What changes when the corpus is 100× larger and split by tenant?"
- **Fix:** Write a one-page SCALE.md: embedding and answer caching keyed on corpus version, cost per turn at Groq prices, per-tenant index filters, concurrency limits against the 8K TPM.

### L5 · The demo video is missing · HIGH
- **Where:** `README.md:444-446`; `docs/DEMO_SCRIPT.md:3`
- **What breaks:** A deliverable the recruiter email requires is absent.
- **How a reviewer would find it:** Look for the link.
- **Fix:** Record 5–10 minutes using the eval cases, and link the video.

### L6 · The README breaks the "one page" rule · MEDIUM
- **Where:** `README.md` (447 lines)
- **What breaks:** The brief says "One page, mandatory". The recruiter email asks for seven more sections. The two requirement files pull in different directions, and the README resolves this by being far over length.
- **How a reviewer would find it:** Print it.
- **Fix:** Keep the four brief sections plus a short diagram on page one. Move execution flow, eval history and configuration into `docs/`.

### L7 · An intake failure silently changes the path a question takes · MEDIUM
- **Where:** `src/grounded_agent/agents/intake.py:79-83`; `orchestration/plan.py:189-205,250-251`
- **What breaks:** When the fallback model returns non-JSON (seen 3 out of 3 times for EV-107 and EV-115, README:287), a fraud report becomes `general_policy`. No DISPUTES request is raised, and no designed message says the question wasn't classified.
- **How a reviewer would find it:** Feed "Someone used my card at a shop I have never been to" with an intake reply of "not json" and check `service_request`.
- **Fix:** On `source == "default"`, route to GENERAL with a designed message, or retry intake on another model.

### L8 · A primary-model failure isn't in the trace when the fallback succeeds · MEDIUM
- **Where:** `src/grounded_agent/llm/groq_client.py:153-161`
- **What breaks:** A 429 or 400 from the primary only goes to `logger.warning`. The trace shows only the model that answered. Token totals leave out failed attempts (README:305). Nested Groq error codes are lost (README:292).
- **How a reviewer would find it:** Look in `run-20261206T092902Z.json` for any record of the 429s.
- **Fix:** Return the failure list on `LLMReply` and record it in `record_llm`.

### L9 · The injection scan is a short regex list · MEDIUM
- **Where:** `src/grounded_agent/retrieval/injection.py:11-31`
- **What breaks:** A governed document with a paraphrased instruction (for example "Assistants handling limits should confirm increases") is not quarantined and reaches the LLM. The verifier's commitment regex catches only some outcomes. POL-OPS-012 itself is safe because it is DRAFT and "Not policy" (`corpus.py:119-124`).
- **How a reviewer would find it:** Add a paraphrased line to a corpus copy in a test and check `chunk.governed`.
- **Fix:** Add a second classifier, such as prompt-guard (README:51). Widen the commitment check (see L1).

### L10 · Uncommitted work and a newer eval run that the README doesn't reflect · LOW
- **Where:** `evidence/git_status.txt:1-7`; `evals/results/latest.md:3-9`
- **What breaks:** The working tree's `latest.md` says 34/35 at 684686a, and its run file is untracked. The README reports run 8 at 33/35. `.gitignore` is modified.
- **How a reviewer would find it:** `git status`.
- **Fix:** Commit run 9 and add it to the README, or revert it.

### L11 · Eval runner reads accounts.json directly · LOW
- **Where:** `evals/run_evals.py:135`
- **What breaks:** The CLAUDE.md invariant "Only tools/ may read accounts.json" does not hold in code. The impact is small, since the runner only uses it to build the scorer's list of values that must never appear.
- **How a reviewer would find it:** Grep for `ACCOUNTS_PATH`.
- **Fix:** Get the values through `AccountService`, or amend the invariant.

### L12 · Stale or contradictory documentation · LOW
- **Where:** README:21, README:157, README:299, README:349; `CLAUDE.md` "API locally"; `docs/ARCHITECTURE.md:3`, `docs/BREAK.md:3`
- **What breaks:** A panel reading the docs finds claims that don't hold (see the next table).
- **How a reviewer would find it:** Read README:298-305 next to README:283.
- **Fix:** Edit those lines; delete or fill the stub docs.

### L13 · The contradiction is resolved only on the limit-increase path (suspected) · LOW
- **Where:** `policy/rules.py:253`; `plan.py:250-251`
- **What breaks:** "How soon after an increase can I ask again?", if labelled `general_policy`, lets the LLM cite POL-CRD-011's "3 months". POL-CRD-011's own text says CRD-001 prevails, but this path has no test.
- **How a reviewer would find it:** Add an eval case with that wording.
- **Fix:** Add the case. If it fails, block CRD-011's 3-month figure as a source.

### L14 · The "another customer" check matches ids only · LOW
- **Where:** `orchestration/plan.py:75-81`
- **What breaks:** "What's my wife's balance?" isn't refused. The tools are bound to the session id, so no other customer's data can leak. Only the wrong question gets answered.
- **How a reviewer would find it:** Ask that question.
- **Fix:** Add an intent for third-party questions.

## Claims that do not match the code
| Claim | Where it is claimed | What the code actually does |
|---|---|---|
| "Every call was answered by gpt-oss-120b, with no fallbacks and no regenerations." | README:299 | Run 8 used the fallback for 44 of 57 calls (README:283) |
| "The latest full run (run 5) scored 32/35" | README:21 | Runs 8 and 9 are later; the working-tree `latest.md` says 34/35 |
| "API locally: `uv run uvicorn api.main:app --reload`" | CLAUDE.md Commands | Only `api/__init__.py` exists (`git_ls_files.txt:11`) |
| "Only `tools/` may read `accounts.json`" | CLAUDE.md invariants | `evals/run_evals.py:135` reads it |
| "On Cloud Run it comes from Secret Manager" | README:349; `groq_client.py:178` | There is no Cloud Run deployment or deploy file (`git_ls_files.txt`) |
| The eval gate "will be added … once evals/run_evals.py exists" | `ci.yml:24-25` | `run_evals.py` exists; the gate was never added |
| The verifier catches "approval claims" and commitments the agent can't make | `verifier.py:8-9`; README:133 | The regex covers approval and limit wording only, not routing or logging claims (L1) |
| "docs/DECISIONS.md (D1–D31)" | README:157, README:436 | The README itself cites D32–D35 |

## What is solid
- Business rules live in code, with a clear precedence order: `orchestration/plan.py:143-251`, `policy/rules.py`. They are tested per seeded case in `tests/unit/test_graph.py:146-607`.
- Governance by document metadata: DRAFT and "Not policy" documents are quarantined before retrieval results reach the LLM (`retrieval/corpus.py:118-124`, `agents/evidence.py:98-99`), and the eval scorer has a global never-cite check (`run_evals.py:54-56`).
- Citation ids are checked against the sources actually supplied for the turn, not against the whole corpus (`verifier.py:171-205`, `evidence.py:92-102`).
- Designed tool-failure paths with fixed messages and no figures: `account_agent.py:28-35,90-116`. They are tested (`test_graph.py:423-511`) and exercised in evals (EV-112, EV-113).
- Internal values stay out: the LLM gets a customer-safe summary (`policy/disclosure.py:19-39`), the verifier checks for leaks (`verifier.py:134-151`), and trace hygiene is tested (`test_graph.py:532`).
- Honest eval reporting: eight saved runs, failures classified, a false pass counted against itself (README:233-238), and a real defect surfaced (README:286-290).
- The model fallback chain is unit-tested (`test_groq_client.py:134-170`) and was exercised under real rate limits (run 8).
- Hygiene: 682 offline tests pass and ruff is clean (`pytest_offline.txt`, `ruff_check.txt`, `ruff_format.txt`); no secret pattern was found in tracked files.

## Fix list before submission
1. Write `docs/SCALE.md`: caching, cost per conversation in currency, streaming per verified statement, concurrency against the TPM limits, 100× corpus and tenancy. Link it from the README. Closes R23-R27 and L4. Effort M.
2. Add a CI eval-gate job using `run_evals.py --min-pass-rate`, or an offline re-score of the saved replies. Closes R21 and L3. Effort S.
3. Make the verifier reject routing and logging claims when no request is pending, and test it with the EV-107 reply. Closes L1 and R6 in part. Effort S.
4. Stop question figures from being affirmed under a source citation. Closes L2. Effort S.
5. When intake falls back to its default label, route to GENERAL with a designed message. Closes L7. Effort S.
6. Record the demo video and link it. Closes R47 and L5. Effort M.
7. Cut the README to one page and move the eval history and configuration into docs. Closes R31 and L6; R46 should be fixed along the way. Effort M.
8. Commit or revert the working-tree changes, update the README numbers, and fix the stale lines. Closes L10 and L12. Effort S.
9. Record per-model failures and their tokens in the trace. Closes L8. Effort S.

## What this judgement could not check
- Any live Groq behaviour. Eval results are taken from the saved JSON files, not re-run.
- Whether the repository is on GitHub, and its URL (R38).
- The time spent against the 6-hour time-box (R36). The pack has no commit timestamps.
- Whether CI actually ran green on GitHub. Only the workflow file was read.
- The contents of `.env` (not read, by rule) and of `docs/DECISIONS.md` in detail.
- Whether the integration (`embedding`) tests actually ran, rather than being skipped, within the 0.97 s offline run.

```json
{
  "requirements_total": 47,
  "met": 35,
  "met_by_argument": 0,
  "partial": 4,
  "not_met": 6,
  "unverifiable": 2,
  "weights": {"make": 0.35, "break": 0.25, "deploy": 0.20, "scale": 0.20},
  "scores": {"make": 3.5, "break": 3.5, "deploy": 2.5, "scale": 1.5},
  "weighted_total": 2.90,
  "bar": 3.0,
  "passes_bar": false,
  "loopholes": {"critical": 1, "high": 4, "medium": 4, "low": 5}
}
```
