"""Runtime configuration read from the environment. No secrets are defined here."""

import os
from collections.abc import Mapping
from datetime import date
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = Path(os.environ.get("GROUNDED_AGENT_DATA_DIR", _REPO_ROOT / "data"))
ACCOUNTS_PATH = DATA_DIR / "accounts.json"
POLICY_CORPUS_DIR = DATA_DIR / "policy_corpus"
ROUTING_POLICY_PATH = POLICY_CORPUS_DIR / "POL-SVC-006_service_request_routing.md"

EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
EMBEDDING_CACHE_DIR = Path(os.environ.get("FASTEMBED_CACHE_PATH", _REPO_ROOT / ".fastembed_cache"))


def embedding_threads() -> int | None:
    """ONNX threads for the embedding model (EMBEDDING_THREADS); None leaves it to fastembed,
    which starts a thread per host core. On a fraction of a CPU set 1 (the Dockerfile does)."""
    raw = os.environ.get("EMBEDDING_THREADS", "").strip()
    if not raw:
        return None
    threads = int(raw)
    if threads < 1:
        raise ValueError(f"EMBEDDING_THREADS must be at least 1, got {threads}")
    return threads


def tool_failure_seed() -> int | None:
    """Seed for the simulated account-service timeout; None means truly random."""
    raw = os.environ.get("TOOL_FAILURE_SEED", "").strip()
    return int(raw) if raw else None


def as_of_date() -> date:
    """'Today' for date-based policy rules. AS_OF_DATE (YYYY-MM-DD) pins it for evals and
    demos so expected outcomes never drift; unset or blank means the real clock."""
    raw = os.environ.get("AS_OF_DATE", "").strip()
    return date.fromisoformat(raw) if raw else date.today()


# Confirmed by the Groq spike (docs/DECISIONS.md D6): both accept strict json_schema, and
# each has its own rate-limit bucket. A replacement model must also support strict mode.
DEFAULT_PRIMARY_MODEL = "openai/gpt-oss-120b"
DEFAULT_FALLBACK_MODEL = "openai/gpt-oss-20b"


def llm_models(environ: Mapping[str, str] = os.environ) -> tuple[str, ...]:
    """The model fallback chain: PRIMARY_MODEL then FALLBACK_MODEL (blank = default)."""
    primary = environ.get("PRIMARY_MODEL", "").strip() or DEFAULT_PRIMARY_MODEL
    fallback = environ.get("FALLBACK_MODEL", "").strip() or DEFAULT_FALLBACK_MODEL
    return tuple(dict.fromkeys((primary, fallback)))  # same model twice = one attempt


def load_env_file(path: Path = _REPO_ROOT / ".env") -> bool:
    """Load a local .env into os.environ without overriding real env vars. Entry points
    (API, eval runner) call this; library code and unit tests never do. Returns whether the
    file exists. On Cloud Run there is no .env: settings and the key come from the service."""
    if not path.is_file():
        return False
    from dotenv import load_dotenv

    load_dotenv(path, override=False)
    return True
