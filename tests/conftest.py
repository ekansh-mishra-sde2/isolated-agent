"""Shared fixtures. Tests may read data/ directly to build expectations; src/ code may not."""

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
