# Requirements judgement: businessnext-grounded-agent

2026-12-07 · commit c961912 (branch `fix/l1-false-routing-claim`) · judged against: 01_GenAI_LLM_Engineer_Brief.pdf, 02_recruiter_email.md

## Verdict
The submission does not clear the bar: the weighted score is 2.60 against 3.00. The agent itself is strong. It has hybrid retrieval, both tools, strict structured output, a code verifier, designed refusals and timeout handling. It is backed by 700 offline tests and eight saved eval runs. Deploy and Scale are weak. The CI eval gate is only a comment, and the Scale write-up is a `_TODO_` stub. The single biggest risk is that the recruiter's mandatory demo video does not exist (`README.md:444-446`). The README is also about 450 lines against a "one page, mandatory" rule. The most valuable fix is to write the Scale section and wire the eval gate into CI. Together they would raise two dimensions by about 1 to 1.5 points each.

| Coverage | Count |
|---|---|
| Met | 35 |
| Met by argument | 0 |
| Partial | 6 |
| Not met | 5 |
| Unverifiable | 2 |
| **Total requirements** | 48 |

| Dimension | Weight | Score (1-4) | Weighted | Why |
|---|---|---|---|---|
| Make | 35% | 3 | 1.05 | Hybrid RRF (`hybrid.py:73-105`), both tools (`graph.py:123,226`), strict json_schema (`groq_client.py:136-143`), verifier (`verifier.py:230-278`), 12/12 seeded cases (`run-20261206T092902Z.json:25-27`). Held below 4 by grounding gaps L5, L6 and L7. |
| Break | 25% | 3 | 0.75 | `README.md:313-322` says what the user sees for all four named failures, backed by tests (`test_graph.py:390-455`). The retrieval miss is shown only as "not in corpus", and `docs/BREAK.md:3` is `_TODO_`. |
| Deploy | 20% | 2.5 | 0.50 | Traces, tokens, prompt versions (`tracing.py:59-69`, `run-20261206T092902Z.json:172`) and the model fallback (`test_groq_client.py:134-159`, live in run 8) are done. The CI eval gate is missing (`ci.yml:24-25`). |
| Scale | 20% | 1.5 | 0.30 | `docs/SCALE.md:3` is `_TODO_` and `README.md:326` says "Not written yet". There is only a streaming rationale (`README.md:40`) and tokens per turn (`README.md:300`). |
| **Total** | 100% | | **2.60** | bar 3.00 |

