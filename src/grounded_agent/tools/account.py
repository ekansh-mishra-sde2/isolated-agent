"""get_account_state — the account-service tool (contract fixed by data/tools.md).

This is the only module that reads accounts.json. It simulates a real upstream: every call
pays a fixed latency, and roughly 1 call in 12 fails with UpstreamTimeout. Latency, failure
rate, randomness and sleep are injectable so tests and evals are fast and reproducible.
"""

import copy
import functools
import json
import random
import time
from collections.abc import Callable
from pathlib import Path

from grounded_agent import config
from grounded_agent.tools.errors import CustomerNotFound, UpstreamTimeout

DEFAULT_LATENCY_S = 0.4
DEFAULT_FAILURE_RATE = 1 / 12


class AccountService:
    def __init__(
        self,
        accounts_path: Path = config.ACCOUNTS_PATH,
        *,
        latency_s: float = DEFAULT_LATENCY_S,
        failure_rate: float = DEFAULT_FAILURE_RATE,
        rng: random.Random | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._accounts: dict[str, dict] = json.loads(Path(accounts_path).read_text())
        self._latency_s = latency_s
        self._failure_rate = failure_rate
        self._rng = rng or random.Random()
        self._sleep = sleep

    def get_account_state(self, customer_id: str) -> dict:
        # Latency first: a real upstream makes you wait whether it succeeds or not.
        self._sleep(self._latency_s)
        if self._rng.random() < self._failure_rate:
            raise UpstreamTimeout(f"account service timed out for {customer_id!r}")
        try:
            record = self._accounts[customer_id]
        except KeyError:
            raise CustomerNotFound(customer_id) from None
        # Return a copy so no caller can mutate the store other callers read.
        return copy.deepcopy(record)

    def customer_ids(self) -> list[str]:
        """The ids of the demo accounts, for the demo page's customer picker. Not one of the
        two supplied tools: it returns ids only, never account data, and is not simulated as
        slow or flaky."""
        return sorted(self._accounts)


@functools.cache
def default_account_service() -> AccountService:
    """Process-wide instance. TOOL_FAILURE_SEED makes its timeouts reproducible."""
    seed = config.tool_failure_seed()
    return AccountService(rng=random.Random(seed))


def get_account_state(customer_id: str) -> dict:
    """Contract entry point: returns the customer's account record."""
    return default_account_service().get_account_state(customer_id)
