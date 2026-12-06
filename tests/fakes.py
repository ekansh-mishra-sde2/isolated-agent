"""Deterministic test doubles: no network, no model downloads, no randomness."""

import json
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


class FakeLLM:
    """Scripted replies per task ("intake", "responder"), recorded requests, fixed usage.

    A scripted reply may be a dict (sent as JSON text), a str (sent as is) or an exception
    (raised, e.g. LLMUnavailable). An unscripted call fails the test.
    """

    def __init__(self, **scripts) -> None:
        self.scripts = {task: list(replies) for task, replies in scripts.items()}
        self.requests: list = []

    def complete(self, request):
        from grounded_agent.llm.client import LLMReply

        self.requests.append(request)
        queue = self.scripts.get(request.task)
        if not queue:
            raise AssertionError(f"unexpected {request.task} LLM call")
        reply = queue.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        content = reply if isinstance(reply, str) else json.dumps(reply)
        return LLMReply(
            content=content,
            model="fake-model",
            prompt_tokens=100,
            completion_tokens=20,
            latency_s=0.01,
        )

    def calls(self, task: str) -> list:
        return [request for request in self.requests if request.task == task]


class FixedRetriever:
    """Returns the given chunk ids in order: governed ones as hits, others as quarantined."""

    def __init__(self, corpus, chunk_ids) -> None:
        self.corpus = corpus
        self.chunk_ids = list(chunk_ids)
        self.queries: list[str] = []

    def retrieve(self, query: str):
        from grounded_agent.retrieval.hybrid import Hit, RetrievalResult

        self.queries.append(query)
        hits, quarantined = [], []
        for rank, chunk_id in enumerate(self.chunk_ids, start=1):
            chunk = self.corpus.chunk(chunk_id)
            hit = Hit(chunk, 1 / (60 + rank), rank, 1.0, rank, 0.5)
            (hits if chunk.governed else quarantined).append(hit)
        return RetrievalResult(query, hits, quarantined, top_bm25=1.0, top_cosine=0.5)