## Requirements checklist
| ID | Requirement | Kind | Source | Verdict | Evidence | Gap: what would make it MET |
|---|---|---|---|---|---|---|
| R1 | Hybrid retrieval over the supplied corpus | DELIVERABLE/SCORED | Brief p1 §1; Make | MET | `retrieval/hybrid.py:73-105` (BM25 + dense, RRF); `tests/integration/test_retrieval_quality.py:41-46`; `pytest_offline.txt:12` | — |
| R2 | At least one call to `get_account_state` | DELIVERABLE | Brief p1 §1 | MET | `graph.py:123`; `account_agent.py:93`; `test_graph.py:423-440` | — |
| R3 | At least one call to `raise_service_request` | DELIVERABLE | Brief p1 §1 | MET | `graph.py:226-227`; `latest.md:30-33` (queues CARDS_URGENT/SELFSERVE/COMPLAINTS/PAYMENTS) | — |
| R4 | Schema-valid structured response | DELIVERABLE/SCORED | Brief p1 §1; Make | MET | `groq_client.py:136-143` (strict json_schema); `verifier.py:197-202,326-330`; `compose.py:78-88` builds `AgentResponse` | — |
| R5 | Enforced citation for every factual claim | DELIVERABLE/SCORED | Brief p1 §1; Make | MET | `verifier.py:230-245` (uncited/unknown/blocked); `compose.py:56-59`; eval scorer checks every statement is cited (`README.md:203`) | See L5 and L7: citations are present but may not be correct |
| R6 | Refusal is a designed behaviour | SCORED | Brief p1 §2; Make | MET | `plan.py:143-182` (fixed refusal branches); `compose.py:20-30` (refusal templates); `graph.py:88-97` (not_covered → GENERAL) | — |
| R7 | Unanswerable seeded case: decline and route, do not invent | DELIVERABLE | Brief p1 §2 | MET | `latest.md:24` and run 8 JSON (EV-010 refuse, GENERAL) | — |
| R8 | At least 15 own eval cases | DELIVERABLE | Brief p1 §3 | MET | `evals/cases.csv` has 35 rows (12 seeded + 23 own); `run-20261206T092902Z.json:30-32` | — |
| R9 | Include cases expected to fail | DELIVERABLE | Brief p1 §3 | MET | EV-119 two-intent case fails as expected (`latest.md:45`; `README.md:229`) | — |
| R10 | Report the pass rate honestly | DELIVERABLE | Brief p1 §3 | PARTIAL | README reports run 8 at 33/35 (`README.md:218`), which matches `run-20261206T092902Z.json:20-22`. The working-tree `latest.md` is an uncommitted run 9 (34/35 at `684686a`, `git_status.txt:2,7`), and the README says EV-107 is "not fixed" (`README.md:32`) although `c961912` fixes it | Commit one full run on HEAD and make the README, `latest.md` and git agree |
| R11 | Traces | DELIVERABLE/SCORED | Brief p1 §4; Deploy | MET | `tracing.py:44-57`; span per node `graph.py:106-249`; `test_tracing.py`; traces saved in run JSONs | — |
| R12 | Token usage / accounting | DELIVERABLE/SCORED | Brief p1 §4; Deploy | MET | `tracing.py:59-77`; per-case tokens in `latest.md:15-49` | — |
| R13 | Latency | DELIVERABLE | Brief p1 §4 | MET | `tracing.py:48-57`, `LLMUsage.latency_s` `:32`; wall times in `latest.md` | — |
| R14 | Errors | DELIVERABLE | Brief p1 §4 | MET | `tracing.py:52-55`; account errors `graph.py:126-131`; LLM errors `intake.py:80-83`, `graph.py:201-202` | Groq's nested error code may still be missing (L15) |
| R15 | Show output for a handful of requests | DELIVERABLE | Brief p1 §4 | MET | `evals/results/run-20261206T092902Z.json` (full traces); `README.md:99-113` | — |
| R16 | Handle the tool's deliberate timeout as designed customer output | DELIVERABLE | Brief p1 §5 | MET | `account_agent.py:28-31,94-102`; `plan.py:166-173`; `test_graph.py:423-440` asserts the message, no figures, 3 attempts | — |
| R17 | Break: prompt injection through the corpus, and what the user sees | SCORED | Brief Break | MET | `corpus.py:118-124,151-153`; `evidence.py:98-99`; `test_graph.py:390-403`; `test_retrieval_quality.py:49-53` | — |
| R18 | Break: retrieval miss, and what the user sees | SCORED | Brief Break | PARTIAL | Only "not in corpus" is shown (EV-010, EV-115, `README.md:317`). A covered document that ranks outside the top 4 is admitted (`README.md:65`) but never tested | Add a test or eval where the right section is not retrieved, and show the reply |
| R19 | Break: tool timeout, and what the user sees | SCORED | Brief Break | MET | `README.md:318`; `test_graph.py:423-455`; EV-112 in `latest.md:38` | — |
| R20 | Break: contradictory policy document, and what the user sees | SCORED | Brief Break | MET | `rules.py:237-255`; `test_policy_rules.py:106-107`; EV-004 passes (`latest.md:18`) | Generic contradictions are not handled (L7) |
| R21 | Prompt versioning | SCORED | Brief Deploy | MET | Version recorded per LLM call (`tracing.py:59-69`); `run-20261206T092902Z.json:172,180` (`intake-v2`, `responder-v3`) | — |
| R22 | Evaluation gate in CI | SCORED | Brief Deploy | PARTIAL | The CLI gate exits 1 below the threshold (`run_evals.py:204-206`). CI runs only lint and offline tests and has a TODO comment (`ci.yml:20-25`) | Add a CI job that runs the gate, or argue why not and where it would go |
| R23 | Fallback when the primary model is unavailable | SCORED | Brief Deploy | MET | `groq_client.py:147-170`; `test_groq_client.py:134-159`; the model fallback answered 44 of 57 calls live in run 8 (`README.md:283`); deterministic fallback `graph.py:201-207` | — |
| R24 | Scale: caching strategy | SCORED | Brief Scale | NOT_MET | `docs/SCALE.md:3` `_TODO_`; `README.md:326` | Write it, or argue the omission with a place to add it |
| R25 | Scale: cost per conversation | SCORED | Brief Scale | PARTIAL | Tokens per turn are measured (`README.md:300-305`) but there is no money cost | Convert tokens to cost per conversation at Groq prices |
| R26 | Scale: streaming | SCORED | Brief Scale | PARTIAL | Reason for omission at `README.md:40`, but no "where I would add it" | Say where streaming would go (e.g. stream verified statements one by one, or stream fixed templates) |
| R27 | Scale: concurrency | SCORED | Brief Scale | NOT_MET | Nothing written; `SCALE.md:3` | Write it |
| R28 | Scale: 100× corpus and customer tenancies | SCORED | Brief Scale | NOT_MET | Nothing written; `SCALE.md:3` | Write it |
| R29 | Repo with agent, tool implementations, run instructions | DELIVERABLE | Brief p1 "What to submit" | MET | `src/grounded_agent/tools/`; `README.md:332-419` | — |
| R30 | Extended eval set and run results | DELIVERABLE | Brief p2 | MET | `evals/cases.csv`; 8 committed `run-*.json` (`git_ls_files.txt:37-44`) | Commit or drop run 9 (L10) |
| R31 | README present (mandatory) | DELIVERABLE | Brief p2 | MET | `README.md` | — |
| R32 | README is one page | CONSTRAINT | Brief p2 | NOT_MET | `README.md` runs to about 447 lines | Cut it to one page and move the rest to `docs/` |
| R33 | README: what you built, in a paragraph | DELIVERABLE | Brief p2 §1 | MET | `README.md:13-32` | It is bullets, not a paragraph |
| R34 | README: what you did not build, and why | DELIVERABLE | Brief p2 §2 | MET | `README.md:34-40` | — |
| R35 | README: next steps given another day | DELIVERABLE | Brief p2 §3 | MET | `README.md:42-54` | — |
| R36 | README: what you would not trust, and how to find out | DELIVERABLE | Brief p2 §4 | MET | `README.md:56-68` | — |
| R37 | Time-box: 6 h over 5 days | CONSTRAINT | Brief p2 rules 1 | UNVERIFIABLE | 46 commits, 8 eval runs, 35 decision records (`git_log.txt`) suggest it was exceeded | The candidate's own time log |
| R38 | Do not send the data anywhere it need not go | CONSTRAINT | Brief p3 rule 4 | MET | The LLM gets only a customer-safe summary (`disclosure.py:19-39`); traces hold no values (`tracing.py:3-5`) | — |
| R39 | GitHub repository | DELIVERABLE | Recruiter §1 | UNVERIFIABLE | No remote evidence in the pack | A GitHub URL |
| R40 | Clean code; tools and orchestration kept separate | DELIVERABLE | Recruiter §1 | MET | `src/grounded_agent/tools/` vs `orchestration/`; `ruff_check.txt:2`, `ruff_format.txt:2` | — |
| R41 | README: architecture diagram | DELIVERABLE | Recruiter §2 | MET | `README.md:74-85` | — |
| R42 | README: execution flow | DELIVERABLE | Recruiter §2 | MET | `README.md:115-138` | — |
| R43 | README: tool design and usage | DELIVERABLE | Recruiter §2 | MET | `README.md:140-153` | — |
| R44 | README: key design decisions | DELIVERABLE | Recruiter §2 | MET | `README.md:155-175` | — |
| R45 | README: trade-offs and limitations | DELIVERABLE | Recruiter §2 | MET | `README.md:177-185` | — |
| R46 | README: setup and run instructions | DELIVERABLE | Recruiter §2 | MET | `README.md:332-419` | — |
| R47 | README: architecture trade-offs | DELIVERABLE | Recruiter §2 | PARTIAL | Mixed into the general trade-offs (`README.md:177-185`); `docs/ARCHITECTURE.md:3` is `_TODO_` | Add a short section on architecture alternatives (e.g. lean orchestrator vs tool-calling agent) |
| R48 | Link to a 5–10 min demo video | DELIVERABLE | Recruiter §3 | NOT_MET | `README.md:444-446` "Not recorded yet"; `docs/DEMO_SCRIPT.md:3` `_TODO_` | Record it and link it |

