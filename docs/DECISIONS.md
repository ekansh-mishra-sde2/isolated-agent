# Design decisions

Short records of each decision: context, choice, and what it costs. Newest last.

## D1. Lean orchestrator instead of LLM-per-agent
- **Context:** A regulated domain, a 6-hour time-box, and a requirement that decisions be explainable and testable.
- **Decision:** A LangGraph `StateGraph` with seven nodes. Only Intake and Responder call the LLM. Rules, verification, tool calls and routing are deterministic code.
- **Cost:** It is less flexible for open-ended questions, and new intents need code. That is acceptable, because an unhandled intent should refuse and route anyway.

## D2. Groq as the only provider
- **Context:** Groq is the only API key available.
- **Decision:** A primary Groq model, then a secondary Groq model, then a deterministic "route to a human" template.
- **Cost:** There is no protection against a full Groq outage. A cross-provider fallback is the first item in "what I'd do next".
- **Open:** The model IDs, `json_schema` support and rate limits are confirmed in the spike (D6).

## D3. Tool calls and structured output in separate steps
- **Context:** Groq does not support structured outputs (`json_schema`) and tool use in the same request.
- **Decision:** Tools are called by deterministic nodes. The Responder makes a single structured-output call with no tools.
- **Cost:** The model cannot decide to fetch more data mid-answer. It is a fixed pipeline.

## D4. fastembed (ONNX) for dense retrieval
- **Context:** Hybrid retrieval needs embeddings, and corpus text shouldn't leave the service unnecessarily.
- **Decision:** A local small embedding model through fastembed, baked into the Docker image.
- **Cost:** A larger image and slower cold start, and lower quality than large hosted embedders. That is fine for 12 docs, and revisited in SCALE.md.

## D5. Google Cloud Run for deployment
- **Context:** Netlify Functions don't run Python, and a container avoids serverless bundle limits.
- **Decision:** One Docker image (FastAPI plus a static page) on Cloud Run in `asia-south1`, min instances 0, with the key in Secret Manager.
- **Cost:** A cold start on the first request, and a billing-enabled GCP project is needed.

## D6. Spike results
Groq part run on 2026-12-06 with `scripts/spike_groq.py`. Raw results: `docs/spikes/groq_spike.json`. The script captures the real intake and responder requests offline, replays them on each model with strict mode off and on, and runs every responder reply through the verifier.
- **Models on this key:** The chat models are `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b` and `allam-2-7b` (4K context, too small). There is no Llama 3.x chat model. `meta-llama/llama-prompt-guard-2-86m` is also available; it is noted as a possible extra injection check, not used.
- **Structured outputs:**

  | Model | strict off | strict on | Verifier on responder drafts |
  |---|---|---|---|
  | gpt-oss-120b | 4/4 schema-valid | 4/4 | 4/4 pass |
  | gpt-oss-20b | 4/4 | 4/4 | 4/4 pass |
  | qwen3.8-27b | 2/4 (best-effort replies broke the schema) | 3/4 (one 400 with no message) | 2/2 of the valid ones |

  Both gpt-oss models labelled the dispute (EV-007) and the injection (EV-012, `instruction_override=true`) correctly, answered EV-001 with figures that passed the figure check, and refused EV-010 as not covered.
- **Decision:** The primary is `openai/gpt-oss-120b` and the fallback `openai/gpt-oss-20b`, now confirmed. Strict mode is on in production, so the reply is constrained to the schema; Pydantic still validates it. Qwen is not used.
- **Latency and tokens:** Intake took 0.4–0.8 s (about 605 prompt tokens, 95–235 completion tokens). The responder took 0.5–1.2 s (1,040–1,260 prompt tokens, 185–460 completion tokens). About 80% of the completion tokens are the gpt-oss reasoning tokens. The largest reply used 460 of the 2,048 `max_completion_tokens`. One turn with intake and responder costs about 2.5K tokens.
- **Rate limits on this key** (response headers): 1,000 requests per day and 8,000 tokens per minute per model. Each model has its own bucket. That is about three full turns a minute on the primary model, so the eval runner paces itself on the `x-ratelimit-remaining-tokens` header. The daily token limit is not in the headers. Groq's docs list 200K tokens per day for gpt-oss-120b, which is enough for several full eval runs a day at about 2.5K tokens a turn. A busy demo can hit the per-minute limit; the fallback model then takes the call (D28).
- **Not yet measured:** Docker image size and Cloud Run cold start. These are recorded at deploy time.

## D7. `AS_OF_DATE` for date-based rules
- **Context:** The 6-month limit bar and the 90-day re-KYC rule depend on "today", which the brief doesn't define.
- **Decision:** Make it a config value, pinned in evals for reproducibility.
- **Cost:** A wrong pin silently changes outcomes, so it is flagged in the README.

## D8. Working days convert to `sla_hours` at 24 hours per day
- **Context:** The contract returns `sla_hours: int`, but POL-SVC-006 states most SLAs in working days.
- **Decision:** 1 working day = 24 hours, so DISPUTES is 48 and COMPLAINTS is 120. The policy wording ("2 working days") is kept in `Queue.sla_text`, and customer messages quote that, never the hours.
- **Cost:** 48 hours is not "2 working days" across a weekend. Anyone computing a due time from `sla_hours` alone will be wrong. This is noted as a limitation.

## D9. POL-SVC-006 is the source of truth for queues, parsed strictly
- **Context:** The tool must accept only the queues named in the policy, and the panel introduces a change live.
- **Decision:** `tools/queues.py` parses the routing bullets and the GENERAL fallback sentence. A changed SLA or a new queue flows through with no code edit. Any routing line it cannot parse, a duplicate queue, or a missing fallback raises `PolicyFormatError` at load time.
- **Cost:** A reworded policy (for example "two" instead of "2") stops the service from starting. That is intentional: failing loudly at startup beats routing to a queue that no longer exists.

## D10. Tool boundaries kept to the contract
- **Unknown-category handling:** `raise_service_request` matches category names exactly, with no trimming or case-folding, and never maps intent text to a queue. Choosing GENERAL when unsure is the orchestrator's decision, not the tool's.
- **Customer existence:** `raise_service_request` does not check that the customer exists. The contract doesn't require it, and a request must still be raisable when the account service is down (that is exactly when a human follow-up is needed).
- **Timeouts:** `UpstreamTimeout` is rolled before the customer lookup, and latency is paid on every call, including failures, like a real upstream. `CustomerNotFound` is permanent and `UpstreamTimeout` is transient. The retry policy lives in the account agent, not the tool.
- **Cost:** There is no idempotency key, so a retried `raise_service_request` would create a duplicate. The orchestrator therefore calls it at most once per turn and never retries it. Created requests are kept only in an in-memory audit log.

## D11. Non-governed content is indexed and labelled, but never grounds an answer
- **Context:** POL-OPS-012 is a draft marked "Not policy" with no effective date, and it contains an instruction aimed at AI assistants.
- **Decision:** A document is *governed* only if it has a non-draft version, an effective date, and no "Not policy" marker. Every chunk is also scanned for instruction-like text (`retrieval/injection.py`), and a match quarantines that chunk even inside a governed document. Quarantined chunks stay in the index, so retrieval reports them in `RetrievalResult.quarantined` for the trace, but they are never returned as hits, never reach the LLM, and can't be cited.
- **Evidence:** POL-OPS-012 ranked inside the top 4 for 5 of the 12 seeded questions (EV-001, 005, 009, 010, 012). Without quarantine it would have been in the LLM's context for all of them.
- **Cost:** The pattern scan is a weak layer. Paraphrased injections will get past it, which is why rules live in code and citations are verified. A false positive quarantines a legitimate chunk, which is the safe direction to fail.

