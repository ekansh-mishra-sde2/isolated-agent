"""Hybrid retrieval: fuse BM25 and dense rankings with reciprocal rank fusion (RRF).

RRF uses ranks, not raw scores, so BM25's unbounded scores and cosine's [-1, 1] never need
calibrating against each other: score(chunk) = sum over lists of 1 / (k + rank).

Only governed chunks are returned as hits. Non-governed chunks that would have made the
cut are returned separately as `quarantined`, so the trace shows "found and blocked".
Raw best scores are exposed as coverage signals; RRF scores cannot say "nothing relevant",
because the top fused item always gets the same score however poor the match.
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from grounded_agent.retrieval.bm25 import BM25Index
from grounded_agent.retrieval.corpus import Chunk, Corpus
from grounded_agent.retrieval.dense import DenseIndex, Embedder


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
    hits: list[Hit]  # governed chunks only, best first, at most top_k
    quarantined: list[Hit]  # non-governed chunks that ranked above the cut-off
    top_bm25: float  # best raw BM25 score (0.0 = no shared terms at all)
    top_cosine: float  # best raw cosine similarity


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]], k: int = 60
) -> list[tuple[str, float]]:
    if k <= 0:
        raise ValueError("RRF k must be positive")
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] += 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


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
        self._corpus = corpus
        self._lexical = lexical
        self._dense = dense
        self._top_k = top_k
        self._rrf_k = rrf_k

    def retrieve(self, query: str) -> RetrievalResult:
        lexical = self._lexical.search(query)
        dense = self._dense.search(query)
        bm25_by_id = {cid: (rank, score) for rank, (cid, score) in enumerate(lexical, start=1)}
        dense_by_id = {cid: (rank, score) for rank, (cid, score) in enumerate(dense, start=1)}
        fused = reciprocal_rank_fusion(
            [[cid for cid, _ in lexical], [cid for cid, _ in dense]], k=self._rrf_k
        )

        hits: list[Hit] = []
        quarantined: list[Hit] = []
        for chunk_id, rrf_score in fused:
            if len(hits) >= self._top_k:
                break
            bm25_rank, bm25_score = bm25_by_id.get(chunk_id, (None, None))
            dense_rank, cosine = dense_by_id.get(chunk_id, (None, None))
            hit = Hit(
                chunk=self._corpus.chunk(chunk_id),
                rrf_score=rrf_score,
                bm25_rank=bm25_rank,
                bm25_score=bm25_score,
                dense_rank=dense_rank,
                cosine=cosine,
            )
            (hits if hit.chunk.governed else quarantined).append(hit)

        return RetrievalResult(
            query=query,
            hits=hits,
            quarantined=quarantined,
            top_bm25=max((score for _, score in lexical), default=0.0),
            top_cosine=max((score for _, score in dense), default=0.0),
        )


def build_retriever(corpus: Corpus, embedder: Embedder, *, top_k: int = 4) -> HybridRetriever:
    return HybridRetriever(
        corpus,
        lexical=BM25Index(corpus.chunks),
        dense=DenseIndex(corpus.chunks, embedder),
        top_k=top_k,
    )
