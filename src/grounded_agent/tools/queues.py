"""Service-request queues and SLAs, parsed from POL-SVC-006.

The policy document is the single source of truth: change it and the queues change, with no
code edit. The parser is deliberately strict. If the document stops matching the expected
format it raises PolicyFormatError rather than silently dropping or guessing a queue.

Working days convert at 24 hours per day (docs/DECISIONS.md D8). The policy's own wording is
kept in `sla_text` so customer messages can quote the policy rather than the conversion.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from grounded_agent import config

HOURS_PER_WORKING_DAY = 24


class PolicyFormatError(ValueError):
    """POL-SVC-006 no longer matches the format the parser understands."""


@dataclass(frozen=True)
class Queue:
    name: str
    intent: str
    sla_hours: int
    sla_text: str
    is_fallback: bool = False


# "- Transaction dispute -> DISPUTES, SLA 2 working days"
# "- Complaint -> COMPLAINTS, SLA 5 working days, escalation review at day 3"
_ROUTE_LINE = re.compile(
    r"^-\s*(?P<intent>.+?)\s*->\s*(?P<queue>[A-Z][A-Z_]*),\s*SLA\s+"
    r"(?P<amount>\d+)\s+(?P<unit>hours?|working days?)\s*(?:,.*)?$"
)

# "...is routed to GENERAL and must be reviewed by a human within 1 working day."
_FALLBACK = re.compile(
    r"routed to (?P<queue>[A-Z][A-Z_]*)\b.*?within\s+(?P<amount>\d+)\s+"
    r"(?P<unit>hours?|working days?)",
)

_FALLBACK_INTENT = "Cannot be categorised with confidence"


def _to_hours(amount: int, unit: str) -> int:
    return amount if unit.startswith("hour") else amount * HOURS_PER_WORKING_DAY


def _add(queues: dict[str, Queue], queue: Queue) -> None:
    if queue.name in queues:
        raise PolicyFormatError(f"queue {queue.name} is defined more than once in POL-SVC-006")
    queues[queue.name] = queue


def parse_queues(policy_text: str) -> dict[str, Queue]:
    queues: dict[str, Queue] = {}

    for raw_line in policy_text.splitlines():
        line = raw_line.strip()
        if not (line.startswith("-") and "->" in line):
            continue  # not a routing line
        match = _ROUTE_LINE.match(line)
        if match is None:
            raise PolicyFormatError(f"cannot parse routing line in POL-SVC-006: {line!r}")
        amount, unit = int(match["amount"]), match["unit"]
        _add(
            queues,
            Queue(
                name=match["queue"],
                intent=match["intent"],
                sla_hours=_to_hours(amount, unit),
                sla_text=f"{amount} {unit}",
            ),
        )

    if not queues:
        raise PolicyFormatError("no routing lines found in POL-SVC-006")

    # The fallback sentence wraps across lines in the source, so match on collapsed whitespace.
    fallback = _FALLBACK.search(" ".join(policy_text.split()))
    if fallback is None:
        raise PolicyFormatError("no fallback queue for uncategorised requests in POL-SVC-006")
    amount, unit = int(fallback["amount"]), fallback["unit"]
    _add(
        queues,
        Queue(
            name=fallback["queue"],
            intent=_FALLBACK_INTENT,
            sla_hours=_to_hours(amount, unit),
            sla_text=f"{amount} {unit}",
            is_fallback=True,
        ),
    )
    return queues


def load_queues(policy_path: Path = config.ROUTING_POLICY_PATH) -> dict[str, Queue]:
    return parse_queues(Path(policy_path).read_text())
