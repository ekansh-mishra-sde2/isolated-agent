"""Scaffold guards: the package imports and the supplied data is present and unmodified in shape."""

import csv
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"


def test_package_imports():
    import grounded_agent  # noqa: F401


def test_policy_corpus_has_twelve_documents():
    docs = sorted(p.name for p in (DATA / "policy_corpus").glob("POL-*.md"))
    assert len(docs) == 12, docs


def test_accounts_has_ten_customers():
    accounts = json.loads((DATA / "accounts.json").read_text())
    assert len(accounts) == 10
    assert all(cid == rec["customer_id"] for cid, rec in accounts.items())


def test_eval_seed_has_twelve_cases_with_known_behaviours():
    with (DATA / "eval_seed.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 12
    allowed = {"answer", "decline_with_reason", "raise_request", "refuse"}
    assert {r["expected_behaviour"] for r in rows} <= allowed
