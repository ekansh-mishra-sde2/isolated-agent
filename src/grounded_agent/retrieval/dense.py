"""Dense (embedding) index. Finds meaning when wording differs, e.g. "a shop I never went to"
matching the dispute policy's "card-present fraud".

The embedder is injected: the real one runs BAAI/bge-small-en-v1.5 locally via fastembed
(ONNX, no PyTorch, corpus text never leaves the process); unit tests use a hashing fake.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np

from grounded_agent import config
from grounded_agent.retrieval.corpus import Chunk


class Embedder(Protocol):
    def embed_passages(self, texts: list[str]) -> np.ndarray: ...
    def embed_query(self, text: str) -> np.ndarray: ...


def _unit_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(norms == 0, 1.0, norms)


class FastEmbedEmbedder:
    def __init__(
        self,
        model_name: str = config.EMBEDDING_MODEL,
        cache_dir: Path = config.EMBEDDING_CACHE_DIR,
        threads: int | None = None,  # None: EMBEDDING_THREADS, else fastembed's default
    ) -> None:
        from fastembed import TextEmbedding  # imported here so unit tests never load ONNX

        self._model = TextEmbedding(
            model_name=model_name,
            cache_dir=str(cache_dir),
            threads=threads if threads is not None else config.embedding_threads(),
        )

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        return _unit_rows(np.vstack(list(self._model.passage_embed(texts))))

    def embed_query(self, text: str) -> np.ndarray:
        (vector,) = list(self._model.query_embed([text]))
        return _unit_rows(np.asarray(vector)[None, :])[0]


class DenseIndex:
    def __init__(self, chunks: Sequence[Chunk], embedder: Embedder) -> None:
        self._ids = [chunk.chunk_id for chunk in chunks]
        self._embedder = embedder
        passages = embedder.embed_passages([chunk.index_text for chunk in chunks])
        self._matrix = _unit_rows(np.asarray(passages, dtype=float))  # embedded once

    def search(self, query: str) -> list[tuple[str, float]]:
        """Every chunk with its cosine similarity to the query, best first."""
        query_vector = np.asarray(self._embedder.embed_query(query), dtype=float)
        query_vector = _unit_rows(query_vector[None, :])[0]
        scores = self._matrix @ query_vector
        ranked = [(cid, float(s)) for cid, s in zip(self._ids, scores, strict=True)]
        return sorted(ranked, key=lambda item: (-item[1], item[0]))