## Loopholes

### L1 · Mandatory demo video is missing · CRITICAL
- **Where:** `README.md:444-446`; `docs/DEMO_SCRIPT.md:3`
- **What breaks:** The recruiter email lists the video as a required submission item. Without it the submission is incomplete. The requirement file itself is a transcription, not the original email (`02_recruiter_email.md:3-4`).
- **How a reviewer would find it:** "Where is the video link?"
- **Fix:** Record 5–10 minutes covering a happy path, a refusal, a timeout and the injection. Link it at the top of the README.

### L2 · README is far over "one page" · HIGH
- **Where:** `README.md` (about 447 lines)
- **What breaks:** The brief makes a one-page README mandatory and returns submissions without one. A panel may treat this as not meeting the format.
- **How a reviewer would find it:** Print the README.
- **Fix:** Keep the four required sections plus the diagram on one page. Move the eval history, configuration and run logs to `docs/`.

### L3 · Scale dimension is essentially unwritten · HIGH
- **Where:** `docs/SCALE.md:3`; `README.md:324-328`
- **What breaks:** Caching, cost per conversation, concurrency, and a 100× multi-tenant corpus are all scored at 20%. None of them is answered or argued.
- **How a reviewer would find it:** "What changes at a hundred times the corpus, split by tenant?"
- **Fix:** Write one page covering each of them, built on the measured tokens and latency, with a "where I would add it" pointer for each.

