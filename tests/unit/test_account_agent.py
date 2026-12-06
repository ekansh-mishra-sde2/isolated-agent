"""Account agent: fetch the session customer's account through a flaky upstream (D22).

Agreed for this build:
- UpstreamTimeout is retried: up to 3 attempts, waiting 0.2s then 0.4s, and no retry starts
  once waiting for it would pass a 2s budget.
- CustomerNotFound is permanent: no retry. Other tool errors and invalid records mean
  "unavailable", with no retry. Anything that is not a tool error is a bug and propagates.
- When the account cannot be used, the customer gets a designed message with no figures.
No test sleeps: time and sleep are a fake clock.
"""

import random

import pytest

from grounded_agent.agents.account_agent import (
    ACCOUNT_UNAVAILABLE_MESSAGE,
    CUSTOMER_NOT_FOUND_MESSAGE,
    fetch_account,
)
from grounded_agent.policy.account import Account
from grounded_agent.tools.account import AccountService
from grounded_agent.tools.errors import CustomerNotFound, ToolError, UpstreamTimeout


class FakeClock:
    """A clock that only moves when something sleeps or a fake tool call takes time."""

    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class ScriptedTool:
    """Each call takes `latency` on the fake clock, then returns or raises the next outcome."""

    def __init__(self, clock: FakeClock, *outcomes, latency: float = 0.4) -> None:
        self.clock = clock
        self.outcomes = list(outcomes)
        self.latency = latency
        self.calls: list[str] = []

    def __call__(self, customer_id: str) -> dict:
        self.calls.append(customer_id)
        self.clock.now += self.latency
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def record(accounts) -> dict:
    return accounts["CUST-2003"]


def fetch(tool: ScriptedTool, clock: FakeClock, **kwargs):
    return fetch_account("CUST-2003", get_state=tool, sleep=clock.sleep, clock=clock, **kwargs)


class Bug(Exception):
    """A programming error, deliberately not a ToolError (nor a RuntimeError)."""


# --- success and retries ----------------------------------------------------------------


def test_first_try_success(clock, record):
    tool = ScriptedTool(clock, record)
    lookup = fetch(tool, clock)
    assert lookup.status == "ok"
    assert lookup.account == Account.model_validate(record)
    assert lookup.customer_id == "CUST-2003"
    assert lookup.attempts == 1
    assert lookup.errors == ()
    assert clock.sleeps == []
    assert tool.calls == ["CUST-2003"]
    assert lookup.elapsed_s == pytest.approx(0.4)


def test_a_timeout_is_retried_after_backing_off(clock, record):
    tool = ScriptedTool(clock, UpstreamTimeout("slow"), record)
    lookup = fetch(tool, clock)
    assert lookup.status == "ok"
    assert lookup.attempts == 2
    assert clock.sleeps == [0.2]
    assert len(lookup.errors) == 1
    assert lookup.errors[0].startswith("UpstreamTimeout")
    assert lookup.elapsed_s == pytest.approx(0.4 + 0.2 + 0.4)


def test_three_timeouts_mean_unavailable(clock):
    tool = ScriptedTool(clock, *(UpstreamTimeout("slow") for _ in range(3)))
    lookup = fetch(tool, clock)
    assert lookup.status == "unavailable"
    assert lookup.account is None
    assert lookup.attempts == 3
    assert clock.sleeps == [0.2, 0.4]
    assert len(lookup.errors) == 3


def test_no_retry_starts_past_the_time_budget(clock):
    tool = ScriptedTool(clock, UpstreamTimeout("slow"), {})
    lookup = fetch(tool, clock, budget_s=0.5)  # 0.4 elapsed + 0.2 wait > 0.5
    assert lookup.status == "unavailable"
    assert lookup.attempts == 1
    assert clock.sleeps == []


def test_attempts_and_backoff_are_configurable(clock, record):
    tool = ScriptedTool(clock, UpstreamTimeout("a"), UpstreamTimeout("b"), record)
    lookup = fetch(tool, clock, max_attempts=2, backoff_s=(0.1,))
    assert lookup.status == "unavailable"
    assert lookup.attempts == 2
    assert clock.sleeps == [0.1]


@pytest.mark.parametrize("kwargs", [{"max_attempts": 0}, {"max_attempts": 3, "backoff_s": (0.2,)}])
def test_invalid_retry_settings_are_rejected(clock, record, kwargs):
    with pytest.raises(ValueError):
        fetch(ScriptedTool(clock, record), clock, **kwargs)