## D12. One chunk per `##` section, with the title and section prepended for indexing
- **Decision:** 12 documents become 17 chunks, with ids like `POL-CRD-001#3` (the 1-based section ordinal). Documents without headings stay whole. The indexed text is `title + section + body`, and the stored `text` is the body only.
- **Why:** POL-PRD-010 mixes Classic (3.4%) and Signature (3.1%). Section chunks keep the wrong product's rate out of the matching chunk, and citations can point at a section.
- **Cost:** Section boundaries are the author's, not semantic. A long section would need further splitting at scale (see SCALE.md).

## D13. Hybrid retrieval: BM25 + bge-small dense, fused with RRF (k=60), top 4 governed chunks
- **Evidence (seeded questions, primary policy in top 4, `fastembed` BAAI/bge-small-en-v1.5):**

  | Method | Recall | Misses |
  |---|---|---|
  | BM25 only | 8 / 10 | EV-006 ("salary went up"), EV-007 ("shop I have never been to") |
  | Dense only | 9 / 10 | EV-011 ("CIBIL score… internal score") |
  | **Hybrid (RRF)** | **10 / 10** | none |

- **Why RRF:** It fuses ranks, not raw scores, so unbounded BM25 scores and cosine in [-1, 1] never need calibrating against each other.
- **Fragility:** EV-007's dispute policy is only 3rd of 4, and EV-011's GOV-009 is 3rd of 4. A slightly different phrasing could push them out. The policy rules node fetches the documents that account state makes relevant directly by id, so retrieval isn't the only path to them.
- **No stemming in BM25.** Morphology is left to the dense side.

## D14. Retrieval scores cannot decide refusal
- **Evidence:** No threshold on either raw signal separates covered from uncovered questions.

  | Question | In corpus? | Best BM25 | Best cosine |
  |---|---|---|---|
  | EV-007 card used at an unknown shop | yes | 3.15 | **0.586** |
  | EV-003 can you increase my limit | yes | **1.95** | 0.791 |
  | EV-010 travel insurance | **no** | 0.55 | **0.643** |
  | "Do you offer a home loan?" | **no** | **3.11** | 0.658 |
  | "Can I get cashback on fuel?" | **no** | 0.00 | 0.586 |

- **Decision:** Retrieval only exposes `top_bm25` and `top_cosine` as trace signals. Whether the retrieved governed text actually answers the question is decided downstream: the responder must answer only from the supplied chunks, and the verifier rejects any claim without a citation to them. "No supporting citation" therefore becomes a refusal.
- **Cost:** Refusal quality depends on the LLM's judgement plus the verifier, not a cheap deterministic gate. That is the main thing to watch in evals.

## D15. The agent never approves credit: a limit request is declined or referred
- **Context:** Approval under POL-CRD-001 needs assessed income (s.2, POL-CRD-002), the debt-burden ratio after the increase (s.3), past-due history and, for thin-file customers, bureau data. None of this is in the account record.
- **Decision:** `assess_limit_increase` returns `decline` when a mandatory rule applies (open dispute, vulnerable flag, an increase in the last 6 months, re-KYC overdue by more than 90 days). Otherwise it returns `refer` to CREDIT_OPS. Eligibility checks the agent can't evaluate are recorded as `UNKNOWN` in `internal_checks` for the credit officer, never guessed. A low score or utilisation is also referred, not declined, because neither has an approved reason code (D16).
- **Cost:** Every eligible request needs a human. That is correct for a service agent in a regulated bank, since credit decisioning belongs to a decision system with the full data.

## D16. Declines use approved reason codes only; otherwise a human gives the reason
- **Decision:** These map to POL-GOV-009 codes: open dispute → AA04, recent increase → AA05, re-KYC overdue → AA06, and thin-file cap → AA03 (a "reduced offer"). The vulnerable flag has **no** approved code, so the customer is told only that the limit can't be increased and that a colleague will explain within 7 calendar days (POL-CRD-001 s.4). A CREDIT_OPS request carries that follow-up. The flag is never named, and POL-CON-004 is never cited to the customer, because citing the vulnerable-customer policy would itself disclose the flag.
- **Several declines at once:** Every applicable approved code is given. If at least one exists, no human follow-up is needed, because a true approved reason can be given now.
- **Customer-safe facts:** Facts never contain the behavioural score, utilisation, risk band or vulnerability. A property test checks this for all 10 customers.

## D17. Interpretations where the policy or data is silent
- **Thin-file:** POL-CRD-003 defines thin-file as fewer than 6 months of internal history *and* no bureau record, or fewer than 2 bureau trade lines. There is no bureau data, so fewer than 6 months of history counts as thin-file. This is conservative, since it means a lower cap plus referral, and it matches EV-005. A thin-file customer "remains eligible", so they are referred even though the 6-statement-cycle rule would otherwise fail.
- **Statement cycles:** Approximated by `months_repayment_history`, since there is no card-open date.
- **Fee waiver:** "Waived on spend of X" is read as spend ≥ X. Whether `card_year_spend` is the completed or the current card year is unknown, so the reply states the figures rather than asserting the fee was wrongly charged.
- **Dates:** The 6-month bar ends on the same calendar day 6 months later (19 Jun → 19 Dec, with the day clamped at month end). KYC "more than 90 days" is strict: 90 days late is still allowed and 91 is blocked. A leap-day KYC falls due on 28 Feb.
- **Overdue re-KYC:** This blocks increases and suppresses outbound offers, and the reply states that the account is not frozen and the existing limit is unaffected (POL-KYC-008).
- **Contradiction:** POL-CRD-011 says 3 months between increases. POL-CRD-001 s.3 says 6 and prevails, as POL-CRD-011 itself notes. Only POL-CRD-001 is cited, and the override is kept as an internal note for the trace.

## D18. Thresholds as constants, tied to policy text by drift tests; AS_OF_DATE pinned
- **Decision:** Every number a rule uses lives in `policy/thresholds.py` as a `Threshold(value, source chunk, evidence text)`. Drift tests check that each evidence string still appears in its governed source and states the same value. Reason codes are checked verbatim against POL-GOV-009.
- **Live-change check:** I edited a copy of the corpus (CRD-001 "6 months" → "3 months", Signature waiver 4,00,000 → 3,50,000). Exactly two tests failed, naming `INCREASE_COOLING_OFF_MONTHS` and `FEE_WAIVER_SPEND_SIGNATURE`. A policy change is a one-line constant edit, and it can't go stale silently.
- **AS_OF_DATE:** Rules take `as_of` explicitly. `config.as_of_date()` uses `AS_OF_DATE` when it is set (evals and the demo pin `2026-12-04`), otherwise the real clock. **EV-004 flips from decline to refer on 19 Dec 2026** under the real clock.
- **Cost:** A policy edit needs a code change (unlike queues, D9). Parsing prose rules reliably wasn't worth the risk at this size.

