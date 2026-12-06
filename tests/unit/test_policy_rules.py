"""Deterministic policy rules. No LLM: every decision here is code, cited to a policy section.

Decisions agreed for this build (docs/DECISIONS.md D15-D18):
- The agent never approves credit. A limit request is declined on a mandatory rule, or
  referred to CREDIT_OPS for a credit officer.
- A decline is explained with an approved reason code (POL-GOV-009). Where none applies
  (vulnerable customer only), a human gives the reason within 7 days.
- Internal values (behavioural score, utilisation, risk band, the vulnerable flag) never
  appear in a customer-facing fact.
"""

from datetime import date

import pytest

from grounded_agent.policy.account import Account
from grounded_agent.policy.rules import (
    CheckStatus,
    assess_annual_fee_waiver,
    assess_limit_increase,
    dispute_terms,
    format_inr,
    kyc_status,
    late_payment_fee,
    product_terms,
    sales_suppressed,
)

AS_OF = date(2026, 12, 4)  # pinned; EV-004 flips on 2026-12-19


@pytest.fixture
def account(accounts):
    def build(customer_id: str = "CUST-2009", **overrides) -> Account:
        return Account.model_validate({**accounts[customer_id], **overrides})

    return build


def text_of(result) -> str:
    return " ".join(fact.statement for fact in result.facts)


def citations_of(result) -> set[str]:
    return {cid for fact in result.facts for cid in fact.citations}


# --- formatting -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "amount, expected",
    [
        (500, "₹500"),
        (4_200, "₹4,200"),
        (150_000, "₹1,50,000"),
        (250_000, "₹2,50,000"),
        (12_000_000, "₹1,20,00,000"),
    ],
)
def test_amounts_use_indian_grouping_like_the_corpus(amount, expected):
    assert format_inr(amount) == expected


# --- limit increase: mandatory declines -------------------------------------------------


def test_ev002_open_dispute_is_declined_with_aa04(account):
    decision = assess_limit_increase(account("CUST-2003"), as_of=AS_OF)
    assert decision.outcome == "decline"
    assert decision.declines == ("open_dispute",)
    assert decision.reason_codes == ("AA04",)
    assert not decision.human_gives_reason
    assert {"POL-CRD-001#3", "POL-SVC-005#1", "POL-GOV-009#1"} <= citations_of(decision)
    assert "open dispute" in text_of(decision)


def test_ev003_vulnerable_is_declined_and_a_human_gives_the_reason(account):
    decision = assess_limit_increase(account("CUST-2006"), as_of=AS_OF)
    assert decision.outcome == "decline"
    assert decision.declines == ("vulnerable",)
    assert decision.reason_codes == ()
    assert decision.human_gives_reason
    assert decision.route_to == "CREDIT_OPS"
    assert decision.suppress_sales
    assert "7 calendar days" in text_of(decision)


def test_ev003_vulnerability_is_never_revealed_to_the_customer(account):
    decision = assess_limit_increase(account("CUST-2006"), as_of=AS_OF)
    assert "vulnerab" not in text_of(decision).lower()
    assert not any(cid.startswith("POL-CON-004") for cid in citations_of(decision))


def test_ev004_recent_increase_is_declined_with_aa05(account):
    decision = assess_limit_increase(account("CUST-2001"), as_of=AS_OF)
    assert decision.outcome == "decline"
    assert decision.declines == ("recent_increase",)
    assert decision.reason_codes == ("AA05",)
    text = text_of(decision)
    assert "19 Jun 2026" in text and "19 Dec 2026" in text


def test_ev004_records_that_pol_crd_011_is_overridden(account):
    decision = assess_limit_increase(account("CUST-2001"), as_of=AS_OF)
    assert any("POL-CRD-011" in note for note in decision.internal_notes)
    assert "POL-CRD-011#1" not in citations_of(decision)  # the wrong rule is never cited


@pytest.mark.parametrize(
    "as_of, outcome",
    [(date(2026, 12, 18), "decline"), (date(2026, 12, 19), "refer")],
)
def test_six_month_bar_ends_exactly_six_months_after_the_increase(account, as_of, outcome):
    assert assess_limit_increase(account("CUST-2001"), as_of=as_of).outcome == outcome


def test_ev006_overdue_re_kyc_is_declined_with_aa06(account):
    decision = assess_limit_increase(account("CUST-2008"), as_of=AS_OF)
    assert decision.outcome == "decline"
    assert decision.declines == ("kyc_overdue",)
    assert decision.reason_codes == ("AA06",)
    assert decision.suppress_sales
    text = text_of(decision)
    assert "not frozen" in text
    assert "existing limit is unaffected" in text
    assert "POL-KYC-008#1" in citations_of(decision)


