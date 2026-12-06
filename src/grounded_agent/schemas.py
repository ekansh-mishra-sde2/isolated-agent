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
# Picks the refusal template: not in the corpus / internal data asked for / unsafe request.
RefusalReason = Literal["not_covered", "internal_information", "unsafe_request"]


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
