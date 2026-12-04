"""Runtime configuration read from the environment. No secrets are defined here."""

import os
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = Path(os.environ.get("GROUNDED_AGENT_DATA_DIR", _REPO_ROOT / "data"))
ACCOUNTS_PATH = DATA_DIR / "accounts.json"
POLICY_CORPUS_DIR = DATA_DIR / "policy_corpus"
ROUTING_POLICY_PATH = POLICY_CORPUS_DIR / "POL-SVC-006_service_request_routing.md"


def tool_failure_seed() -> int | None:
    """Seed for the simulated account-service timeout; None means truly random."""
    raw = os.environ.get("TOOL_FAILURE_SEED", "").strip()
    return int(raw) if raw else None
