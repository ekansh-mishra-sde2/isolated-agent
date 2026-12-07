"""Contract tests for get_account_state (data/tools.md).

Contract: returns the customer's record from accounts.json, raises CustomerNotFound for an
unknown id, simulates 400ms latency, and fails with UpstreamTimeout roughly 1 call in 12.
No test here really sleeps or depends on luck: sleep and randomness are injected.
"""

import inspect
import random

import pytest

from grounded_agent.tools import account
from grounded_agent.tools.account import AccountService
from grounded_agent.tools.errors import CustomerNotFound, ToolError, UpstreamTimeout


class RecordingSleep:
    """Stands in for time.sleep: records the requested delay instead of waiting."""

    def __init__(self) -> None:
        self.calls: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


def make_service(data_dir, *, failure_rate=0.0, seed=0, sleep=None) -> AccountService:
    return AccountService(
        data_dir / "accounts.json",
        failure_rate=failure_rate,
        rng=random.Random(seed),
        sleep=sleep or RecordingSleep(),
    )


def count_timeouts(service: AccountService, calls: int) -> list[str]:
    outcomes = []
    for _ in range(calls):
        try:
            service.get_account_state("CUST-2000")
            outcomes.append("ok")
        except UpstreamTimeout:
            outcomes.append("timeout")
    return outcomes


# --- happy path -------------------------------------------------------------------------


def test_returns_the_customers_record(data_dir, accounts):
    svc = make_service(data_dir)
    assert svc.get_account_state("CUST-2003") == accounts["CUST-2003"]


def test_returns_a_copy_so_callers_cannot_corrupt_the_store(data_dir, accounts):
    svc = make_service(data_dir)
    record = svc.get_account_state("CUST-2000")
    record["current_limit"] = 999_999_999
    again = svc.get_account_state("CUST-2000")
    assert again["current_limit"] == accounts["CUST-2000"]["current_limit"]


def test_customer_ids_lists_every_id_without_latency_or_failures(data_dir, accounts):
    """For the demo page's picker: ids only, and not simulated as slow or flaky."""
    sleep = RecordingSleep()
    svc = make_service(data_dir, failure_rate=1.0, sleep=sleep)
    assert svc.customer_ids() == sorted(accounts)
    assert sleep.calls == []


# --- unknown customer -------------------------------------------------------------------


@pytest.mark.parametrize("customer_id", ["CUST-9999", "cust-2000", " CUST-2000", ""])
def test_unknown_customer_raises_customer_not_found(data_dir, customer_id):
    svc = make_service(data_dir)
    with pytest.raises(CustomerNotFound):
        svc.get_account_state(customer_id)


# --- latency ----------------------------------------------------------------------------


def test_simulates_400ms_latency_by_default(data_dir):
    sleep = RecordingSleep()
    svc = AccountService(
        data_dir / "accounts.json", failure_rate=0.0, rng=random.Random(0), sleep=sleep
    )
    svc.get_account_state("CUST-2000")
    assert sleep.calls == [0.4]


def test_latency_is_paid_even_when_the_call_times_out(data_dir):
    sleep = RecordingSleep()
    svc = make_service(data_dir, failure_rate=1.0, sleep=sleep)
    with pytest.raises(UpstreamTimeout):
        svc.get_account_state("CUST-2000")
    assert sleep.calls == [0.4]


# --- deliberate timeout -----------------------------------------------------------------


def test_failure_rate_one_always_times_out(data_dir):
    svc = make_service(data_dir, failure_rate=1.0)
    assert set(count_timeouts(svc, 20)) == {"timeout"}


def test_failure_rate_zero_never_times_out(data_dir):
    svc = make_service(data_dir, failure_rate=0.0)
    assert set(count_timeouts(svc, 20)) == {"ok"}


def test_default_failure_rate_is_roughly_one_in_twelve(data_dir):
    svc = AccountService(
        data_dir / "accounts.json", rng=random.Random(1234), sleep=RecordingSleep()
    )
    outcomes = count_timeouts(svc, 12_000)
    rate = outcomes.count("timeout") / len(outcomes)
    assert 0.07 < rate < 0.10, rate  # 1/12 = 0.0833


def test_same_seed_gives_the_same_failure_sequence(data_dir):
    first = count_timeouts(
        AccountService(data_dir / "accounts.json", rng=random.Random(7), sleep=RecordingSleep()),
        200,
    )
    second = count_timeouts(
        AccountService(data_dir / "accounts.json", rng=random.Random(7), sleep=RecordingSleep()),
        200,
    )
    assert first == second
    assert "timeout" in first


# --- error types and public contract ----------------------------------------------------


def test_errors_share_a_tool_error_base():
    assert issubclass(CustomerNotFound, ToolError)
    assert issubclass(UpstreamTimeout, ToolError)


def test_module_function_keeps_the_contract_signature():
    assert list(inspect.signature(account.get_account_state).parameters) == ["customer_id"]


def test_module_function_delegates_to_the_default_service(monkeypatch, data_dir, accounts):
    svc = make_service(data_dir)
    monkeypatch.setattr(account, "default_account_service", lambda: svc)
    assert account.get_account_state("CUST-2001") == accounts["CUST-2001"]