# --- permanent failures -----------------------------------------------------------------


def test_an_unknown_customer_is_not_retried(clock):
    tool = ScriptedTool(clock, CustomerNotFound("CUST-9999"))
    lookup = fetch(tool, clock)
    assert lookup.status == "not_found"
    assert lookup.account is None
    assert lookup.attempts == 1
    assert clock.sleeps == []


def test_not_found_after_a_timeout_stops_retrying(clock):
    tool = ScriptedTool(clock, UpstreamTimeout("slow"), CustomerNotFound("CUST-9999"), {})
    lookup = fetch(tool, clock)
    assert lookup.status == "not_found"
    assert lookup.attempts == 2


def test_other_tool_errors_mean_unavailable_without_retry(clock, record):
    tool = ScriptedTool(clock, ToolError("upstream returned 500"), record)
    lookup = fetch(tool, clock)
    assert lookup.status == "unavailable"
    assert lookup.attempts == 1


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: {k: v for k, v in r.items() if k != "current_limit"},
        lambda r: {**r, "new_field": 1},
        lambda r: {**r, "card_product": "Platinum"},
    ],
)
def test_an_invalid_record_is_unavailable_not_patched(clock, record, mutate):
    tool = ScriptedTool(clock, mutate(record), record)
    lookup = fetch(tool, clock)
    assert lookup.status == "unavailable"
    assert lookup.account is None
    assert lookup.attempts == 1
    assert "invalid account record" in lookup.errors[0]


def test_programming_errors_are_not_swallowed(clock):
    tool = ScriptedTool(clock, Bug("bug"))
    with pytest.raises(Bug):
        fetch(tool, clock)


# --- customer messages ------------------------------------------------------------------


def test_designed_messages_contain_no_figures(clock, record):
    assert not any(ch.isdigit() for ch in ACCOUNT_UNAVAILABLE_MESSAGE + CUSTOMER_NOT_FOUND_MESSAGE)
    unavailable = fetch(ScriptedTool(clock, *(UpstreamTimeout("x") for _ in range(3))), clock)
    assert unavailable.customer_message == ACCOUNT_UNAVAILABLE_MESSAGE
    not_found = fetch(ScriptedTool(clock, CustomerNotFound("x")), clock)
    assert not_found.customer_message == CUSTOMER_NOT_FOUND_MESSAGE
    assert fetch(ScriptedTool(clock, record), clock).customer_message is None


# --- with the real tool -----------------------------------------------------------------


def make_service(data_dir, failure_rate: float) -> AccountService:
    return AccountService(
        data_dir / "accounts.json",
        latency_s=0.0,
        failure_rate=failure_rate,
        rng=random.Random(0),
        sleep=lambda _: None,
    )


def test_with_the_real_tool_a_dead_upstream_is_unavailable(data_dir, clock):
    service = make_service(data_dir, failure_rate=1.0)
    lookup = fetch_account(
        "CUST-2000", get_state=service.get_account_state, sleep=clock.sleep, clock=clock
    )
    assert lookup.status == "unavailable"
    assert lookup.attempts == 3


def test_with_the_real_tool_unknown_ids_are_not_found(data_dir, clock):
    service = make_service(data_dir, failure_rate=0.0)
    lookup = fetch_account(
        "CUST-9999", get_state=service.get_account_state, sleep=clock.sleep, clock=clock
    )
    assert lookup.status == "not_found"


def test_retries_make_a_one_in_twelve_upstream_reliable(data_dir, clock):
    service = AccountService(
        data_dir / "accounts.json",
        latency_s=0.0,
        failure_rate=1 / 12,
        rng=random.Random(7),
        sleep=lambda _: None,
    )
    lookups = [
        fetch_account(
            f"CUST-{2000 + i % 10}",
            get_state=service.get_account_state,
            sleep=clock.sleep,
            clock=clock,
        )
        for i in range(600)
    ]
    retried = sum(lookup.attempts > 1 for lookup in lookups)
    unavailable = sum(lookup.status == "unavailable" for lookup in lookups)
    assert retried > 25  # ~1 in 12 first attempts fail: the flakiness is real
    assert unavailable <= 2  # three failures in a row is ~1 in 1,728