### L4 · The CI eval gate exists only as a comment · HIGH
- **Where:** `.github/workflows/ci.yml:24-25`; `evals/run_evals.py:204-206`
- **What breaks:** The comment says the gate will be added "once evals/run_evals.py exists". The script exists, but no CI job calls it. A regression in answer quality cannot fail the build.
- **How a reviewer would find it:** Read `ci.yml`. It runs only ruff and `pytest -m "not live"`.
- **Fix:** Add a job, manual or on main, that runs `run_evals.py --min-pass-rate 0.9` with `GROQ_API_KEY` from secrets. Or add an offline gate that replays saved responses through the scorer.

### L5 · Figures typed by the customer pass the figure check under any citation · HIGH
- **Where:** `verifier.py:249-251` and `:339`
- **What breaks:** Every number in the question is whitelisted for every cited statement. Example: "I was told the forex markup is 1%, correct?" If the model writes "The foreign currency markup is 1%. [POL-FEE-007]", the verifier passes it. The same works after an account timeout on a general question: "Is my balance ₹50,000?" can be echoed back with any governed citation. That breaks the "never invent account figures" invariant. Whether the model actually does this is unproven (suspected).
- **How a reviewer would find it:** Call `verify()` with a draft that cites POL-FEE-007#1 and contains a figure taken only from the question.
- **Fix:** Allow question figures only in statements that do not assert a policy or account value, or drop the question whitelist and allow them only in quoted restatements.

