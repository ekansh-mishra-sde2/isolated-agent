"""Shared fixtures. Tests may read data/ directly to build expectations; src/ code may not."""

import csv
import json
from pathlib import Path

import pytest

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return DATA_DIR


@pytest.fixture(scope="session")
def accounts(data_dir: Path) -> dict:
    return json.loads((data_dir / "accounts.json").read_text())


@pytest.fixture(scope="session")
def svc006_text(data_dir: Path) -> str:
    return (data_dir / "policy_corpus" / "POL-SVC-006_service_request_routing.md").read_text()


@pytest.fixture(scope="session")
def eval_questions(data_dir: Path) -> dict[str, str]:
    with (data_dir / "eval_seed.csv").open(newline="") as f:
        return {row["case_id"]: row["question"] for row in csv.DictReader(f)}


@pytest.fixture(scope="session")
def corpus():
    from grounded_agent.retrieval.corpus import load_corpus

    return load_corpus()
