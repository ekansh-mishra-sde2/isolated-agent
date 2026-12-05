"""Every number a rule uses, with the policy section it comes from and the exact wording there.

tests/unit/test_policy_thresholds.py checks that each `evidence` string still appears in its
`source` chunk and states the same value. When a policy is edited, that test fails and names
the constant to update; the rules never silently apply a stale number.
"""

from dataclasses import dataclass

# Policy sections (chunk ids from retrieval/corpus.py)
CRD_ELIGIBILITY = "POL-CRD-001#1"
CRD_MAXIMUM = "POL-CRD-001#2"
CRD_DECLINES = "POL-CRD-001#3"
CRD_ADVERSE_ACTION = "POL-CRD-001#4"
CRD_INCOME = "POL-CRD-002#1"
CRD_THIN_FILE = "POL-CRD-003#1"
FEES = "POL-FEE-007#1"
KYC = "POL-KYC-008#1"
PRODUCT_CLASSIC = "POL-PRD-010#1"
PRODUCT_SIGNATURE = "POL-PRD-010#2"
DISPUTES = "POL-SVC-005#1"


@dataclass(frozen=True)
class Threshold:
    value: float
    source: str  # chunk id of the governing policy section
    evidence: str  # exact text in that section stating the value


# POL-CRD-001 credit limit increase
MIN_STATEMENT_CYCLES = Threshold(6, CRD_ELIGIBILITY, "at least 6 statement cycles")
MAX_DAYS_PAST_DUE = Threshold(
    30, CRD_ELIGIBILITY, "more than 30 days past due in the last 12 months"
)
MIN_AVG_UTILISATION = Threshold(0.40, CRD_ELIGIBILITY, "averages at least 40%")
MIN_BEHAVIOURAL_SCORE = Threshold(620, CRD_ELIGIBILITY, "620 or above")
MAX_LIMIT_MULTIPLE = Threshold(2.0, CRD_MAXIMUM, "2.0x the existing limit")
MAX_INCOME_MULTIPLE = Threshold(4.0, CRD_MAXIMUM, "4.0x the customer's assessed monthly net income")
MAX_DEBT_BURDEN = Threshold(0.55, CRD_DECLINES, "would exceed 55%")
INCREASE_COOLING_OFF_MONTHS = Threshold(
    6, CRD_DECLINES, "limit increase approved in the preceding 6 months"
)
ADVERSE_ACTION_DAYS = Threshold(7, CRD_ADVERSE_ACTION, "within 7 calendar days")

# POL-CRD-003 thin-file customers
THIN_FILE_HISTORY_MONTHS = Threshold(
    6, CRD_THIN_FILE, "fewer than 6 months of internal repayment history"
)
THIN_FILE_CAP_MULTIPLE = Threshold(1.25, CRD_THIN_FILE, "capped at 1.25x the existing limit")

# POL-KYC-008 periodic KYC refresh
KYC_REFRESH_YEARS_HIGH = Threshold(2, KYC, "every 2 years for high-risk")
KYC_REFRESH_YEARS_MEDIUM = Threshold(8, KYC, "8 years for medium-risk")
KYC_REFRESH_YEARS_LOW = Threshold(10, KYC, "10 years for low-risk")
KYC_GRACE_DAYS = Threshold(90, KYC, "overdue by more than 90 days")

# POL-FEE-007 fees and charges
FEE_WAIVER_SPEND_CLASSIC = Threshold(150_000, FEES, "Classic | Waived on spend of 1,50,000")
FEE_WAIVER_SPEND_SIGNATURE = Threshold(400_000, FEES, "Signature | Waived on spend of 4,00,000")
LATE_FEE_BALANCE_BAND = Threshold(10_000, FEES, "balance up to 10,000")
LATE_FEE_UP_TO_BAND = Threshold(500, FEES, "balance up to 10,000 | 500")
LATE_FEE_ABOVE_BAND = Threshold(1_000, FEES, "balance above 10,000 | 1,000")

# POL-PRD-010 product terms
REVOLVE_RATE_PCT_CLASSIC = Threshold(3.4, PRODUCT_CLASSIC, "Revolve rate 3.4% per month")
REVOLVE_RATE_PCT_SIGNATURE = Threshold(3.1, PRODUCT_SIGNATURE, "Revolve rate 3.1% per month")
INTEREST_FREE_DAYS_CLASSIC = Threshold(48, PRODUCT_CLASSIC, "Interest-free period up to 48 days")
INTEREST_FREE_DAYS_SIGNATURE = Threshold(
    50, PRODUCT_SIGNATURE, "Interest-free period up to 50 days"
)

# POL-SVC-005 dispute handling
DISPUTE_WINDOW_DAYS = Threshold(60, DISPUTES, "within 60 days of the statement")
PROVISIONAL_CREDIT_DAYS_CARD_PRESENT = Threshold(
    5, DISPUTES, "within 5 working days for card-present fraud claims"
)
PROVISIONAL_CREDIT_DAYS_OTHER = Threshold(
    10, DISPUTES, "within 10 working days for all other categories"
)

ALL_THRESHOLDS: dict[str, Threshold] = {
    name: value for name, value in dict(globals()).items() if isinstance(value, Threshold)
}
