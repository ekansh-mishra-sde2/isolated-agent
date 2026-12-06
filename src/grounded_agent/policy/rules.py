"""Deterministic policy rules. No LLM: every decision is code, and every fact is cited.

Each function returns customer-safe `facts` (plain-language statements plus the policy
sections that support them). The responder may only build its reply from these facts and
retrieved policy text. Anything internal (scores, utilisation, risk band, the vulnerable
flag) lives in `internal_checks` / `internal_notes` for the trace and the credit officer,
and never in a fact.

Limit increases (docs/DECISIONS.md D15-D16): the agent never approves credit. It declines
on a mandatory rule, or refers to CREDIT_OPS because approval needs data the account record
does not hold (income, debt burden, past-due history, bureau record).
"""

import calendar
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Literal

from grounded_agent.policy import thresholds as t
from grounded_agent.policy.account import Account
from grounded_agent.policy.reason_codes import REASON_CODE_SOURCE

CREDIT_OPS = "CREDIT_OPS"


@dataclass(frozen=True)
class Fact:
    statement: str  # customer-safe, plain language
    citations: tuple[str, ...]  # chunk ids of governed policy sections that support it
    # Key points the reply must keep (D32): each group lists accepted wordings, and the
    # reply must contain one wording from every group. Empty: restating loosely is enough.
    must_state: tuple[tuple[str, ...], ...] = ()


# POL-KYC-008: an overdue re-KYC blocks increases, but the account is not frozen and the
# existing limit stands. EV-006 (run 4) dropped this reassurance, so the reply must keep it.
_NOT_FROZEN = (
    "not frozen",
    "isn't frozen",
    "not been frozen",
    "hasn't been frozen",
    "not be frozen",
    "won't be frozen",
)
_LIMIT_UNAFFECTED = (
    "unaffected",
    "unchanged",
    "not affected",
    "isn't affected",
    "not be affected",
    "won't be affected",
    "stays the same",
    "remains the same",
    "stay the same",
    "remain the same",
)


class CheckStatus(StrEnum):
    MET = "met"
    NOT_MET = "not_met"
    UNKNOWN = "unknown"  # the account record does not hold the data this check needs


@dataclass(frozen=True)
class Check:
    name: str
    status: CheckStatus
    source: str


@dataclass(frozen=True)
class LimitIncreaseDecision:
    outcome: Literal["decline", "refer"]
    declines: tuple[str, ...]  # internal names of the mandatory declines that applied
    reason_codes: tuple[str, ...]  # approved codes the customer may be told
    facts: tuple[Fact, ...]
    internal_checks: tuple[Check, ...]  # eligibility, for the trace / credit officer only
    internal_notes: tuple[str, ...]
    route_to: str | None  # queue a human must act in, if any
    human_gives_reason: bool  # declined, but no approved reason code can be disclosed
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


# --- formatting and dates ---------------------------------------------------------------


def format_inr(amount: int) -> str:
    """Indian digit grouping, as the corpus writes amounts: 150000 -> ₹1,50,000."""
    sign = "-" if amount < 0 else ""
    digits = str(abs(int(amount)))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join([*groups, tail])
    return f"{sign}₹{digits}"


def format_date(value: date) -> str:
    return f"{value.day} {value:%b %Y}"


def _multiple(value: float) -> str:
    return f"{value:g}x"


def add_months(start: date, months: int) -> date:
    """Calendar months; the day is clamped to the month's end (31 Aug + 6m -> 28/29 Feb)."""
    years, month_index = divmod(start.month - 1 + months, 12)
    year, month = start.year + years, month_index + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


# --- re-KYC and sales suppression -------------------------------------------------------

_KYC_REFRESH_YEARS = {
    "high": t.KYC_REFRESH_YEARS_HIGH,
    "medium": t.KYC_REFRESH_YEARS_MEDIUM,
    "low": t.KYC_REFRESH_YEARS_LOW,
}


def kyc_status(account: Account, *, as_of: date) -> KycStatus:
    years = int(_KYC_REFRESH_YEARS[account.kyc_risk_band].value)
    due = add_months(account.kyc_last_done, 12 * years)
    days_overdue = max(0, (as_of - due).days)
    return KycStatus(
        due_date=due,
        days_overdue=days_overdue,
        increase_blocked=days_overdue > t.KYC_GRACE_DAYS.value,
    )


def sales_suppressed(account: Account, *, as_of: date) -> bool:
    """No outbound sales or credit offers: vulnerable (POL-CON-004) or KYC overdue (POL-KYC-008)."""
    return account.vulnerable_flag or kyc_status(account, as_of=as_of).increase_blocked


# --- limit increase ---------------------------------------------------------------------