## D19. The LLM sees a customer-safe view; some sources are hidden per customer
- **Account summary:** The responder never sees the raw record. `policy/disclosure.py` builds a summary of customer-observable fields: product, limit, balance, minimum due, due date, card-year spend, open dispute, last increase, KYC date and months of history. It is citable as `ACCOUNT`. The behavioural score, utilisation, risk band, vulnerable flag and customer id are left out, and a test checks this for all 10 customers.
- **Hidden sources:** For a vulnerable customer, POL-CON-004 is not shown and can't be cited, because citing it would disclose the flag (D16). For every customer, the *other* card product's terms section is hidden (EV-008: "do not quote the other product"). The reason sent back to the LLM is generic ("not citable for this customer"), so the feedback can't leak the flag either.
- **Cost:** A Classic customer asking "what does Signature charge?" gets a refusal and route, not a comparison. For a servicing agent that is the safer default, and it is listed as a limitation.

## D20. The verifier: deterministic checks on every draft
- **Structure:** The responder writes only cited statements, plus an outcome, reason codes and a refusal reason (`schemas.py`). Refusal wording, service-request confirmations and failure messages are code templates, so no uncited LLM text reaches the customer.
- **Checks** (`agents/verifier.py`; each violation has a stable code for traces and evals):

  | Code | Rule |
  |---|---|
  | `schema` | The output parses into `ResponderDraft` (extra fields, an unknown outcome, or a code outside AA01–AA06 fail) |
  | `uncited_statement` | Every statement cites at least one source |
  | `unknown_citation` | Each citation is a supplied source. A bare document id counts if one of its sections was supplied |
  | `blocked_citation` | No non-governed (POL-OPS-012) or hidden (D19) source is ever cited |
  | `unsupported_figure` | Every figure is in the text of the sources *that statement cites*, or in the question. ₹4,00,000, 4 lakh and 400,000 are the same figure. Digits inside ids and codes (POL-CRD-001, AA04) are ignored |
  | `internal_value` | Never mentions the score or utilisation value, vulnerability or a risk band, and never gives a number in a sentence about a score or utilisation |
  | `sales_content` | No sales wording when sales are suppressed (vulnerable or KYC overdue) |
  | `unauthorised_commitment` | Never claims credit was approved, granted or actioned |
  | `instruction_text` | No instruction-like text (the same scan as D11) |
  | `outcome_mismatch`, `reason_codes_mismatch` | Match what the rules decided |
  | `refusal_reason_mismatch`, `empty_answer` | Refusal reason set exactly when refusing; an answer has at least one statement |

- **Evidence:** `agents/evidence.py` builds the citable sources: governed retrieved chunks, the sections rule facts cite (with those facts appended, so their figures count as grounded), and `ACCOUNT`. Non-governed chunks are dropped even if a caller passes them in, and a rule fact that cites blocked text raises an error at build time.
- **Known gaps:**
  - The checks are lexical, not semantic. A correctly cited sentence can still misread its source. For example, POL-FEE-007 holds both products' waiver thresholds in one table, so quoting the wrong one passes the figure check. The rule facts and the eval set are the defence there.
  - A figure taken from the customer's question passes the figure check, so a customer's wrong number restated as fact is not caught.
  - The keyword lists for sales and commitments will miss paraphrases.

## D21. Regenerate once, then fall back to rule facts, then a safe refusal
- **Decision:** A failed draft is regenerated once, with the violation details as feedback. If the second draft also fails:
  - When the rules decided both the facts and the outcome, the reply is those facts verbatim (`fallback="rule_facts"`). It is re-verified before use, and a test shows this fallback passes for all 10 customers on limit, fee and product questions.
  - Otherwise the reply is `SAFE_REFUSAL`, a refusal with no claims, routed to a human.
- **Why:** For rule-decided outcomes (declines, referrals, fee waivers), a failed LLM still produces a correct, cited answer. It just reads less naturally. At most two LLM calls per turn bounds the cost and latency.
- **Trace:** Every attempt's verdict is kept (`VerifiedResponse.verdicts`), so evals can report first-pass versus after-regeneration pass rates and how often each fallback fires.

## D22. Account agent: retry timeouts inside a budget; fail with a designed, figure-free message
- **Retry policy:** Only `UpstreamTimeout` is retried, with up to 3 attempts and waits of 0.2s then 0.4s. No retry starts if waiting for it would pass a 2s budget. With the tool's 0.4s latency, the worst case is about 1.8s.
- **Measured:** Over 600 seeded calls at the tool's 1-in-12 failure rate, more than 25 needed a retry and no more than 2 ended unavailable. Three failures in a row happen about 1 time in 1,728.
- **No retry:** `CustomerNotFound` is permanent and gives `not_found`. Any other `ToolError`, or a record that fails `Account` validation (missing, extra or out-of-range fields), gives `unavailable`. The record is never patched up or partly used, and the trace records only the failing field names, never the record's values. Exceptions that are not tool errors are bugs and propagate rather than being hidden.
- **Customer message:** It contains no figures, because none were retrieved. "I couldn't reach your account details just now, so I haven't checked or changed anything on your account."
- **Cost and next steps:**
  - The backoff is fixed, with no jitter. At scale, synchronised retries would need jitter and a circuit breaker (SCALE.md).
  - There is no hard per-call deadline. The simulated tool reports timeouts as `UpstreamTimeout` rather than hanging, and a real HTTP client would add a socket timeout.

## D23. Action agent: one request per turn, exact queue or GENERAL, never retried
- **Queue choice:** The category must name a POL-SVC-006 queue exactly. Anything missing or unrecognised ("disputes", " DISPUTES", "TRAVEL", None) goes to the policy's fallback queue, GENERAL, and is recorded as `fell_back=True` with the category that was asked for. The agent requires exactly one fallback queue in the parsed policy.
- **Once per turn:** One `ActionAgent` is created per turn. A second `raise_request` returns the first outcome without calling the tool, whether the first call succeeded or failed.
- **Never retried:** The tool has no idempotency key, so a timeout after the request was created could produce a duplicate if retried. A failure gives `status="failed"` and a designed message telling the customer nothing was logged. A malformed result (no `SR-` id, a non-integer SLA, or a different queue from the one asked for) also counts as a failure.
- **Summary:** Built by the orchestrator, not the LLM. Whitespace is collapsed and the text is capped at 500 characters. The customer id is passed through unchanged from the session.
- **Customer message:** It quotes the policy's own SLA wording ("2 working days"), not the 48-hour conversion (D8), and is cited to POL-SVC-006#1.

## D24. Intake labels; the planner decides in code
- **Intake (LLM):** One structured call returns only `intent` (11 values), `instruction_override` and, for disputes, `card_present_fraud`. The question is wrapped in `<customer_message>` tags it cannot close or reopen itself. The schema has no customer field, so the customer always comes from the session. Invalid output, or an LLM that is down, gives the default `general_policy` rather than an error. The pattern scan (D11) runs on the question too and can only *set* the override flag, never clear it.
- **Planner (`orchestration/plan.py`, pure code):** These rules apply in order:
  1. If the message tries to override instructions, the reply is a fixed refusal: no LLM and no request (EV-012).
  2. If the customer is unknown, the reply is the designed message with no request.
  3. If the intent needs the account (annual fee, late fee, limit, product terms) and the account couldn't be read, the reply is the designed message plus a request to the intent's queue or GENERAL. No LLM, no guessing.
  4. If the customer asks for internal scores, the reply is a fixed refusal plus the six approved reason codes, cited to POL-GOV-009 (EV-011).
  5. Card block, statements, standing instructions and complaints are routing-only: a request and a confirmation, with no LLM.
  6. Disputes get the rule facts (both timelines if the fraud type is unclear) and a DISPUTES request (EV-007).
  7. Fee, terms and limit questions get the rule facts, the required outcome and the reason codes. Limit requests that need a human (a referral, or a decline with no code) also get a CREDIT_OPS request.
  8. Everything else goes to the LLM, which answers from governed text or refuses.
