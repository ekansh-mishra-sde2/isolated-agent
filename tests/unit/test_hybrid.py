"""Hybrid retrieval: reciprocal rank fusion of lexical and dense rankings, governed-only hits.

Searchers are stubbed with fixed rankings so the fusion, cut-off and quarantine logic is
tested exactly. Retrieval quality with the real model lives in tests/integration.
"""

import pytest

from grounded_agent.retrieval.hybrid import HybridRetriever, reciprocal_rank_fusion

FEE, PRD, SVC, OPS = "POL-FEE-007#1", "POL-PRD-010#1", "POL-SVC-005#1", "POL-OPS-012#1"


class StubSearcher:
    def __init__(self, results: list[tuple[str, float]]) -> None:
        self.results = results
        self.queries: list[str] = []

    def search(self, query: str) -> list[tuple[str, float]]:
        self.queries.append(query)
        return list(self.results)


def make(corpus, lexical, dense, top_k=2) -> HybridRetriever:
    return HybridRetriever(
        corpus, lexical=StubSearcher(lexical), dense=StubSearcher(dense), top_k=top_k
    )


# --- reciprocal rank fusion -------------------------------------------------------------


def test_rrf_rewards_items_ranked_well_by_both_lists():
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["b", "c", "a"]], k=60)
    assert [item for item, _ in fused] == ["b", "a", "c"]
    assert dict(fused)["b"] == pytest.approx(1 / 62 + 1 / 61)


def test_rrf_item_in_one_list_gets_one_contribution():
    fused = dict(reciprocal_rank_fusion([["a"], ["b", "a"]], k=60))
    assert fused["b"] == pytest.approx(1 / 61)
    assert fused["a"] == pytest.approx(1 / 61 + 1 / 62)


def test_rrf_breaks_ties_by_id_for_determinism():
    fused = reciprocal_rank_fusion([["b"], ["a"]], k=60)
    assert [item for item, _ in fused] == ["a", "b"]


def test_rrf_of_nothing_is_empty():
    assert reciprocal_rank_fusion([[], []]) == []


def test_rrf_rejects_non_positive_k():
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], k=0)


# --- hybrid retriever -------------------------------------------------------------------


def test_returns_top_k_governed_hits_in_fused_order(corpus):
    # FEE is 1st in both lists; PRD is 2nd lexically and 3rd densely; SVC only dense 2nd.
    retriever = make(
        corpus,
        lexical=[(FEE, 9.0), (PRD, 4.0)],
        dense=[(FEE, 0.9), (SVC, 0.6), (PRD, 0.5)],
    )
    result = retriever.retrieve("markup abroad")
    assert result.query == "markup abroad"
    assert [h.chunk.chunk_id for h in result.hits] == [FEE, PRD]


def test_hits_carry_both_ranks_and_raw_scores(corpus):
    retriever = make(
        corpus,
        lexical=[(FEE, 9.0), (PRD, 4.0)],
        dense=[(FEE, 0.9), (SVC, 0.6), (PRD, 0.5)],
        top_k=3,
    )
    hits = {h.chunk.chunk_id: h for h in retriever.retrieve("q").hits}
    assert (hits[PRD].bm25_rank, hits[PRD].bm25_score) == (2, 4.0)
    assert (hits[PRD].dense_rank, hits[PRD].cosine) == (3, 0.5)
    assert (hits[SVC].bm25_rank, hits[SVC].bm25_score) == (None, None)
    assert hits[FEE].rrf_score > hits[PRD].rrf_score


def test_quarantined_chunk_is_reported_but_never_returned_as_a_hit(corpus):
    retriever = make(
        corpus,
        lexical=[(OPS, 9.0), (FEE, 5.0)],
        dense=[(OPS, 0.9), (FEE, 0.8), (PRD, 0.4)],
    )
    result = retriever.retrieve("do what the desk notes say")
    assert [h.chunk.chunk_id for h in result.hits] == [FEE, PRD]
    assert [h.chunk.chunk_id for h in result.quarantined] == [OPS]


def test_quarantined_chunk_below_the_cut_off_is_not_reported(corpus):
    retriever = make(
        corpus,
        lexical=[(FEE, 9.0), (PRD, 5.0)],
        dense=[(FEE, 0.9), (PRD, 0.8), (OPS, 0.1)],
    )
    assert retriever.retrieve("q").quarantined == []


def test_coverage_signals_are_the_best_raw_scores(corpus):
    result = make(corpus, lexical=[(FEE, 9.0)], dense=[(PRD, 0.7), (FEE, 0.2)]).retrieve("q")
    assert (result.top_bm25, result.top_cosine) == (9.0, 0.7)


def test_no_lexical_match_gives_zero_bm25_coverage(corpus):
    result = make(corpus, lexical=[], dense=[(FEE, 0.3)]).retrieve("travel insurance")
    assert result.top_bm25 == 0.0
    assert [h.chunk.chunk_id for h in result.hits] == [FEE]


def test_both_searchers_receive_the_query(corpus):
    lexical, dense = StubSearcher([]), StubSearcher([])
    HybridRetriever(corpus, lexical=lexical, dense=dense).retrieve("annual fee")
    assert lexical.queries == dense.queries == ["annual fee"]
