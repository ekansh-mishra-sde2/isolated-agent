"""Account agent: fetch the session customer's account, surviving a flaky upstream (D22).

`UpstreamTimeout` is retried with backoff inside a time budget. `CustomerNotFound` is
permanent and never retried. A record that fails validation is treated as unavailable,
never patched up. Exceptions that are not tool errors are bugs and propagate.

The customer id always comes from the session or request, never from LLM output.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from grounded_agent.policy.account import Account
from grounded_agent.tools.account import get_account_state

LookupStatus = Literal["ok", "not_found", "unavailable"]

DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_BACKOFF_S = (0.2, 0.4)  # wait before attempt 2, attempt 3
DEFAULT_BUDGET_S = 2.0  # no retry starts once waiting for it would pass this

# Designed failure messages: no account figures, because none were retrieved.
ACCOUNT_UNAVAILABLE_MESSAGE = (
    "I couldn't reach your account details just now, so I haven't checked or changed "
    "anything on your account."
)
CUSTOMER_NOT_FOUND_MESSAGE = (
    "I couldn't find a card account for this session, so I can't check anything specific "
    "to your account."
)


@dataclass(frozen=True)
class AccountLookup:
    customer_id: str
    status: LookupStatus
    account: Account | None
    attempts: int
    errors: tuple[str, ...]  # "<ErrorType>: <message>" per failed attempt, for the trace
    elapsed_s: float

    @property
    def customer_message(self) -> str | None:
        """The designed message to show when the account could not be used, else None."""
        raise NotImplementedError


def fetch_account(
    customer_id: str,
    *,
    get_state: Callable[[str], dict] = get_account_state,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    backoff_s: Sequence[float] = DEFAULT_BACKOFF_S,
    budget_s: float = DEFAULT_BUDGET_S,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> AccountLookup:
    raise NotImplementedError