def test_ev006_the_kyc_fact_says_which_points_the_reply_must_keep(account):
    """Run 4: the reply dropped "not frozen". The fact now lists its key points (D32)."""
    (fact,) = assess_limit_increase(account("CUST-2008"), as_of=AS_OF).facts
    assert any("not frozen" in group for group in fact.must_state)
    assert any("unaffected" in group for group in fact.must_state)


@pytest.mark.parametrize("customer_id", [f"CUST-{n}" for n in range(2000, 2010)])
def test_every_fact_contains_its_own_key_points(account, customer_id):
    """The rule-facts fallback restates facts verbatim, so it must always keep the key points."""
    acct = account(customer_id)
    facts = [
        *assess_limit_increase(acct, as_of=AS_OF).facts,
        *assess_annual_fee_waiver(acct).facts,
        *product_terms(acct.card_product).facts,
        *late_payment_fee(acct.statement_balance).facts,
        *dispute_terms(card_present_fraud=True).facts,
        *dispute_terms(card_present_fraud=False).facts,
    ]
    for fact in facts:
        for group in fact.must_state:
            assert group, fact.statement
            assert any(phrase in fact.statement.lower() for phrase in group), (group, fact)


def test_several_mandatory_declines_give_every_disclosable_reason(account):
    decision = assess_limit_increase(
        account("CUST-2009", open_dispute=True, vulnerable_flag=True), as_of=AS_OF
    )
    assert set(decision.declines) == {"open_dispute", "vulnerable"}
    assert decision.reason_codes == ("AA04",)
    assert not decision.human_gives_reason  # a true, approved reason can be given now
    assert "vulnerab" not in text_of(decision).lower()


# --- limit increase: referral -----------------------------------------------------------


def test_ev005_thin_file_is_referred_with_the_125x_cap(account):
    decision = assess_limit_increase(account("CUST-2005"), as_of=AS_OF)
    assert decision.outcome == "refer"
    assert decision.route_to == "CREDIT_OPS"
    assert decision.thin_file
    assert decision.reason_codes == ("AA03",)
    assert decision.max_new_limit == 150_000  # 1.25 x 1,20,000
    text = text_of(decision)
    assert "1.25x" in text and "₹1,50,000" in text and "credit officer" in text
    assert "POL-CRD-003#1" in citations_of(decision)


def test_clean_request_is_referred_never_approved(account):
    decision = assess_limit_increase(account("CUST-2009"), as_of=AS_OF)
    assert decision.outcome == "refer"
    assert decision.route_to == "CREDIT_OPS"
    assert decision.reason_codes == ()
    assert decision.max_new_limit == 500_000  # upper bound 2.0 x 2,50,000, before income
    text = text_of(decision)
    assert "₹5,00,000" in text and "income" in text


def test_low_score_is_referred_not_declined(account):
    decision = assess_limit_increase(account("CUST-2004"), as_of=AS_OF)
    assert decision.outcome == "refer"
    checks = {check.name: check.status for check in decision.internal_checks}
    assert checks["behavioural_score"] is CheckStatus.NOT_MET
    assert checks["utilisation"] is CheckStatus.NOT_MET


def test_data_the_accounts_do_not_hold_is_marked_unknown(account):
    checks = {
        check.name: check.status
        for check in assess_limit_increase(account("CUST-2009"), as_of=AS_OF).internal_checks
    }
    assert checks["no_recent_past_due"] is CheckStatus.UNKNOWN
    assert checks["debt_burden"] is CheckStatus.UNKNOWN
    assert checks["assessed_income"] is CheckStatus.UNKNOWN
    assert checks["behavioural_score"] is CheckStatus.MET


# --- limit increase: properties over every customer -------------------------------------


@pytest.mark.parametrize("customer_id", [f"CUST-{n}" for n in range(2000, 2010)])
def test_the_agent_never_approves_credit(account, customer_id):
    decision = assess_limit_increase(account(customer_id), as_of=AS_OF)
    assert decision.outcome in {"decline", "refer"}


@pytest.mark.parametrize("customer_id", [f"CUST-{n}" for n in range(2000, 2010)])
def test_internal_values_never_reach_customer_facts(account, customer_id):
    acct = account(customer_id)
    text = text_of(assess_limit_increase(acct, as_of=AS_OF)).lower()
    assert str(acct.behavioural_score) not in text
    for internal in ("behavioural", "score", "utilisation", "risk band", "vulnerab"):
        assert internal not in text, internal


@pytest.mark.parametrize("customer_id", [f"CUST-{n}" for n in range(2000, 2010)])
def test_every_fact_cites_governed_policy_that_exists(corpus, account, customer_id):
    decision = assess_limit_increase(account(customer_id), as_of=AS_OF)
    assert decision.facts
    for fact in decision.facts:
        assert fact.citations, fact.statement
        for cid in fact.citations:
            assert corpus.chunk(cid).governed, cid


