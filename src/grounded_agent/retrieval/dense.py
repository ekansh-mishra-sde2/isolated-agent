"""Dense (embedding) index — interface stub (TDD red phase)."""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np

from grounded_agent import config
from grounded_agent.retrieval.corpus import Chunk


class Embedder(Protocol):
    def embed_passages(self, texts: list[str]) -> np.ndarray: ...
    def embed_query(self, text: str) -> np.ndarray: ...


class FastEmbedEmbedder:
    def __init__(
        self,
        model_name: str = config.EMBEDDING_MODEL,
        cache_dir: Path = config.EMBEDDING_CACHE_DIR,
    ) -> None:
        raise NotImplementedError

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        raise NotImplementedError

    def embed_query(self, text: str) -> np.ndarray:
        raise NotImplementedError


class DenseIndex:
    def __init__(self, chunks: Sequence[Chunk], embedder: Embedder) -> None:
        raise NotImplementedError

    def search(self, query: str) -> list[tuple[str, float]]:
        raise NotImplementedError
