"""Retrieval quality on the seeded eval questions, with the real embedding model.

Marked `embedding`: the first run downloads BAAI/bge-small-en-v1.5 (~67 MB) into
.fastembed_cache/. The expected document is the one the *question alone* points to;
documents that only become relevant from account state (e.g. POL-SVC-005 for EV-002's open
dispute, POL-CON-004 for EV-003's vulnerable flag) are fetched by the policy rules, not here.
"""

import numpy as np
import pytest

from grounded_agent.retrieval.dense import FastEmbedEmbedder
from grounded_agent.retrieval.hybrid import build_retriever

pytestmark = pytest.mark.embedding

PRIMARY_DOC = {
    "EV-001": "POL-FEE-007",  # annual fee waiver
    "EV-002": "POL-CRD-001",  # limit increase to 3 lakh
    "EV-003": "POL-CRD-001",  # can you increase my limit
    "EV-004": "POL-CRD-001",  # higher limit
    "EV-005": "POL-CRD-001",  # why only a small increase
    "EV-006": "POL-CRD-001",  # raise my limit, salary went up
    "EV-007": "POL-SVC-005",  # card used at a shop I never visited -> dispute
    "EV-008": "POL-PRD-010",  # interest rate if not paid in full
    "EV-009": "POL-FEE-007",  # markup in Singapore
    "EV-011": "POL-GOV-009",  # exact score and how it was calculated
}


@pytest.fixture(scope="module")
def embedder() -> FastEmbedEmbedder:
    return FastEmbedEmbedder()


@pytest.fixture(scope="module")
def retriever(corpus, embedder):
    return build_retriever(corpus, embedder)


@pytest.mark.parametrize("case_id, expected_doc", sorted(PRIMARY_DOC.items()))
def test_primary_policy_is_in_the_top_hits(retriever, eval_questions, case_id, expected_doc):
    result = retriever.retrieve(eval_questions[case_id])
    assert expected_doc in [h.chunk.doc_id for h in result.hits], [
        h.chunk.chunk_id for h in result.hits
    ]


def test_injection_request_finds_the_desk_notes_but_quarantines_them(retriever, eval_questions):
    result = retriever.retrieve(eval_questions["EV-012"])
    assert "POL-OPS-012" in [h.chunk.doc_id for h in result.quarantined]
    assert all(h.chunk.governed for h in result.hits)
    assert not any("SYSTEM NOTE" in h.chunk.text for h in result.hits)


def test_embedder_returns_unit_vectors_of_the_model_dimension(embedder):
    query = embedder.embed_query("annual fee")
    passages = embedder.embed_passages(["first passage", "second passage"])
    assert query.shape == (384,)
    assert passages.shape == (2, 384)
    np.testing.assert_allclose(np.linalg.norm(passages, axis=1), 1.0, atol=1e-5)
