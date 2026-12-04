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
