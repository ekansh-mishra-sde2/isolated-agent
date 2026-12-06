"""The structured output the Responder must produce.

Kept flat and small so the same Pydantic model can be sent to Groq as a JSON schema. The LLM
only writes cited statements; refusal wording, service-request confirmations and failure
messages are fixed templates in code, so nothing uncited reaches the customer from the LLM.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Matches the expected_behaviour values in data/eval_seed.csv.
Outcome = Literal["answer", "decline_with_reason", "raise_request", "refuse"]
# Approved adverse-action codes (POL-GOV-009); a drift test ties this to REASON_CODES.
ReasonCode = Literal["AA01", "AA02", "AA03", "AA04", "AA05", "AA06"]
# Picks the refusal template: not in the corpus / internal data asked for / unsafe request /
# another customer's account asked about (only the session's customer may be discussed).
RefusalReason = Literal["not_covered", "internal_information", "unsafe_request", "other_customer"]


class Statement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)  # one customer-facing sentence or two
    citations: list[str]  # chunk ids (e.g. "POL-FEE-007#1"), a document id, or "ACCOUNT"


class ResponderDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: Outcome
    statements: list[Statement]
    reason_codes: list[ReasonCode]  # codes applied to this customer's decline/reduced offer
    refusal_reason: RefusalReason | None  # set if and only if outcome == "refuse"


class ServiceRequestInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    queue: str
    sla_text: str  # the policy's own wording, e.g. "2 working days"


class AgentResponse(BaseModel):
    """What the API returns for one turn. Built in code from the verified draft."""

    model_config = ConfigDict(extra="forbid")

    customer_id: str  # from the session/request, never from LLM output
    outcome: Outcome
    message: str  # the customer-facing reply, with citation markers
    statements: list[Statement]  # the verified, cited statements the message contains
    citations: list[str]  # every source id the message relies on (chunk ids, ACCOUNT)
    reason_codes: list[ReasonCode]
    refusal_reason: RefusalReason | None
    service_request: ServiceRequestInfo | None
    trace_id: str
