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

from pydantic import ValidationError

from grounded_agent.policy.account import Account
from grounded_agent.tools.account import get_account_state
from grounded_agent.tools.errors import CustomerNotFound, ToolError, UpstreamTimeout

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
        if self.status == "not_found":
            return CUSTOMER_NOT_FOUND_MESSAGE
        if self.status == "unavailable":
            return ACCOUNT_UNAVAILABLE_MESSAGE
        return None


def _describe(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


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
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    if len(backoff_s) < max_attempts - 1:
        raise ValueError("backoff_s needs one delay per retry")

    start = clock()
    errors: list[str] = []
    attempts = 0

    def finish(status: LookupStatus, account: Account | None = None) -> AccountLookup:
        return AccountLookup(
            customer_id=customer_id,
            status=status,
            account=account,
            attempts=attempts,
            errors=tuple(errors),
            elapsed_s=clock() - start,
        )

    while True:
        attempts += 1
        try:
            record = get_state(customer_id)
        except UpstreamTimeout as exc:  # transient: retry if attempts and budget allow
            errors.append(_describe(exc))
            if attempts >= max_attempts:
                return finish("unavailable")
            delay = backoff_s[attempts - 1]
            if clock() - start + delay > budget_s:
                return finish("unavailable")
            sleep(delay)
            continue
        except CustomerNotFound as exc:  # permanent
            errors.append(_describe(exc))
            return finish("not_found")
        except ToolError as exc:  # any other tool failure: do not guess, do not retry
            errors.append(_describe(exc))
            return finish("unavailable")

        try:
            return finish("ok", Account.model_validate(record))
        except ValidationError as exc:
            # Field names only: the record's values (e.g. the score) stay out of the trace.
            fields = sorted({".".join(map(str, e["loc"])) or "(root)" for e in exc.errors()})
            errors.append(f"invalid account record: fields {fields}")
            return finish("unavailable")
