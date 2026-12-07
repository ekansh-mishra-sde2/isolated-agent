"""HTTP API and demo page for the grounded card-service agent."""

import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from fastapi import FastAPI

from grounded_agent.orchestration.graph import Deps


@dataclass(frozen=True)
class Runtime:
    """What the app serves with, built once at startup."""

    deps: Deps
    customer_ids: tuple[str, ...]


@dataclass(frozen=True)
class ApiSettings:
    demo_token: str | None = None
    per_client_per_minute: int = 5
    global_per_minute: int = 6
    global_per_day: int = 150

    @classmethod
    def from_env(cls, environ: Mapping[str, str] = os.environ) -> "ApiSettings":
        raise NotImplementedError


def create_app(
    runtime_factory: Callable[[], Runtime],
    *,
    settings: ApiSettings | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> FastAPI:
    raise NotImplementedError
