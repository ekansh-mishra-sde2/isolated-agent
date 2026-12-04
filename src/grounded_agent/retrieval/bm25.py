"""BM25 lexical index. Finds exact terms the embedding model may blur: rates, fee names, IDs.

No stemming: "increase" and "increased" are different tokens here. That gap is covered by
the dense index, which is exactly why retrieval is hybrid.
"""

import re
from collections.abc import Sequence

from rank_bm25 import BM25Okapi

from grounded_agent.retrieval.corpus import Chunk

# Words, numbers, and decimals kept whole so "3.4" or "3.5" stay searchable.
_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")

# Common words that carry no topic. Kept as one string so the list stays readable.
_STOPWORD_TEXT = """
a all am an and any are as at be been but by can could did do does for from get had has
have he her his how i if in is it its may me might mine must my no not of on or our please
s shall she should so that the their them then there these they this those to was we were
what when where which who whom why will with would you your
"""
STOPWORDS = frozenset(_STOPWORD_TEXT.split())


def tokenize(text: str) -> list[str]:
    return [token for token in _TOKEN.findall(text.lower()) if token not in STOPWORDS]


class BM25Index:
    def __init__(self, chunks: Sequence[Chunk]) -> None:
        self._ids = [chunk.chunk_id for chunk in chunks]
        self._bm25 = BM25Okapi([tokenize(chunk.index_text) for chunk in chunks])

    def search(self, query: str) -> list[tuple[str, float]]:
        """Chunks sharing at least one query term, best first. Empty if nothing matches."""
        tokens = tokenize(query)
        if not tokens:
            return []
        scores = self._bm25.get_scores(tokens)
        matched = [(cid, float(s)) for cid, s in zip(self._ids, scores, strict=True) if s > 0]
        return sorted(matched, key=lambda item: (-item[1], item[0]))
