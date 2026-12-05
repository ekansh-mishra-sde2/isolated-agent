"""The account record returned by get_account_state, validated before any rule reads it.

Unknown fields are rejected: if the upstream contract changes, we find out at the boundary
instead of a rule silently reading a missing or renamed value.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Account(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    customer_id: str
    name: str
    card_product: Literal["Classic", "Signature"]
    current_limit: int
    statement_balance: int
    minimum_due: int
    due_date: date
    card_year_spend: int
    open_dispute: bool
    vulnerable_flag: bool
    last_limit_increase_date: date | None
    kyc_last_done: date
    kyc_risk_band: Literal["low", "medium", "high"]
    months_repayment_history: int
    avg_utilisation_3m: float
    behavioural_score: int  # internal: never shown to the customer (POL-CRD-001 s.4)
