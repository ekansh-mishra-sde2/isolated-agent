"""Policy corpus loading and section chunking — interface stub (TDD red phase)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from grounded_agent import config


class CorpusFormatError(ValueError):
    """A policy document does not match the expected header/heading format."""


@dataclass(frozen=True)
class PolicyDocument:
    doc_id: str
    title: str
    version: str
    effective: date | None
    owner: str
    body: str
    quarantine_reasons: tuple[str, ...]

    @property
    def governed(self) -> bool:
        raise NotImplementedError


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    doc_id: str
    title: str
    section: str | None
    text: str
    quarantine_reasons: tuple[str, ...]

    @property
    def governed(self) -> bool:
        raise NotImplementedError

    @property
    def index_text(self) -> str:
        raise NotImplementedError


def parse_document(text: str, source_name: str) -> PolicyDocument:
    raise NotImplementedError


def chunk_document(doc: PolicyDocument) -> list[Chunk]:
    raise NotImplementedError


class Corpus:
    def __init__(self, documents: Iterable[PolicyDocument]) -> None:
        raise NotImplementedError

    def chunks_for(self, doc_id: str) -> list[Chunk]:
        raise NotImplementedError

    def chunk(self, chunk_id: str) -> Chunk:
        raise NotImplementedError


def load_corpus(corpus_dir: Path = config.POLICY_CORPUS_DIR) -> Corpus:
    raise NotImplementedError