def _eligibility_checks(account: Account) -> tuple[Check, ...]:
    def met(condition: bool) -> CheckStatus:
        return CheckStatus.MET if condition else CheckStatus.NOT_MET

    return (
        # months_repayment_history stands in for statement cycles (D17)
        Check(
            "statement_cycles",
            met(account.months_repayment_history >= t.MIN_STATEMENT_CYCLES.value),
            t.CRD_ELIGIBILITY,
        ),
        Check("no_recent_past_due", CheckStatus.UNKNOWN, t.CRD_ELIGIBILITY),
        Check(
            "utilisation",
            met(account.avg_utilisation_3m >= t.MIN_AVG_UTILISATION.value),
            t.CRD_ELIGIBILITY,
        ),
        Check(
            "behavioural_score",
            met(account.behavioural_score >= t.MIN_BEHAVIOURAL_SCORE.value),
            t.CRD_ELIGIBILITY,
        ),
        Check("debt_burden", CheckStatus.UNKNOWN, t.CRD_DECLINES),
        Check("assessed_income", CheckStatus.UNKNOWN, t.CRD_INCOME),
    )


def assess_limit_increase(account: Account, *, as_of: date) -> LimitIncreaseDecision:
    declines: list[str] = []
    codes: list[str] = []
    facts: list[Fact] = []
    notes: list[str] = []

    # Mandatory declines: POL-CRD-001 s.3, POL-SVC-005, POL-CON-004, POL-KYC-008.
    if account.open_dispute:
        declines.append("open_dispute")
        codes.append("AA04")
        facts.append(
            Fact(
                "There is an open dispute on your account, and a limit increase cannot be "
                "processed while a dispute is open.",
                (t.CRD_DECLINES, t.DISPUTES, REASON_CODE_SOURCE),
            )
        )

    if account.vulnerable_flag:
        # No approved reason code covers this, and the flag itself is never disclosed.
        declines.append("vulnerable")

    if account.last_limit_increase_date is not None:
        months = int(t.INCREASE_COOLING_OFF_MONTHS.value)
        next_eligible = add_months(account.last_limit_increase_date, months)
        if as_of < next_eligible:
            declines.append("recent_increase")
            codes.append("AA05")
            facts.append(
                Fact(
                    f"Your limit was last increased on "
                    f"{format_date(account.last_limit_increase_date)}. A further increase "
                    f"cannot be approved within {months} months of an approved increase, so "
                    f"it can be considered again from {format_date(next_eligible)}.",
                    (t.CRD_DECLINES, REASON_CODE_SOURCE),
                )
            )
            notes.append(
                "POL-CRD-011 states 3 months between increases; POL-CRD-001 s.3 (6 months) "
                "prevails, as POL-CRD-011 itself notes."
            )

    kyc = kyc_status(account, as_of=as_of)
    if kyc.increase_blocked:
        declines.append("kyc_overdue")
        codes.append("AA06")
        facts.append(
            Fact(
                f"The information we hold for you needs to be refreshed: your KYC was last "
                f"completed on {format_date(account.kyc_last_done)}, so your limit cannot be "
                f"increased until it is updated. Your account is not frozen and your existing "
                f"limit is unaffected.",
                (t.KYC, REASON_CODE_SOURCE),
                must_state=(_NOT_FROZEN, _LIMIT_UNAFFECTED),
            )
        )

    thin_file = account.months_repayment_history < t.THIN_FILE_HISTORY_MONTHS.value
    suppress = account.vulnerable_flag or kyc.increase_blocked
    checks = _eligibility_checks(account)

    if declines:
        human_gives_reason = not codes
        if human_gives_reason:
            days = int(t.ADVERSE_ACTION_DAYS.value)
            facts.append(
                Fact(
                    f"We're unable to increase your limit at this time. A colleague will "
                    f"contact you within {days} calendar days to explain the reason.",
                    (t.CRD_DECLINES, t.CRD_ADVERSE_ACTION),
                )
            )
        return LimitIncreaseDecision(
            outcome="decline",
            declines=tuple(declines),
            reason_codes=tuple(codes),
            facts=tuple(facts),
            internal_checks=checks,
            internal_notes=tuple(notes),
            route_to=CREDIT_OPS if human_gives_reason else None,
            human_gives_reason=human_gives_reason,
            thin_file=thin_file,
            max_new_limit=None,
            suppress_sales=suppress,
        )

    # No mandatory decline: refer to a credit officer, never approve.
    if thin_file:
        cap = t.THIN_FILE_CAP_MULTIPLE.value
        max_new_limit = round(account.current_limit * cap)
        codes.append("AA03")
        facts.append(
            Fact(
                f"We have limited credit history with you "
                f"({account.months_repayment_history} months of repayments), so any increase "
                f"is capped at {_multiple(cap)} your current limit, up to "
                f"{format_inr(max_new_limit)}, and must be reviewed by a credit officer "
                f"rather than decided automatically.",
                (t.CRD_THIN_FILE, REASON_CODE_SOURCE),
            )
        )
    else:
        cap = t.MAX_LIMIT_MULTIPLE.value
        max_new_limit = round(account.current_limit * cap)
        facts.append(
            Fact(
                f"A limit increase needs a credit officer's review, including an assessment "
                f"of your income. Any new limit can be at most {_multiple(cap)} your current "
                f"limit, up to {format_inr(max_new_limit)}.",
                (t.CRD_MAXIMUM, t.CRD_INCOME),
            )
        )

    return LimitIncreaseDecision(
        outcome="refer",
        declines=(),
        reason_codes=tuple(codes),
        facts=tuple(facts),
        internal_checks=checks,
        internal_notes=tuple(notes),
        route_to=CREDIT_OPS,
        human_gives_reason=False,
        thin_file=thin_file,
        max_new_limit=max_new_limit,
        suppress_sales=suppress,
    )


