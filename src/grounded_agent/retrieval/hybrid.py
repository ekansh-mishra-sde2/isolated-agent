"""Hybrid retrieval with reciprocal rank fusion — interface stub (TDD red phase)."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from grounded_agent.retrieval.corpus import Chunk, Corpus
from grounded_agent.retrieval.dense import Embedder


class Searcher(Protocol):
    def search(self, query: str) -> list[tuple[str, float]]: ...


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    rrf_score: float
    bm25_rank: int | None
    bm25_score: float | None
    dense_rank: int | None
    cosine: float | None


@dataclass(frozen=True)
class RetrievalResult:
    query: str
    hits: list[Hit]
    quarantined: list[Hit]
    top_bm25: float
    top_cosine: float


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]], k: int = 60
) -> list[tuple[str, float]]:
    raise NotImplementedError


class HybridRetriever:
    def __init__(
        self,
        corpus: Corpus,
        *,
        lexical: Searcher,
        dense: Searcher,
        top_k: int = 4,
        rrf_k: int = 60,
    ) -> None:
        raise NotImplementedError

    def retrieve(self, query: str) -> RetrievalResult:
        raise NotImplementedError


def build_retriever(corpus: Corpus, embedder: Embedder, *, top_k: int = 4) -> HybridRetriever:
    raise NotImplementedError
