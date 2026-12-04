"""Deterministic test doubles: no network, no model downloads, no randomness."""

import re
import zlib

import numpy as np


class HashingEmbedder:
    """Bag-of-words hashed into a fixed-size unit vector, so shared words mean higher cosine.

    Stands in for the real embedding model in unit tests. It has no notion of meaning,
    which is fine: unit tests check the index mechanics, not retrieval quality.
    """

    def __init__(self, dim: int = 512, scale: float = 1.0) -> None:
        self.dim = dim
        self.scale = scale  # scale != 1 simulates an embedder that does not normalise
        self.passage_calls = 0

    def _vector(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dim)
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            vector[zlib.crc32(token.encode()) % self.dim] += 1.0
        norm = np.linalg.norm(vector)
        return (vector / norm if norm else vector) * self.scale

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        self.passage_calls += 1
        return np.vstack([self._vector(text) for text in texts])

    def embed_query(self, text: str) -> np.ndarray:
        return self._vector(text)
