"""Lexical (BM25) search over corpus chunks. Catches exact terms: rates, fee names, doc IDs."""

from grounded_agent.retrieval.bm25 import BM25Index, tokenize

# --- tokenizer --------------------------------------------------------------------------


def test_tokenize_lowercases_and_drops_stopwords():
    assert tokenize("What is the Markup in Singapore?") == ["markup", "singapore"]


def test_tokenize_keeps_decimal_rates_whole():
    assert tokenize("Revolve rate 3.4% per month") == ["revolve", "rate", "3.4", "per", "month"]


def test_tokenize_splits_document_ids():
    assert tokenize("POL-CRD-001") == ["pol", "crd", "001"]


# --- search -----------------------------------------------------------------------------


def test_exact_fee_name_ranks_the_fee_schedule_first(corpus):
    results = BM25Index(corpus.chunks).search("foreign currency markup")
    assert results[0][0] == "POL-FEE-007#1"


def test_rare_term_ranks_the_dispute_policy_first(corpus):
    results = BM25Index(corpus.chunks).search("provisional credit")
    assert results[0][0] == "POL-SVC-005#1"


def test_results_are_positive_and_sorted(corpus):
    scores = [score for _, score in BM25Index(corpus.chunks).search("credit limit increase")]
    assert scores
    assert all(score > 0 for score in scores)
    assert scores == sorted(scores, reverse=True)


def test_query_with_no_shared_terms_returns_nothing(corpus):
    assert BM25Index(corpus.chunks).search("zebra quantum") == []


def test_stopword_only_query_returns_nothing(corpus):
    assert BM25Index(corpus.chunks).search("what is the") == []