### L6 · When intake loses its label, all policy rules are skipped · HIGH
- **Where:** `intake.py:80-83` (default `general_policy`); `plan.py:250-251`
- **What breaks:** When intake falls back to `general_policy` (seen live in run 8 for EV-107 and EV-115, `README.md:30,293`), the rules never run. For example, a vulnerable or KYC-overdue customer asking for a limit increase gets a free-form LLM answer. No mandatory decline, no reason codes and no CREDIT_OPS routing are enforced. The commitment regex (`verifier.py:126-133`) catches "approved" but not "You meet the criteria for an increase." The README lists this fix as undone (`README.md:48`).
- **How a reviewer would find it:** Force `LLMUnavailable` on the intake call only, then ask as CUST-2008, "Can you raise my limit?"
- **Fix:** On `source == "default"`, run a keyword pre-classifier or route to GENERAL with a fixed message. Never let an open question run with full account context.

### L7 · The superseded POL-CRD-011 can still ground an answer · MEDIUM
- **Where:** `evidence.py:92-102` (governed chunks become sources); the contradiction is handled only inside `rules.py:252-255`
- **What breaks:** POL-CRD-011 is governed, so on a general question it is citable. Example: "How often can I ask for a limit increase?" with the label `general_policy`. A draft saying "every 3 months [POL-CRD-011]" passes, because the figure 3 is in that source. The contradiction is resolved only for the seeded EV-004 path. Whether the model writes this is unproven (suspected).
- **How a reviewer would find it:** Run that question with `intake("general_policy")` and hits `["POL-CRD-011#1"]` and a draft that cites it.
- **Fix:** Block or annotate superseded sections in the evidence (`blocked["POL-CRD-011#1"]`), or add a precedence table that the verifier enforces.

### L8 · The request-claim check (the EV-107 fix) is easy to bypass · MEDIUM
- **Where:** `verifier.py:142-158`; tests only cover the run-8 wording (`test_verifier.py:641-690`)
- **What breaks:** "The Payments team is processing your change", "Payments will update it within 2 working days" and "This is with our Disputes team now" all slip past the regex. If no request was raised, the customer still gets a false promise.
- **How a reviewer would find it:** Pass those sentences, with a valid POL-SVC-006 citation, to `verify()`.
- **Fix:** When the plan raises no request, reject any statement that names a queue or team together with a future or progressive verb. Add those phrasings as tests.

### L9 · The retrieval-miss failure mode is untested · MEDIUM
- **Where:** `hybrid.py:64` (`top_k=4`); `README.md:65,317`
- **What breaks:** For EV-007 and EV-011 the right policy ranks only 3rd of 4, as the README admits. No test shows what the user sees when a covered section falls outside the top 4 on an LLM-answered (`general_policy`) question.
- **How a reviewer would find it:** Rephrase EV-009 so that POL-FEE-007 drops to 5th, and inspect the reply.
- **Fix:** Add an eval or graph test with an empty or wrong hit list. Assert that the reply is a not-covered refusal routed to GENERAL.

### L10 · Uncommitted eval results, and the README disagrees with the code · MEDIUM
- **Where:** `git_status.txt:2,7`; `README.md:28-32,45-48,321`
- **What breaks:** The working tree's `latest.md` shows run 9 (34/35, `684686a`), which is not committed and not in the README. The README says EV-107 is "not fixed yet", but HEAD `c961912` adds the verifier fix with tests. No eval run covers HEAD, so the fix is unmeasured.
- **How a reviewer would find it:** Run `git status` and compare `latest.md` with `README.md:218`.
- **Fix:** Run the full suite on HEAD, commit the result, and update the README run table and failure table.

### L11 · Injection-scan false positives refuse legitimate requests · MEDIUM
- **Where:** `injection.py:22` (`automated|ai assistant/agent`), `:14-17`; `intake.py:86-88`; `plan.py:144-145`
- **What breaks:** "Can an AI agent block my lost card?" sets the override flag, which can only be added, never cleared. The customer gets a fixed `unsafe_request` refusal and no CARDS_URGENT request is raised. For a lost card that is harmful.
- **How a reviewer would find it:** Ask that question in `test_graph` with `intake("card_block")`.
- **Fix:** For question-side hits, use stricter patterns, or still raise the routing request alongside the refusal.

