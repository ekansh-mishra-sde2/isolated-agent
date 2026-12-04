"""get_account_state tool — interface stub (TDD red phase)."""

import random
import time
from collections.abc import Callable
from pathlib import Path

from grounded_agent import config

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
        raise NotImplementedError

    def get_account_state(self, customer_id: str) -> dict:
        raise NotImplementedError


def default_account_service() -> AccountService:
    raise NotImplementedError


def get_account_state(customer_id: str) -> dict:
    return default_account_service().get_account_state(customer_id)