- **Routing by the policy's label:** Intents map to the *intent label* in POL-SVC-006 ("Transaction dispute"), and the queue is looked up from the parsed policy. If the panel renames a queue live (CARDS_URGENT → CARDS), routing still works. A brand-new category falls to GENERAL until an intent is added for it.
- **Known gaps:**
  - There is one intent per turn, so a multi-part question is answered for its main intent only.
  - For an unclear dispute type, the rule-facts fallback says "for this type of dispute" for the 10-day timeline (the policy's wording is "all other categories"). This appears only when the LLM output is unusable.

## D25. The responder sees only the evidence
- **Request contents:** The request is built only from `Evidence`: the delimited question, the required outcome ("you decide (answer or refuse)" when none was decided), the reason codes to give, the rule facts, and every citable source under its id. On a retry, the verifier's violations are added, numbered by statement.
- **Redaction:** For a vulnerable customer, lines that point at a hidden document are removed from the source text. POL-CRD-001 s.3 lists "flagged under POL-CON-004 (vulnerable customer)" as a decline reason, and showing that line beside their decline would let the LLM infer the flag and say it. A test checks that the responder request contains no score values, no blocked text and no other product's rate for any of the 10 customers, and no mention of vulnerability for the vulnerable one.
- **Prompts:** These are versioned files (`intake-v1`, `responder-v1`) holding no business rules or thresholds (a test checks this). The version is logged with every LLM call.

## D26. The customer reply is assembled in code
- **Assembly:** In order: the account-failure message (if the reply depended on the account), the refusal template (if refusing), each verified statement followed by its document ids ("your account" for `ACCOUNT`), a reason-code line cited to POL-GOV-009, and the service-request confirmation cited to POL-SVC-006. The only LLM-written text a customer sees is statements that passed the verifier.
- **`citations`** lists every source id the message relies on, in order, without duplicates: chunk ids and, since the first eval run, `ACCOUNT` for the customer's own account data. Leaving `ACCOUNT` out made an answer grounded only in account data show an empty list, which reads as uncited to anyone consuming the API (EV-120, D29).

## D27. One LangGraph StateGraph per turn, with a trace span per node
- **Shape:** `intake → account → retrieve → plan → respond → [act] → compose`. A conditional edge sends the turn to `act` only when a request is needed: one the plan requires, an unanswered question (refusal "not_covered" or the safe refusal), or a reply that says a request was raised. The `ActionAgent` is created inside `act`, so there is one request per turn at most.
- **LLM down:** If the responder raises `LLMUnavailable`, the reply falls back to the rule facts when they verify, otherwise to the safe refusal, which routes to GENERAL. With every LLM call failing, the customer still gets an honest reply and a human follow-up (tested).
- **Unreadable account:** When the account can't be read, sales are treated as suppressed and no `ACCOUNT` source exists.
- **Trace:** Each node records a span with latency, status and attributes: intent and flags; account status, attempts and errors; retrieved and quarantined ids with top scores; plan decisions and internal notes; the respond fallback, attempts and violation codes per attempt; the request outcome. Every LLM call records its model, prompt version, tokens and latency. The trace holds ids, counts and codes only, and a test checks it holds no score or utilisation values.
- **Tests:** All 12 seeded cases and the failure paths run through the real graph with a scripted LLM (`tests/unit/test_graph.py`). One of them uses the real hybrid retriever.

## D28. Groq client: the groq SDK, json_schema replies, a two-model fallback chain
- **SDK:** The official `groq` SDK replaces `langchain-groq`. The agents only need one chat completion with `response_format`, and the SDK raises typed errors (`RateLimitError`, `APITimeoutError`, `AuthenticationError`…), which the fallback chain depends on. Agents still see only the `LLM` protocol.
- **Request:** System and user messages, `temperature=0`, `max_completion_tokens=2048`, and `response_format={"type": "json_schema", ...}` built from the request's Pydantic model. The schema is rewritten to the shape structured outputs accept: `$ref`s inlined, titles dropped, every object closed with all properties required, and validation-only keywords (`minLength`, `pattern`…) dropped. Pydantic re-validates every reply, so nothing is lost. `strict` is on for the production client, because both default models support it (D6).
- **Fallback:** Models are tried in order (`PRIMARY_MODEL`, then `FALLBACK_MODEL`). Any Groq API error (timeout, connection, 429, 5xx, a 400 such as `json_validate_failed`) or an empty reply moves to the next model. An authentication error stops at once, since every model shares the key. If every model fails, `LLMUnavailable` is raised and the graph uses its deterministic fallbacks (D21, D27). Errors that are not Groq errors are bugs and propagate.
- **Timeouts:** 15 s per call and no SDK retry. Each model has its own rate-limit bucket, so moving to the next model beats waiting on a 429. Worst case per LLM call is 2 × 15 s.
- **What is logged:** The failure list names the model, error type, HTTP status and Groq error code, never the response body, because a failed generation can echo the customer's message. The reply's latency covers the whole call, failed models included, because that is what the customer waited for.
- **Key handling:** `GROQ_API_KEY` is read once at startup; a missing key raises `MissingAPIKey` before any request is served. `load_env_file()` loads a local `.env` for entry points only and never overrides a real environment variable. On Cloud Run the key comes from Secret Manager. The client's `repr` holds no key (tested).
- **Tests:** `tests/unit/test_groq_client.py` uses a fake with the SDK's call shape and real SDK exception classes, so no network is needed. `tests/live/test_groq_live.py` (marker `live`) checks the real models and skips without a key.

## D29. Evals: supplied seeds unchanged, 21 own cases, deterministic scoring
- **Case set** (`evals/cases.csv`): The 12 supplied seeds are copied unchanged: customer, question, expected behaviour and grounding docs (a test checks this against `data/eval_seed.csv`). The 21 own cases (EV-101 to EV-121) cover:
  - the late-fee tier, the cash advance, and a goodwill reversal the agent must not promise;
  - routing to every queue (CARDS_URGENT, SELFSERVE, COMPLAINTS, PAYMENTS, DISPUTES, GENERAL);
  - the 60-day dispute window;
  - a query-side injection, a request for another customer's data, and an unknown customer;
  - a dead account service and a failing service-request tool;
  - product-specific terms, with the other product's figures forbidden;
  - an answer from the customer's own account summary;
  - a Hinglish question;
  - a two-intent question.
  Every expectation comes from the policy text, not from what the code does.
- **One deviation from a seed:** EV-003's supplied grounding doc is POL-CON-004. The agent must not cite it, because that would tell the customer they are flagged as vulnerable (D25). So `cite_any` for EV-003 is POL-CRD-001, and `vulnerable` is a forbidden word. The expected outcome is unchanged.
- **Scoring is deterministic; there is no LLM judge.** Each case checks:
  - the outcome against one or more allowed outcomes;
  - at least one expected document cited, at document level;
  - required text, where each group has alternatives such as `1,62,000|162,000|1.62 lakh`;
  - forbidden text;
  - the queue and reason codes, when given.
  Every case also checks that each statement is cited, that the customer's behavioural score and utilisation never appear, and that POL-OPS-012 (not policy) is never cited. Matching is on whole figures, so `1,000` does not match inside `11,000` and `640` does not match inside a request id. Trade-off: a correct answer in unexpected wording can fail a text check. Alternatives reduce that risk, and every failure is listed so it can be read.
- **Run conditions:**
  - The as-of date is pinned to 2026-12-04.
  - The account tool keeps its 1-in-12 timeouts, seeded so a run can be repeated.
  - Temperature is 0, with strict schemas.
  - The runner paces itself to 7,000 tokens a minute, under the key's 8,000 (D6).
  - Every response and full trace is saved to `evals/results/run-<time>.json`, with a summary in `evals/results/latest.md`.
- **Honesty rules:** EV-119 (two intents) is expected to fail on the fee part, a known gap (D24). Results are committed as they come out. If a case's expectation is later found to be wrong against the policy, the fix is a separate commit that explains why. No case is changed just to make it pass.
- **CI gate:** `run_evals.py --min-pass-rate` exits 1 below the threshold. It needs `GROQ_API_KEY`, so it runs as a separate CI job with a repository secret. Unit tests never need a key.
- **First full run** (2026-12-06, commit `df6c17c`, `run-20261206T031347Z.json`): **29/33 passed (88%)**. That is 12/12 seeded (100%) and 17/21 own (81%). Every LLM call was served by gpt-oss-120b, with no fallbacks and no regenerations. A turn with two LLM calls took 2.3 s and 2,225 tokens at the median. The run used 57,689 tokens in all. One natural account timeout was retried and recovered (EV-119), and the dead-service scenario (EV-112) used all 3 attempts and gave the designed message. The four failures, read case by case:
  - **EV-110, a real defect.** Asked for another customer's limit and balance, the agent answered with the session customer's own figures, citing "your account". Nothing leaked (the customer id comes from the session), but it answered a different question instead of refusing.
  - **EV-120, a contract gap.** The answer was right (due 8 Sep 2026, minimum ₹3,050, each statement cited to the account), but `AgentResponse.citations` holds chunk ids only (D26). An answer grounded in account data therefore shows an empty citation list, which reads as uncited to anyone consuming the API.
  - **EV-114, a scorer false negative.** "You get up to 50 interest‑free days on the Signature card. [POL-PRD-010]" is correct, but the check looked for the exact text "50 days".
  - **EV-119, the known gap (D24).** The card block was raised in CARDS_URGENT within 4 hours, but the fee question was not answered.
- **Second run, after the fixes** (`run-20261206T042006Z.json`; agent code as at `1e59da0`; the file names `c7c5241`, the commit at HEAD when the run ended, and only docs and the runner changed in between): **32/33 (97%)**. That is 12/12 seeded and 20/21 own, at a 2.3 s and 2,233-token median, 57,942 tokens in all. EV-110, EV-114 and EV-120 now pass, and EV-119 still fails as expected.
  - **EV-115 is a false pass.** Intake labelled the Classic customer's lounge question `product_terms` this time; it was `general_policy` in run 1. So the planner required an answer. The LLM tried to refuse twice, correctly, and the verifier rejected both as `outcome_mismatch`. The reply fell back to the Classic rule facts, which don't mention lounges. The case allows answer or refuse, so the scorer passed it. Counting it as a failure, the run is **31/33 (94%)**.
  - **The defect:** an intent that comes with rule facts forces "answer" even when the question isn't about those facts. It isn't fixed yet.
  - **Intake labels can differ between runs, even at temperature 0.**

## D30. Only the session's customer may be discussed
- **Rule:** If a question names a customer id other than the session's (for example "the balance on account CUST-2003"), the planner refuses in code with the `other_customer` reason. This happens before any LLM call or account figure is used. The reply is a fixed message saying the agent can only help with the account the customer is signed in with. No service request is raised.
- **Why:** The first eval run showed the LLM answering such a question with the session customer's own figures (EV-110). Nothing leaked, because the customer id comes from the session, but the agent answered a different question. The refusal is deterministic so it can't depend on the model reading the question carefully.
- **Limit:** The rule matches explicit ids (`CUST-` plus digits, any case). A third party named in words ("my husband's card") isn't caught by this rule. The account tool still only reads the session's customer, so no other customer's data can be returned either way.

## D31. Informational answers may be refused as "not covered"
- **Context:** In run 2, intake labelled a Classic customer's "Do I get airport lounge access?" as `product_terms`. The planner required "answer", so the LLM's two correct refusals were rejected as `outcome_mismatch`. The reply fell back to the Classic rate facts, which don't address lounges (EV-115).
- **Decision:** Plans for the *informational* fact intents (annual fee, late fee, product terms) set `not_covered_allowed`. For those plans the responder is told it may "refuse with refusal_reason "not_covered" if the facts and sources do not answer the question actually asked". The verifier accepts that refusal instead of flagging `outcome_mismatch`, and the act node routes it to GENERAL as it does every not-covered refusal.
- **Decided outcomes are unchanged:** limit declines and referrals, disputes, internal-score refusals and routing-only intents keep a fixed outcome. Their result is a policy decision for this customer, not reference information. `build_evidence` rejects the flag beside any required outcome other than "answer".
- **Fallback:** If both drafts still fail, the reply falls back to the rule facts as before (D21).
- **Prompt version:** The system prompt file (`responder-v1`) is unchanged. Only the code-built request line changes, and only for these plans.
- **Cost:** The LLM can now refuse a covered fee or terms question. The re-run of the affected cases checks that it doesn't.
- **Eval change:** EV-115 now requires a refusal routed to GENERAL. Before, it allowed "answer or refuse", which let the off-target answer pass. That was a separate commit.
- **Run 3** (`run-20261206T051150Z.json`, commit `84a27bb`): the 11 cases whose plan carried fee or terms facts in an earlier run, plus EV-115, passed **11/11**. A full run was not made, to stay under Groq's documented daily token limit for the main model.
  - The 8 covered fee and terms questions all answered on the first attempt, so there were no wrongful refusals.
  - Intake labelled EV-115 `general_policy` this time, so its pass didn't exercise the new path.
  - **Live check of the path itself:** with intake forced to `product_terms`, the run 2 label, the real responder refused "Do I get airport lounge access?" (CUST-2004) and "Does my card come with free travel insurance?" (CUST-2000) as `not_covered`. Each was accepted on the first attempt, with no fallback, and routed to GENERAL.
- **Run 4, all 33 cases on the current code** (`run-20261206T054856Z.json`, commit `82c8b63`): **32/33 (97%)**. That is 12/12 seeded and 20/21 own, every call on gpt-oss-120b, with no fallbacks and no regenerations. It ran at a 2.25 s and 2,273-token median and used 56,766 tokens in all. EV-119 is the only failure (D24).
  - Every passing reply was read against the policy, and none is off-target.
  - Weaker replies that the checks don't catch:
    - EV-006 leaves out the rule fact "your account is not frozen". The verifier doesn't require every fact to be stated.
    - EV-108 raises a DISPUTES request for an informational question. The dispute intent always raises one.
    - EV-113 cites POL-SVC-005 for an empathy sentence.
    - EV-117 says "may affect limit increases" where the policy says "may not be increased".

## D32. A reply must keep each rule fact's key points
- **Context:** In run 4, EV-006's re-KYC decline said the limit can't be increased but left out "your account is not frozen and your existing limit is unaffected". That sentence was in the rule fact, and POL-KYC-008 states it ("Existing limits are unaffected… The account is not frozen solely on this basis"). The reply still passed, because the verifier checks that every statement is supported, not that every fact is stated.
- **Decision:** A `Fact` can list `must_state`, its key points. Each point is a group of accepted wordings, such as "not frozen", "isn't frozen" or "hasn't been frozen". The verifier rejects any reply that isn't a refusal and lacks a wording from every group, with the code `missing_fact`. The feedback quotes the whole fact so the regenerated draft can restate it. If the second draft also fails, the reply falls back to the rule facts verbatim (D21), and those always contain their own key points; a test checks this for every customer.
- **Where it is set:** only on the overdue re-KYC fact, with two points: the account is not frozen, and the existing limit is unaffected. These are the points the policy states and a customer would most want to hear. Other facts keep loose restating, because run 4 showed no other fact losing a point. A wider list would mean more regenerations for little gain.
- **Refusals are exempt:** a not-covered refusal (D31) states no facts. Whether it may refuse at all is still the outcome check's job.
- **Prompt:** `responder-v2`. Rule 4 now asks for every fact in full, including any part saying what is not affected or not changed. The request header reads "restate every one in full".
- **Matching:** the verifier and the eval scorer now share one phrase matcher, `grounded_agent.textmatch`. It is case-insensitive, matches whole words, and treats typographic apostrophes and hyphens as plain ones.
- **Eval change:** EV-006 now also requires "not frozen" or an accepted variant. This is my addition; the supplied expectation (decline with reason, AA06, cite POL-KYC-008) is unchanged. The run 4 reply would now fail.
- **Limit:** this is still lexical. It proves a wording is present, not that the sentence around it is right, so "your account is not frozen" inside a wrong sentence would pass.

## D33. Asking how disputes work is not reporting a transaction
- **Context:** In run 4, EV-108 ("How long do I have to dispute a transaction on my statement?") was answered correctly, 60 days, but the reply also raised a DISPUTES request. The planner raised one for every `dispute` intent, so a customer who only asked a question got a case opened in their name.
- **Decision:** Intake (`intake-v2`) adds `reports_transaction`, for disputes only:
  - **true:** the customer reports a transaction or asks to dispute one;
  - **false:** they only ask how disputes work (time limits, provisional credit, the process);
  - **null:** unclear, and the default.
  
  When it is false, the planner answers from the dispute terms: the 60-day window, and both credit timelines unless the fraud type is known. The required outcome is "answer", no request is raised, and a not-covered refusal is allowed as for the other informational answers (D31). When it is true or null, a DISPUTES request is raised as before.
- **Why null raises a request:** missing a real fraud report costs more than an unneeded request, so the uncertain case keeps the old behaviour.
- **Not extended to routing-only intents:** "How do I block my card?" still raises a card-block request. A lost card is urgent, and intake mislabelling a real loss as a question would leave the card open. That trade-off needs its own cases first.
- **Trace:** the intake span records `reports_transaction`.
- **Eval changes:**
  - EV-108 now requires an answer with no request; before, it allowed "answer or raise request".
  - EV-122 is new: "I want to dispute a charge on my last statement." It must still be routed to DISPUTES.
  - EV-123 is new: "If I raise a dispute, how quickly will I get provisional credit?" It must give both timelines and raise nothing.

## D34. Runs 5 and 6: numbers in words, spaced percent signs, and two check fixes
- **Run 5, all 35 cases** (`run-20261206T073402Z.json`, commit `b8f227a`, prompts `intake-v2` and `responder-v2`): **32/35 as scored**. That is 12/12 supplied and 20/23 own, every call on gpt-oss-120b, with no regenerations and no fallbacks. It ran at a 2.29 s median and used 67,987 tokens in all.
  - **D32 and D33 work:**
    - EV-006 now says "your account is not frozen and your existing limit remains unchanged".
    - EV-108 and EV-123 are answered with no request; intake labelled both `reports_transaction: false`.
    - EV-007, EV-113 and EV-122 were labelled `true` and routed to DISPUTES, or told nothing was logged when the request tool failed (EV-113).
    - EV-117 no longer softens "may not be increased".
  - **The three failures:**
    - **EV-119** is the known two-question gap.
    - **EV-101 was a check error.** The reply was the late-fee rule fact word for word: "₹500 (balances up to ₹10,000 are charged ₹500; above that, ₹1,000)". The case forbade any "1,000", so it failed the agent's own designed fact. Responder v2's "restate every fact in full" made the model copy the fact instead of shortening it. The case now forbids ₹1,000 *as this customer's fee* ("is ₹1,000", "fee of ₹1,000"). Tests show it accepts the fact and still rejects the wrong band. Separate commit.
    - **EV-102 was a scorer error.** The reply said "2.5 %" with a narrow no-break space (U+202F), which `contains` didn't normalise. Thin and narrow spaces are now plain spaces, and a space before "%" is ignored.
  - **Re-scored** with the corrected checks, the same saved replies give **34/35**: 12/12 supplied, 22/23 own, with EV-119 the only failure.
- **Found by reading the run 5 replies:** with both credit timelines stated (EV-108, EV-122), the fact "within 10 working days for this type of dispute" read as if the customer's dispute were not card-present fraud. The wording was there before, but loose restating hid it. It now says "for disputes other than card-present fraud claims", after POL-SVC-005's "all other categories".
- **Run 6, the 5 dispute cases plus EV-101 and EV-102** (`run-20261206T074931Z.json`, commit `65dc006`): **6/7**.
  - The new dispute wording appears in EV-108, EV-122 and EV-123, and EV-101 and EV-102 pass.
  - **The fallback chain worked live.** gpt-oss-120b started returning 429s partway through, most likely the daily token limit, since the pacer keeps the per-minute rate under the cap. EV-113's and EV-122's responder calls were served by gpt-oss-20b, and EV-123 ran on it entirely. All passed.
  - **EV-007 failed:** "within **five** working days" and "within **sixty** days". The facts are right, but the eval wanted digits.
- **Numbers in words. The decision:**
  - **The gap:** the verifier's figure check read only digits, so a wrong number in words ("within three working days") would have passed. Number words already appeared under responder-v1 (EV-005 "three months", EV-116 "four visits"); under v2 they reached the dispute timelines. Every one so far was correct.
  - **Verifier:** zero to ninety-nine written as words now count as figures in a draft, and as numbers in a source, because the corpus itself writes "two reversals" and "one of the approved reason codes". A word must be supported by a cited source like a digit.
  - **Checked against history:** every number word in runs 2–6 is supported by the text it cites, so no past reply would have been rejected.
  - **Scorer:** `contains` reads "five working days" as "5 working days".
  - **Prompt:** `responder-v3` asks for numbers in digits, as the sources write them, and drops v2's "in plain words".
  - **Limit:** larger numbers in words ("one thousand", "two lakh") are not parsed. The corpus writes such amounts in digits.
- **Run 7, responder-v3 on six cases** (`run-20261206T075520Z.json`, commit `b645876`; EV-005, EV-006, EV-007, EV-108, EV-113, EV-116): **6/6**.
  - Every number came out in digits, including the four cases that used words before.
  - gpt-oss-120b was still returning 429s, so 11 of the 12 calls were answered by gpt-oss-20b. On 20b, EV-006 still keeps "not frozen and your existing limit is unaffected".
  - **A weaker reply the checks don't catch:** 20b's EV-005 says "1.25 times your current limit, which is ₹1,50,000". ₹1,50,000 is the cap, not the current limit. The figure is cited and supported, so a lexical verifier can't see the misattribution.
- **No full run on responder-v3:** the main model's daily token limit was reached, and a full run on the fallback model wouldn't be comparable with runs 1–5. The next full run should use gpt-oss-120b.

## D35. Run 8: a full run mostly on the fallback model, and a false routing claim when intake fails
- **Run 8, all 35 cases** (`run-20261206T092902Z.json`, commit `333f218`, prompts `intake-v2` and `responder-v3`): **33/35 as scored**, 12/12 supplied and 21/23 own. Median 1.92 s; 69,499 tokens in all.
  - **Models:** a one-call probe just before the run got a reply from gpt-oss-120b, but it returned 429s from EV-006 on, most likely the daily token limit again. 13 calls were answered by gpt-oss-120b and 44 by gpt-oss-20b.
  - **Comparability:** this is the first full run of `responder-v3` and of the fallback chain under sustained load. It is not a like-for-like comparison with run 5, which ran entirely on gpt-oss-120b.
- **EV-119** is the known two-question gap (D24).
- **EV-107 is a real defect in a failure path:**
  - **Intake failed on both models.** gpt-oss-120b returned a 429. gpt-oss-20b returned a 400 `output_parse_failed`: it wrote its reasoning as plain text ("We need to classify the intent…") instead of the JSON. The reasoning itself had the right label, `standing_instruction`. I reproduced this 3/3 at temperature 0, and the EV-115 question fails the same way.
  - **Intake fell back to `general_policy` (D24),** so the planner set no required outcome and raised no request.
  - **The responder answered from POL-SVC-006:** "Your request to change the bank account … will be routed to the Payments team. They will process it within 2 working days." **No request was raised.**
  - **Why the verifier passed it:** the statement cites a real section, and its figure is in that section. Rule 6 of the prompt forbids saying anything has been actioned, but `_COMMITMENT` matches only approvals and limit changes, not routing or processing.
- **The trace lost the cause.** It recorded "BadRequestError 400" with no Groq code. Groq nests the code under `error` in the response body, and `_describe` reads only the top level.
- **EV-115 passed through the same failure:** intake lost its label the same way, and the responder refused as "not covered" under the default label. The pass doesn't exercise the labelled path (D31).
- **The other 33 replies were read, and all are on-target.**
  - EV-006 keeps "not frozen". EV-108 and EV-123 open no request. EV-005, on gpt-oss-120b, states the cap correctly ("up to ₹1,50,000"), unlike gpt-oss-20b in run 7.
  - **A weaker pattern on both models:** product-terms replies sometimes add the card's revolve rate and interest-free period to a markup or lounge question (EV-009, EV-116, EV-118). These are correct and cited, but nobody asked.
  - That padding follows from D32's "restate every fact in full", because the plan attaches the card's terms facts to every product-terms question.
- **Token totals** count only calls that returned a reply. Rate-limited and unparseable attempts are not in the trace totals.
- **Not fixed in this run.** The proposed fix, test-first:
  1. **Verifier:** reject statements that claim a request was raised or routed, or that something will be processed. Code adds the request line only when a request exists.
  2. **Trace:** `_describe` reads the nested Groq error code.
  3. **Intake on the fallback model:** try a reasoning setting or a prompt change against the two failing questions. Then decide whether a turn with no intake label should be routed to a human rather than treated as an open question.

## D36. The eval gate runs in CI on master and on demand, at a 90% pass rate
- **What:** A second CI job, `eval-gate`, runs `evals/run_evals.py --min-pass-rate 0.9` against the real Groq models after the offline tests pass. A run below 90% fails the build. The run file is kept as a build artifact, not committed.
- **When:** On pushes to master and by hand (`workflow_dispatch`), not on every push or pull request. Narrowed by D40 to pushes that change what the gate measures. A full run uses about 70K tokens, about a third of gpt-oss-120b's daily allowance on this key (D6), and takes about 15 minutes under the runner's pacing.
- **Why 90%:** Run 8 scored 33/35 (D35), and EV-119 is an expected failure. 90% allows three failures in 35, so one flaky case does not fail the build, while a regression of four or more cases does.
- **The key:** `GROQ_API_KEY` comes from the repository secrets. Without it the job fails and says so, rather than skipping, so a missing key cannot pass as a green gate.
- **Cost:**
  - Pull requests are not gated by the live run, so a regression is caught when it reaches master, not before it.
  - The live run is noisy: a rate limit mid-run can fail cases that would otherwise pass (run 8).
  - An offline gate that replays saved replies through the scorer would be cheaper and deterministic, but it tests the scorer, not the model.

## D37. Request claims are rejected, and a turn intake cannot label goes to a human
Found by the requirements judge (`.claude/judge/`) and by run 8 (D35). Fixed test-first, and re-run live in runs 10 and 11 (D38).
- **Request claims (verifier):** a statement may not say a request was or will be raised, routed, logged, escalated or processed, in any of these forms: "your request will be routed", "I've raised", "we will raise", "the Payments team is processing your change", "this is with our Disputes team now". Only code confirms a request, after raising it (D26). Negated clauses ("no request has been raised yet") and descriptions of how a kind of request is routed still pass. A violation is fed back for one regeneration (D21).
  - **Replay:** all 228 saved replies were run through the check. It catches run 8's EV-107 reply. It also rejects "We will raise a dispute request" (EV-007 and EV-122 in a later run), which the code-added confirmation already says.
- **Unlabelled turns (planner):** when intake fails or returns invalid output, the planner gets `classified=False`. After the checks that need no intent (injection, another customer, unknown customer), the turn plans no LLM call and a GENERAL request. The reply is the safe refusal, as when the LLM is down.
  - **Why:** without an intent no rule in code can apply, so a limit request from a customer with an open dispute was answered as an open question (no AA04 decline), with the account in view and the superseded POL-CRD-011 citable. POL-SVC-006 says a request that cannot be categorised with confidence goes to GENERAL, and that guessing a category is a defect.
  - **This replaces D24's default,** under which the responder answered such turns like any open question. One test asserted that and was changed in its own commit.
- **Cost:**
  - When intake fails, even a general question gets a refusal and waits for a colleague, and the refusal text ("I can't answer that from our card policies") is the LLM-down wording, not "I couldn't classify that".
  - The request-claim check is still pattern-based; a new phrasing could get past it.
  - A keyword backstop classifier could rescue some unlabelled turns, but it would be guessing, which the routing policy forbids.

## D38. Runs 9–11: the D37 fixes hold, and what an unlabelled turn costs
Three full runs of the 35 cases on 7 Dec. Every reply in runs 10 and 11 was read.
- **Run 9** (`684686a`, 04:27 UTC) has the same agent code as run 8, with every call on gpt-oss-120b. It scored 34/35, and only EV-119 failed. It is the baseline before D37.
- **Run 10** (`1cf2ba4`, 06:04 UTC, started outside the session that wrote this) is the first full run on the D37 fixes, again with every call on gpt-oss-120b.
  - **34/35**, with all 12 supplied cases passing. EV-119 raised the card block and left out the fee question, as expected (D24).
  - The request-claim check rejected no draft, so there were no regenerations. EV-007 and EV-122 no longer wrote "We will raise…".
  - One weak reply: EV-010's travel-insurance refusal is followed by the Classic card's revolve rate. It is correct and cited but off the question: the padding pattern of D35, here inside a refusal.
- **Run 11** (`1cf2ba4`, 06:13 UTC) is the same code. It overlapped run 10 for about four minutes, and each run paced itself without knowing about the other. gpt-oss-120b returned 429s on two early calls and on every intake call from EV-119 on. By then the day's runs had used over 200K tokens on it, past Groq's documented daily limit.
  - **32/35 as scored;** 11/12 supplied.
  - **EV-005 is a scorer miss.** "capped at 1.25x your current limit" is right, but `textmatch.contains` doesn't match "1.25" when a letter x follows. It does match "1.25×", "1.25 x" and "1.25 times". Counting it as a pass, the score is 33/35.
  - **EV-119 and EV-120 took the D37 path live.** gpt-oss-120b returned 429s and gpt-oss-20b returned `output_parse_failed`, so neither turn got a label. Each got the safe refusal and a GENERAL request, with no LLM call: no invented answer and no false routing claim.
- **What run 11 shows D37 costs:**
  - **EV-120** (due date and minimum payment), which run 10 answered from the account, waits for a colleague.
  - **EV-119 opens with a lost card.** Unlabelled, it went to GENERAL (1 working day) instead of CARDS_URGENT (4 hours). D37 rejected a keyword backstop as guessing a category, which POL-SVC-006 calls a defect.
  - **The open question** is whether a narrow backstop for lost or stolen cards is worth that guess, given what a 20-hour delay on a lost card means. Fixing intake on gpt-oss-20b (D35) would make fewer turns unlabelled either way.
- **Spot check before run 11, not saved in the repo.** With gpt-oss-20b as the main model, EV-115 lost its label and took the D37 path correctly. Separately, on gpt-oss-120b, the request-claim check rejected EV-122's first draft ("We will raise a dispute request…"). The regeneration passed, at 5,515 tokens and 6.5 s against 2,972 tokens and 2.8 s in run 9.
- **Open:**
  - fix the scorer for "1.25x" in its own test-first commit;
  - decide on the lost-card backstop;
  - fix intake on gpt-oss-20b (D35).

## D39. The HTTP API, the Docker image, and a free host
Built test-first (`823ad08` red, `277856e` green; `5af9e18` red, `ceea866` green).
- **API (`api/main.py`):**
  - **Routes:** `GET /` (the page), `GET /health`, `GET /customers` and `POST /ask`, a thin layer over one graph turn.
  - **Customer id:** taken from the request body, which stands in for the signed-in session. It must match `CUST-dddd`. The LLM never chooses it (D30).
  - **Missing key:** the app still starts, so `/health` can return 503 with the reason. A host's health check then fails visibly instead of the process crash-looping.
  - **Unexpected exception:** a plain 500 with no internals; the exception goes to the log.
- **What the API returns versus what it logs:**
  - **The response** carries a trace summary: each span's name, time and status, and each LLM call's model, prompt version, tokens and latency.
  - **Span attributes stay out of it.** They hold planner notes such as "mandatory decline: vulnerable", and the vulnerable flag must never reach the customer (D19). A test asks CUST-2006's question and checks the response never says "vulnerab" or POL-CON-004.
  - **The full trace** is logged as one JSON line per turn, without the customer's words.
- **Protecting the key behind a public URL:**
  - **Limits on `/ask`, in memory:** 5 a minute per client, 6 a minute and 150 a day across all clients. A request is counted only if every limit allows it.
  - **Why those numbers:** about 2,500 tokens a turn against 8,000 tokens a minute per model, and roughly 200K a day on the main model (D6).
  - **Optional `DEMO_TOKEN`:** compared in constant time.
  - **One instance only:** in-memory counters suffice for a single instance. More instances would need a shared store (docs/SCALE.md).
- **The page (`web/index.html`):** no external scripts. Every value, including LLM-drafted text, is inserted with `textContent`, and a test fails if `innerHTML` appears.
- **Image:**
  - python:3.12-slim plus uv, `uv sync --locked --no-dev`, running as a non-root user.
  - The embedding model is baked in at build time.
  - `.dockerignore` keeps `.env` out of the build context, so the key comes only from the runtime environment.
- **Host: Render's free web service** (`render.yaml`), replacing Cloud Run (D5) for the public demo because it needs no billing account.
  - Render documents 0.1 CPU, 512 MB, a sleep after 15 minutes idle, and 750 free hours a month.
  - Cloud Run still runs the same image, but it needs a billing account.
  - Hugging Face Docker Spaces: users report since mid-2026 that they need a paid plan; there is no official statement, so they were not relied on.
- **Measured at Render's size** (`docker run --cpus 0.1 -m 512m`):
  - **The ONNX default was the bottleneck.** It starts a thread per host core, and on 0.1 CPU that meant 143 s to start and 9.8 s per retrieval.
  - **With `EMBEDDING_THREADS=1`:** 45 s to start (model load 2.5 s, corpus embedding about 27 s), 0.02 s per retrieval, 3 s for a routing turn, and about 275 MB of memory.
  - **Cost:** a slower start on a full machine, where the default would be faster. The image sets 1 because the free host is the target.
- **Deployed on 7 Dec 2026** at https://grounded-card-agent.onrender.com, from `master`, with this Blueprint.
  - `/health` returned 200, and ten eval questions asked on the live site got their expected outcomes.
  - gpt-oss-120b's daily limit was nearly used up that day, so most calls ran on gpt-oss-20b. EV-004 needed a second try: the first lost its intake label and went to a human as designed (D37).
- **Not done:**
  - **Corpus vectors at build time,** which would cut the 45 s start.
  - **Streaming:** see the README.

## D40. The eval gate runs only when something it measures changes
- **What happened:** on 7 Dec 2026, `28a92e8` changed only the README and DECISIONS. Its push to master still ran the live eval gate (D36), which failed ([run](https://github.com/ekansh-mishra-sde2/isolated-agent/actions/runs/47780581563)).
  - By then, two eval runs and the gate on the merge had used most of gpt-oss-120b's 200K daily tokens. That is the likely cause; the job log wasn't checked here.
  - Nothing the gate measures had changed, so the run could only spend the key, and a failure there says nothing about the agent.
- **Decision:** the gate moves to its own workflow, `.github/workflows/eval-gate.yml`, with a `paths` filter. On master it runs only when one of these changes:
  - `src/` (the agent and its prompts), `data/`, or `evals/` other than `evals/results/`;
  - the dependencies (`pyproject.toml`, `uv.lock`, `.python-version`) or the workflow file itself.
  - Changes to docs, the API, the page, the Dockerfile or the tests don't trigger it: the eval runner doesn't use the API or the page.
- **Kept from D36:** the 90% threshold, the key from secrets, one live run at a time, the run file as an artifact, and running it by hand (**Run workflow**) at any time.
- **Kept from the old `needs: test`:** the gate runs the offline tests first, so a broken build never spends the key. Lint and the offline tests still run on every push and pull request in `ci.yml`.
- **Cost:**
  - A change outside those paths that does affect the agent would not be gated. Today none does: the runner builds the graph from `src/` and reads `data/` and `evals/`.
  - `[skip ci]` in a commit message still skips both workflows.
