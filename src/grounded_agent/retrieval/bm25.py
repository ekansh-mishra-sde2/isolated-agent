"""BM25 lexical index — interface stub (TDD red phase)."""

from collections.abc import Sequence

from grounded_agent.retrieval.corpus import Chunk


def tokenize(text: str) -> list[str]:
    raise NotImplementedError


class BM25Index:
    def __init__(self, chunks: Sequence[Chunk]) -> None:
        raise NotImplementedError

    def search(self, query: str) -> list[tuple[str, float]]:
        raise NotImplementedError