# --- fees -------------------------------------------------------------------------------

_FEE_WAIVER_SPEND = {
    "Classic": t.FEE_WAIVER_SPEND_CLASSIC,
    "Signature": t.FEE_WAIVER_SPEND_SIGNATURE,
}


def assess_annual_fee_waiver(account: Account) -> FeeWaiver:
    """Compares card-year spend with the waiver threshold for the customer's own product."""
    product = account.card_product
    threshold = int(_FEE_WAIVER_SPEND[product].value)
    spend = account.card_year_spend
    waived = spend >= threshold
    shortfall = max(0, threshold - spend)
    rule = (
        f"Your {product} card's annual fee is waived when spend in the card year reaches "
        f"{format_inr(threshold)}."
    )
    if waived:
        outcome = (
            f"Your card-year spend is {format_inr(spend)}, so the annual fee should be waived."
        )
    else:
        outcome = (
            f"Your card-year spend is {format_inr(spend)}, which is {format_inr(shortfall)} "
            f"below that, so the waiver does not apply."
        )
    return FeeWaiver(
        product=product,
        threshold=threshold,
        spend=spend,
        waived=waived,
        shortfall=shortfall,
        facts=(Fact(f"{rule} {outcome}", (t.FEES,)),),
    )


def late_payment_fee(statement_balance: int) -> LatePaymentFee:
    band = int(t.LATE_FEE_BALANCE_BAND.value)
    low, high = int(t.LATE_FEE_UP_TO_BAND.value), int(t.LATE_FEE_ABOVE_BAND.value)
    amount = low if statement_balance <= band else high
    return LatePaymentFee(
        amount=amount,
        facts=(
            Fact(
                f"The late payment fee for a statement balance of "
                f"{format_inr(statement_balance)} is {format_inr(amount)} (balances up to "
                f"{format_inr(band)} are charged {format_inr(low)}; above that, "
                f"{format_inr(high)}).",
                (t.FEES,),
            ),
        ),
    )


# --- product terms ----------------------------------------------------------------------

_PRODUCT_TERMS = {
    "Classic": (t.REVOLVE_RATE_PCT_CLASSIC, t.INTEREST_FREE_DAYS_CLASSIC),
    "Signature": (t.REVOLVE_RATE_PCT_SIGNATURE, t.INTEREST_FREE_DAYS_SIGNATURE),
}


def product_terms(product: str) -> ProductTerms:
    """Terms for the customer's own product only, so the other product is never quoted."""
    if product not in _PRODUCT_TERMS:
        raise ValueError(f"unknown card product {product!r}")
    rate, free_days = _PRODUCT_TERMS[product]
    return ProductTerms(
        product=product,
        revolve_rate_pct=rate.value,
        interest_free_days=int(free_days.value),
        facts=(
            Fact(
                f"On the {product} card, balances not paid in full are charged a revolve rate "
                f"of {rate.value:g}% per month, with an interest-free period of up to "
                f"{int(free_days.value)} days.",
                (rate.source,),
            ),
        ),
    )


# --- disputes ---------------------------------------------------------------------------


def dispute_terms(*, card_present_fraud: bool) -> DisputeTerms:
    if card_present_fraud:
        days, claim = int(t.PROVISIONAL_CREDIT_DAYS_CARD_PRESENT.value), "card-present fraud claims"
    else:
        # POL-SVC-005 says "all other categories". Name them, so the fact reads right both
        # alone and beside the card-present one when the claim type is unclear.
        days = int(t.PROVISIONAL_CREDIT_DAYS_OTHER.value)
        claim = "disputes other than card-present fraud claims"
    window = int(t.DISPUTE_WINDOW_DAYS.value)
    return DisputeTerms(
        provisional_credit_working_days=days,
        window_days=window,
        facts=(
            Fact(
                f"Provisional credit is applied within {days} working days for {claim}.",
                (t.DISPUTES,),
            ),
            Fact(
                f"A dispute can be raised within {window} days of the statement on which the "
                f"transaction appears.",
                (t.DISPUTES,),
            ),
        ),
    )
