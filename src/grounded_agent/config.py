"""Runtime configuration read from the environment. No secrets are defined here."""

import os
from datetime import date
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = Path(os.environ.get("GROUNDED_AGENT_DATA_DIR", _REPO_ROOT / "data"))
ACCOUNTS_PATH = DATA_DIR / "accounts.json"
POLICY_CORPUS_DIR = DATA_DIR / "policy_corpus"
ROUTING_POLICY_PATH = POLICY_CORPUS_DIR / "POL-SVC-006_service_request_routing.md"

EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
EMBEDDING_CACHE_DIR = Path(os.environ.get("FASTEMBED_CACHE_PATH", _REPO_ROOT / ".fastembed_cache"))


def tool_failure_seed() -> int | None:
    """Seed for the simulated account-service timeout; None means truly random."""
    raw = os.environ.get("TOOL_FAILURE_SEED", "").strip()
    return int(raw) if raw else None


def as_of_date() -> date:
    """'Today' for date-based policy rules. AS_OF_DATE (YYYY-MM-DD) pins it for evals and
    demos so expected outcomes never drift; unset or blank means the real clock."""
    raw = os.environ.get("AS_OF_DATE", "").strip()
    return date.fromisoformat(raw) if raw else date.today()