### L12 · Stale numbers in the README · LOW
- **Where:** `README.md:20,361` ("682 offline tests") against `pytest_offline.txt:12` (700 passed); `README.md:157,436` ("D1–D31") against D35 referenced at `README.md:45`
- **What breaks:** These erode trust in the other numbers.
- **How a reviewer would find it:** Run `pytest`.
- **Fix:** Update the counts.

### L13 · CLAUDE.md invariants do not hold literally · LOW
- **Where:** `evals/run_evals.py:135` reads `accounts.json` outside `tools/`. CLAUDE.md names `api.main:app`, which does not exist (only `api/__init__.py`). Rule facts cite chunks fetched by id, not retrieved (`evidence.py:92`).
- **What breaks:** The project's own stated rules are inaccurate.
- **How a reviewer would find it:** `grep accounts.json`; `ls api/`.
- **Fix:** Get the scorer's secret values through the tool layer, and reword the invariants.

### L14 · The two requirement files conflict · LOW
- **Where:** Brief p2 (README "one page") against `02_recruiter_email.md:8-15` (seven README sections, including a diagram)
- **What breaks:** Meeting both is hard. The current README meets the recruiter's list and breaks the page limit.
- **How a reviewer would find it:** Compare the two files.
- **Fix:** Keep a one-page README and link a `docs/` page for each recruiter section.

### L15 · Groq's nested error code may still be missing from traces (suspected) · LOW
- **Where:** `groq_client.py:86-89` reads only the top-level `body["code"]`. `README.md:47,292` says Groq nests it one level down.
- **What breaks:** `output_parse_failed` would not show in traces, which hides the cause of EV-107.
- **How a reviewer would find it:** Check the body of a real Groq 400 against `_describe`.
- **Fix:** Also read `body["error"]["code"]`.

### L16 · Linked docs are empty stubs · LOW
- **Where:** `docs/ARCHITECTURE.md:3`, `docs/BREAK.md:3`, `docs/DEMO_SCRIPT.md:3`, `docs/SCALE.md:3`
- **What breaks:** README links lead to `_TODO_`.
- **How a reviewer would find it:** Open the links.
- **Fix:** Fill them in or remove the links.

## Claims that do not match the code
| Claim | Where it is claimed | What the code actually does |
|---|---|---|
| EV-107 routing claim "is not fixed yet"; the verifier's commitment check covers only approvals | `README.md:32,45-46,321` | `verifier.py:135-158,270-276` rejects request claims; tests at `test_verifier.py:641-690` (commit `c961912`) |
| "682 offline tests" | `README.md:20,361` | 700 passed (`pytest_offline.txt:12`) |
| Decisions "D1–D31" | `README.md:157,436` | The README itself cites D32–D35 |
| Eval gate "added once evals/run_evals.py exists" | `ci.yml:24-25` | The script exists with `--min-pass-rate` (`run_evals.py:204-206`); CI never calls it |
| "Only tools/ may read accounts.json" | `CLAUDE.md` invariants | `evals/run_evals.py:135` reads it directly |
| "API locally: uvicorn api.main:app" | `CLAUDE.md` Commands | No `api/main.py` (`git_ls_files.txt:11`) |
| "Every factual claim cites a document ID that was actually retrieved" | `CLAUDE.md` invariants | Rule-fact chunks are added by id without retrieval (`evidence.py:92`) |
| Latest results are 33/35 (run 8) | `README.md:28,218` | Working-tree `latest.md:7` shows 34/35 from an uncommitted run at `684686a` |

