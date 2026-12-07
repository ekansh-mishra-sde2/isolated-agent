"""Dense (embedding) search mechanics, using a hashing embedder instead of the real model."""

import sys
import types

import pytest

from grounded_agent.retrieval.dense import DenseIndex, FastEmbedEmbedder
from tests.fakes import HashingEmbedder


def test_returns_every_chunk_once_sorted_by_cosine(corpus):
    results = DenseIndex(corpus.chunks, HashingEmbedder()).search("foreign currency markup")
    assert sorted(cid for cid, _ in results) == sorted(c.chunk_id for c in corpus.chunks)
    scores = [score for _, score in results]
    assert scores == sorted(scores, reverse=True)


def test_query_identical_to_a_chunk_ranks_it_first(corpus):
    target = corpus.chunk("POL-SVC-005#1")
    chunk_id, cosine = DenseIndex(corpus.chunks, HashingEmbedder()).search(target.index_text)[0]
    assert chunk_id == target.chunk_id
    assert cosine == pytest.approx(1.0)


def test_passages_are_embedded_once_at_build_time(corpus):
    embedder = HashingEmbedder()
    index = DenseIndex(corpus.chunks, embedder)
    index.search("first query")
    index.search("second query")
    assert embedder.passage_calls == 1


def test_normalises_vectors_from_an_embedder_that_does_not(corpus):
    target = corpus.chunk("POL-FEE-007#1")
    index = DenseIndex(corpus.chunks, HashingEmbedder(scale=7.0))
    _, cosine = index.search(target.index_text)[0]
    assert cosine == pytest.approx(1.0)


def test_fastembed_gets_the_configured_thread_count(monkeypatch):
    """EMBEDDING_THREADS reaches the ONNX model. A stand-in fastembed module records the
    arguments, so no model loads here."""
    seen: dict = {}

    class RecordingTextEmbedding:
        def __init__(self, **kwargs) -> None:
            seen.update(kwargs)

    fake = types.SimpleNamespace(TextEmbedding=RecordingTextEmbedding)
    monkeypatch.setitem(sys.modules, "fastembed", fake)
    monkeypatch.setenv("EMBEDDING_THREADS", "1")
    FastEmbedEmbedder()
    assert seen["threads"] == 1
    monkeypatch.delenv("EMBEDDING_THREADS")
    FastEmbedEmbedder()
    assert seen["threads"] is None  # fastembed's own default
