"""Service-request queues parsed from POL-SVC-006 — interface stub (TDD red phase)."""

from dataclasses import dataclass
from pathlib import Path

from grounded_agent import config


class PolicyFormatError(ValueError):
    """POL-SVC-006 no longer matches the format the parser understands."""


@dataclass(frozen=True)
class Queue:
    name: str
    intent: str
    sla_hours: int
    sla_text: str
    is_fallback: bool = False


def parse_queues(policy_text: str) -> dict[str, Queue]:
    raise NotImplementedError


def load_queues(policy_path: Path = config.ROUTING_POLICY_PATH) -> dict[str, Queue]:
    raise NotImplementedError