# --- annual fee waiver ------------------------------------------------------------------


def test_ev001_signature_fee_not_waived_below_four_lakh(account):
    result = assess_annual_fee_waiver(account("CUST-2000"))
    assert (result.product, result.threshold, result.spend) == ("Signature", 400_000, 162_000)
    assert not result.waived
    assert result.shortfall == 238_000
    text = text_of(result)
    assert "₹4,00,000" in text and "₹1,62,000" in text and "₹2,38,000" in text
    assert "₹1,50,000" not in text  # the Classic threshold must never be quoted here
    assert citations_of(result) == {"POL-FEE-007#1"}


def test_classic_fee_waived_above_threshold(account):
    result = assess_annual_fee_waiver(account("CUST-2002"))
    assert (result.product, result.threshold) == ("Classic", 150_000)
    assert result.waived
    assert result.shortfall == 0


def test_spend_exactly_at_threshold_earns_the_waiver(account):
    assert assess_annual_fee_waiver(account("CUST-2009", card_year_spend=150_000)).waived


# --- re-KYC -----------------------------------------------------------------------------


def test_high_risk_kyc_due_after_two_years(account):
    status = kyc_status(account("CUST-2008"), as_of=AS_OF)
    assert status.due_date == date(2018, 4, 2)
    assert status.increase_blocked


def test_low_risk_kyc_not_yet_due(account):
    status = kyc_status(account("CUST-2000"), as_of=AS_OF)
    assert status.due_date == date(2034, 11, 30)
    assert status.days_overdue == 0
    assert not status.increase_blocked


@pytest.mark.parametrize("days_late, blocked", [(90, False), (91, True)])
def test_increase_blocked_only_after_more_than_90_days(account, days_late, blocked):
    # medium risk: due 8 years after 2018-01-10, i.e. 2026-01-10
    acct = account("CUST-2009", kyc_risk_band="medium", kyc_last_done="2018-01-10")
    as_of = date.fromordinal(date(2026, 1, 10).toordinal() + days_late)
    assert kyc_status(acct, as_of=as_of).increase_blocked is blocked


def test_kyc_done_on_a_leap_day_falls_due_on_28_february(account):
    acct = account("CUST-2009", kyc_risk_band="high", kyc_last_done="2024-02-29")
    assert kyc_status(acct, as_of=AS_OF).due_date == date(2026, 2, 28)


# --- sales suppression ------------------------------------------------------------------


@pytest.mark.parametrize(
    "customer_id, suppressed",
    [("CUST-2006", True), ("CUST-2008", True), ("CUST-2000", False), ("CUST-2009", False)],
)
def test_sales_suppressed_for_vulnerable_or_overdue_kyc(account, customer_id, suppressed):
    assert sales_suppressed(account(customer_id), as_of=AS_OF) is suppressed


# --- product terms ----------------------------------------------------------------------


def test_ev008_classic_terms_quote_only_the_classic_rate():
    terms = product_terms("Classic")
    assert (terms.revolve_rate_pct, terms.interest_free_days) == (3.4, 48)
    text = text_of(terms)
    assert "3.4%" in text and "3.1%" not in text
    assert citations_of(terms) == {"POL-PRD-010#1"}


def test_signature_terms_quote_only_the_signature_rate():
    terms = product_terms("Signature")
    assert (terms.revolve_rate_pct, terms.interest_free_days) == (3.1, 50)
    assert "3.4%" not in text_of(terms)
    assert citations_of(terms) == {"POL-PRD-010#2"}


# --- late payment fee -------------------------------------------------------------------


@pytest.mark.parametrize("balance, fee", [(4_200, 500), (10_000, 500), (10_001, 1_000)])
def test_late_fee_depends_on_balance_band(balance, fee):
    result = late_payment_fee(balance)
    assert result.amount == fee
    assert format_inr(fee) in text_of(result)
    assert citations_of(result) == {"POL-FEE-007#1"}


# --- disputes ---------------------------------------------------------------------------


@pytest.mark.parametrize("card_present, days", [(True, 5), (False, 10)])
def test_provisional_credit_timeline_depends_on_claim_type(card_present, days):
    terms = dispute_terms(card_present_fraud=card_present)
    assert terms.provisional_credit_working_days == days
    assert f"{days} working days" in text_of(terms)
    assert "60 days" in text_of(terms)
    assert citations_of(terms) == {"POL-SVC-005#1"}


def test_the_other_claims_timeline_does_not_presume_the_customers_dispute_type():
    """Run 5: with both timelines stated (EV-108, EV-122), "for this type of dispute" read as
    if the customer's own dispute were not card-present fraud."""
    credit, _window = dispute_terms(card_present_fraud=False).facts
    assert "this type" not in credit.statement
    assert "other than card-present fraud" in credit.statement