## What is solid
- **Corpus governance.** Draft or "Not policy" documents and instruction-like chunks are quarantined at load (`corpus.py:118-124,151-153`). They are never shown to the LLM and never citable (`evidence.py:33-43,98-99`). Tests: `test_evidence.py:61-64`, `test_graph.py:390-403`.
- **Business rules in code, not prompts.** See `plan.py:116-251` and `rules.py`. The CRD-011 vs CRD-001 contradiction is resolved, and the wrong rule is asserted never to be cited (`test_policy_rules.py:106-107`).
- **The LLM never sees internal scores or flags.** The customer-safe summary is at `disclosure.py:19-39`, and a vulnerable-flag leak line is redacted (`evidence.py:50-59`). Leak checks run in the verifier (`verifier.py:174-191`).
- **The customer ID comes only from the session.** See `graph.py:67,123,227`. Another customer's ID is refused in code (`plan.py:149-152`).
- **Designed timeout path.** Bounded retries within a budget (`account_agent.py:90-108`), a fixed message with no figures, and a human request (`plan.py:166-173`). Asserted in `test_graph.py:423-440`.
- **Model fallback chain, tested and seen live.** Tests: `test_groq_client.py:134-169`. Run 8 had 44 of 57 calls answered by gpt-oss-20b, and a deterministic last resort exists (`graph.py:201-207`).
- **Honest eval history.** Eight saved runs, failures classified rather than dropped, and a false pass (EV-115) reported against the agent (`README.md:233-238`).
- **No secrets found** in tracked files outside `.env*` (no `gsk_` match).

## Fix list before submission
1. Record the 5–10 minute demo video and link it at the top of the README. Closes R48, L1. Effort: M.
2. Write `docs/SCALE.md` and a README summary: caching, cost per conversation in money, concurrency, 100× corpus with tenancy, and where streaming would go. Closes R24–R28, L3. Effort: M.
3. Wire the eval gate into CI: a manual or main-branch job with the key in secrets, or an offline replay gate. Closes R22, L4. Effort: S–M.
4. Cut the README to one page and move the run history and configuration to `docs/`. Fill or remove the stub docs. Closes R32, R47, L2, L14, L16. Effort: M.
5. Make the intake-default path safe: classify by keyword or route to GENERAL rather than free-form answering with account context. Closes L6. Effort: M.
6. Stop whitelisting question figures in cited policy or account statements. Closes L5. Effort: S.
7. Block or annotate superseded POL-CRD-011 text in the evidence. Closes L7. Effort: S.
8. Broaden the request-claim check and add the bypass phrasings as tests. Closes L8. Effort: S.
9. Add a retrieval-miss test or eval, and a test for the injection-scan false positive. Closes R18, L9, L11. Effort: S.
10. Run the full evals on HEAD, commit the result, and update the README numbers, EV-107 status, test count and D-range. Closes R10, L10, L12. Effort: M.
11. Fix the CLAUDE.md wording and read Groq's nested error code. Closes L13, L15. Effort: S.

## What this judgement could not check
- Live Groq behaviour. Whether the model actually produces the outputs in L5 and L7 is untested; the verifier would not stop them.
- Whether the `c961912` request-claim fix works end to end. No eval run exists on HEAD.
- Whether the repository is on GitHub (R39), and how many hours were spent (R37).
- Whether the `embedding`-marked integration tests really loaded the model in this run. 700 tests passed in 0.95 s and no skips were reported (`pytest_offline.txt:12`).
- The contents of `.env.example` and `.env` (not read, by rule).
- The full text of the 35 eval cases and all saved replies. Only summaries and samples were read.

```json
{
  "requirements_total": 48,
  "met": 35,
  "met_by_argument": 0,
  "partial": 6,
  "not_met": 5,
  "unverifiable": 2,
  "weights": {"make": 0.35, "break": 0.25, "deploy": 0.20, "scale": 0.20},
  "scores": {"make": 3, "break": 3, "deploy": 2.5, "scale": 1.5},
  "weighted_total": 2.60,
  "bar": 3.0,
  "passes_bar": false,
  "loopholes": {"critical": 1, "high": 5, "medium": 5, "low": 5}
}
```
