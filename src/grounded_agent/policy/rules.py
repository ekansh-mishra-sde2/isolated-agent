"""Deterministic policy rules — interface stub (TDD red phase)."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Literal

from grounded_agent.policy.account import Account


@dataclass(frozen=True)
class Fact:
    statement: str
    citations: tuple[str, ...]


class CheckStatus(StrEnum):
    MET = "met"
    NOT_MET = "not_met"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Check:
    name: str
    status: CheckStatus
    source: str


@dataclass(frozen=True)
class LimitIncreaseDecision:
    outcome: Literal["decline", "refer"]
    declines: tuple[str, ...]
    reason_codes: tuple[str, ...]
    facts: tuple[Fact, ...]
    internal_checks: tuple[Check, ...]
    internal_notes: tuple[str, ...]
    route_to: str | None
    human_gives_reason: bool
    thin_file: bool
    max_new_limit: int | None
    suppress_sales: bool


@dataclass(frozen=True)
class FeeWaiver:
    product: str
    threshold: int
    spend: int
    waived: bool
    shortfall: int
    facts: tuple[Fact, ...]


@dataclass(frozen=True)
class KycStatus:
    due_date: date
    days_overdue: int
    increase_blocked: bool


@dataclass(frozen=True)
class ProductTerms:
    product: str
    revolve_rate_pct: float
    interest_free_days: int
    facts: tuple[Fact, ...]


@dataclass(frozen=True)
class LatePaymentFee:
    amount: int
    facts: tuple[Fact, ...]


@dataclass(frozen=True)
class DisputeTerms:
    provisional_credit_working_days: int
    window_days: int
    facts: tuple[Fact, ...]


def format_inr(amount: int) -> str:
    raise NotImplementedError


def assess_limit_increase(account: Account, *, as_of: date) -> LimitIncreaseDecision:
    raise NotImplementedError


def assess_annual_fee_waiver(account: Account) -> FeeWaiver:
    raise NotImplementedError


def kyc_status(account: Account, *, as_of: date) -> KycStatus:
    raise NotImplementedError


def sales_suppressed(account: Account, *, as_of: date) -> bool:
    raise NotImplementedError


def product_terms(product: str) -> ProductTerms:
    raise NotImplementedError


def late_payment_fee(statement_balance: int) -> LatePaymentFee:
    raise NotImplementedError


def dispute_terms(*, card_present_fraud: bool) -> DisputeTerms:
    raise NotImplementedError
