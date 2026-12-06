"""Live checks against Groq (marker `live`; skipped without GROQ_API_KEY; not run in CI).

These prove the real models accept our schemas and the full turn works end to end.
Answer quality across many cases is measured by evals/run_evals.py, not here.
"""

import os
from datetime import date

import pytest

from grounded_agent import config
from grounded_agent.agents.intake import run_intake
from grounded_agent.llm.groq_client import groq_llm_from_env

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def llm():
    # Loaded here, not at import, so `-m "not live"` runs never read .env.
    config.load_env_file()
    if not os.environ.get("GROQ_API_KEY", "").strip():
        pytest.skip("GROQ_API_KEY not set")
    return groq_llm_from_env()


def test_intake_returns_a_valid_label_from_the_real_model(llm):
    outcome = run_intake(llm, "Someone used my card at a shop I have never been to.")
    assert outcome.source == "llm", outcome.error
    assert outcome.result.intent == "dispute"


def test_a_full_turn_answers_a_seeded_question(llm, corpus):
    from grounded_agent.orchestration.graph import Deps, run_turn
    from grounded_agent.retrieval.dense import FastEmbedEmbedder
    from grounded_agent.retrieval.hybrid import build_retriever
    from grounded_agent.tools.queues import load_queues

    retriever = build_retriever(
        corpus, FastEmbedEmbedder(config.EMBEDDING_MODEL, config.EMBEDDING_CACHE_DIR)
    )
    deps = Deps(
        llm=llm,
        corpus=corpus,
        retriever=retriever,
        queues=load_queues(),
        as_of=date(2026, 12, 4),
    )
    result = run_turn(
        deps, customer_id="CUST-2007", question="What is the markup if I use my card in Singapore?"
    )
    assert result.response.outcome == "answer", result.trace.to_dict()
    assert "3.5%" in result.response.message
    assert "POL-FEE-007#1" in result.response.citations
