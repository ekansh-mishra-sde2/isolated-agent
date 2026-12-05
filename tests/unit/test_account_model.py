"""The account record from get_account_state, validated before any rule reads it."""

from datetime import date

import pytest
from pydantic import ValidationError

from grounded_agent.policy.account import Account


def test_every_supplied_account_validates(accounts):
    for record in accounts.values():
        Account.model_validate(record)


def test_dates_are_parsed(accounts):
    account = Account.model_validate(accounts["CUST-2001"])
    assert account.last_limit_increase_date == date(2026, 6, 19)
    assert account.kyc_last_done == date(2024, 11, 30)


def test_missing_last_increase_is_none(accounts):
    assert Account.model_validate(accounts["CUST-2000"]).last_limit_increase_date is None


def test_unknown_card_product_is_rejected(accounts):
    with pytest.raises(ValidationError):
        Account.model_validate({**accounts["CUST-2000"], "card_product": "Platinum"})


def test_unknown_kyc_risk_band_is_rejected(accounts):
    with pytest.raises(ValidationError):
        Account.model_validate({**accounts["CUST-2000"], "kyc_risk_band": "extreme"})


def test_missing_field_is_rejected(accounts):
    record = dict(accounts["CUST-2000"])
    del record["open_dispute"]
    with pytest.raises(ValidationError):
        Account.model_validate(record)


def test_unexpected_field_is_rejected_so_contract_drift_is_visible(accounts):
    with pytest.raises(ValidationError):
        Account.model_validate({**accounts["CUST-2000"], "credit_bureau_score": 780})
