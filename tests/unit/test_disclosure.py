"""What the LLM may see and cite about a customer (docs/DECISIONS.md D19).

- The responder gets a customer-safe account summary, never the raw record.
- POL-CON-004 is never citable for a vulnerable customer: citing it discloses the flag.
- The other card product's terms section is never citable (EV-008: do not quote it).
"""

import re

import pytest

from grounded_agent.policy.account import Account
from grounded_agent.policy.disclosure import (
    NOT_CITABLE_FOR_CUSTOMER,
    account_summary,
    hidden_sources,
)
from grounded_agent.policy.rules import format_date

CUSTOMERS = [f"CUST-{n}" for n in range(2000, 2010)]


@pytest.fixture
def account(accounts):
    def build(customer_id: str, **overrides) -> Account:
        return Account.model_validate({**accounts[customer_id], **overrides})

    return build


def test_summary_states_customer_observable_figures(account):
    acct = account("CUST-2000")
    summary = account_summary(acct)
    for line in (
        "Card product: Signature",
        "Credit limit: ₹1,20,000",
        "Statement balance: ₹18,700",
        "Minimum due: ₹935",
        "Payment due date: 8 Sep 2026",
        "Card-year spend: ₹1,62,000",
        "Open dispute: no",
        f"KYC last completed: {format_date(acct.kyc_last_done)}",
        "Months of repayment history: 40",
    ):
        assert line in summary


def test_summary_states_last_increase_or_none(account):
    assert "Last limit increase: 19 Jun 2026" in account_summary(account("CUST-2001"))
    no_increase = account("CUST-2000", last_limit_increase_date=None)
    assert "Last limit increase: none recorded" in account_summary(no_increase)
    assert "Open dispute: yes" in account_summary(account("CUST-2003"))


@pytest.mark.parametrize("customer_id", CUSTOMERS)
def test_summary_never_contains_internal_values(account, customer_id):
    acct = account(customer_id)
    summary = account_summary(acct)
    lowered = summary.lower()
    assert not re.search(rf"(?<![\d,]){acct.behavioural_score}(?![\d,])", summary)
    utilisation = acct.avg_utilisation_3m
    assert f"{utilisation:g}" not in summary
    assert f"{round(utilisation * 100)}%" not in summary
    assert not re.search(rf"\b{acct.kyc_risk_band}\b", lowered)
    assert "risk" not in lowered
    assert "vulnerab" not in lowered
    assert "score" not in lowered
    assert "utilis" not in lowered
    assert acct.customer_id not in summary


def test_vulnerable_customer_cannot_be_cited_the_vulnerable_policy(account):
    hidden = hidden_sources(account("CUST-2006"))
    assert hidden["POL-CON-004"] == NOT_CITABLE_FOR_CUSTOMER
    assert "POL-CON-004" not in hidden_sources(account("CUST-2000"))


def test_other_products_terms_are_hidden(account):
    assert set(hidden_sources(account("CUST-2004"))) == {"POL-PRD-010#2"}  # Classic
    assert set(hidden_sources(account("CUST-2000"))) == {"POL-PRD-010#1"}  # Signature
    assert set(hidden_sources(account("CUST-2006"))) == {"POL-CON-004", "POL-PRD-010#1"}


@pytest.mark.parametrize("customer_id", CUSTOMERS)
def test_hidden_reasons_never_disclose_the_flag(account, customer_id):
    for reason in hidden_sources(account(customer_id)).values():
        assert "vulnerab" not in reason.lower()
