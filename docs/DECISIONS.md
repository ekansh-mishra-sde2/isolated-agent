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
_TODO: Groq model list, `json_schema` check, rate limits, image size, cold start._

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
