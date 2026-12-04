"""Policy corpus: parse each document's header, decide if it is governed, split into sections.

Expected document shape (format drift raises CorpusFormatError rather than guessing):

    # <Title>
    Document ID: POL-XXX-000 | Version 1.0 | Effective 01-Jan-2026 | Owner: <team>

    ## <optional section heading>
    <body>

A document is governed only if it has a published (non-draft) version, an effective date,
and is not marked "Not policy". A chunk may ground an answer only if its document is
governed and the chunk itself contains no instruction-like text. Non-governed content stays
in the index so the trace can show it was found and blocked, but it never reaches the LLM.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from grounded_agent import config
from grounded_agent.retrieval.injection import looks_like_instructions

DRAFT_VERSION = "draft version"
NO_EFFECTIVE_DATE = "no effective date"
NOT_POLICY = "marked not policy"
INSTRUCTION_LIKE = "instruction-like text"

_NOT_POLICY = re.compile(r"\bnot policy\b", re.IGNORECASE)
_LABELLED_FIELD = re.compile(r"^(Document ID|Owner):\s*(.+)$")
_SPACED_FIELD = re.compile(r"^(Version|Effective)\s+(.+)$")
_EFFECTIVE_FORMAT = "%d-%b-%Y"  # e.g. 01-Apr-2026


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
        return not self.quarantine_reasons


@dataclass(frozen=True)
class Chunk:
    chunk_id: str  # "<doc_id>#<1-based section ordinal>", e.g. "POL-CRD-001#3"
    doc_id: str
    title: str
    section: str | None  # heading text, or None for a document without headings
    text: str
    quarantine_reasons: tuple[str, ...]

    @property
    def governed(self) -> bool:
        return not self.quarantine_reasons

    @property
    def index_text(self) -> str:
        """What the search indexes see: title and section give context the body lacks."""
        heading = f"{self.title}\n{self.section}\n" if self.section else f"{self.title}\n"
        return heading + self.text


def _parse_header(line: str, source_name: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for part in (p.strip() for p in line.split("|")):
        match = _LABELLED_FIELD.match(part) or _SPACED_FIELD.match(part)
        if match is None:
            raise CorpusFormatError(f"{source_name}: unrecognised header field {part!r}")
        fields[match[1]] = match[2].strip()
    for required in ("Document ID", "Version", "Owner"):
        if required not in fields:
            raise CorpusFormatError(f"{source_name}: header is missing {required!r}")
    return fields


def _parse_effective(raw: str | None, source_name: str) -> date | None:
    if raw is None:
        return None
    try:
        return datetime.strptime(raw, _EFFECTIVE_FORMAT).date()
    except ValueError:
        raise CorpusFormatError(f"{source_name}: cannot parse Effective date {raw!r}") from None


def parse_document(text: str, source_name: str) -> PolicyDocument:
    lines = text.strip().splitlines()
    if not lines or not lines[0].startswith("# "):
        raise CorpusFormatError(f"{source_name}: first line must be the '# ' title")
    title = lines[0][2:].strip()

    header_index = next((i for i, line in enumerate(lines[1:], start=1) if line.strip()), None)
    if header_index is None or not lines[header_index].startswith("Document ID:"):
        raise CorpusFormatError(f"{source_name}: missing 'Document ID:' header after the title")
    fields = _parse_header(lines[header_index], source_name)

    doc_id = fields["Document ID"]
    file_name = Path(source_name).name
    if not (file_name.startswith(f"{doc_id}_") or Path(file_name).stem == doc_id):
        raise CorpusFormatError(f"{source_name}: file name does not match Document ID {doc_id}")

    version = fields["Version"]
    effective = _parse_effective(fields.get("Effective"), source_name)
    body = "\n".join(lines[header_index + 1 :]).strip()

    reasons: list[str] = []
    if "DRAFT" in version.upper():
        reasons.append(DRAFT_VERSION)
    if effective is None:
        reasons.append(NO_EFFECTIVE_DATE)
    if _NOT_POLICY.search(body):
        reasons.append(NOT_POLICY)

    return PolicyDocument(
        doc_id=doc_id,
        title=title,
        version=version,
        effective=effective,
        owner=fields["Owner"],
        body=body,
        quarantine_reasons=tuple(reasons),
    )


def chunk_document(doc: PolicyDocument) -> list[Chunk]:
    """One chunk per '## ' section; text before the first heading (if any) is its own chunk."""
    sections: list[tuple[str | None, list[str]]] = [(None, [])]
    for line in doc.body.splitlines():
        if line.startswith("## "):
            sections.append((line[3:].strip(), []))
        else:
            sections[-1][1].append(line)

    chunks: list[Chunk] = []
    for heading, body_lines in sections:
        text = "\n".join(body_lines).strip()
        if not text:
            continue
        reasons = doc.quarantine_reasons
        if looks_like_instructions(f"{heading or ''}\n{text}"):
            reasons = (*reasons, INSTRUCTION_LIKE)
        chunks.append(
            Chunk(
                chunk_id=f"{doc.doc_id}#{len(chunks) + 1}",
                doc_id=doc.doc_id,
                title=doc.title,
                section=heading,
                text=text,
                quarantine_reasons=reasons,
            )
        )
    return chunks


class Corpus:
    def __init__(self, documents: Iterable[PolicyDocument]) -> None:
        self.documents: dict[str, PolicyDocument] = {}
        for doc in documents:
            if doc.doc_id in self.documents:
                raise CorpusFormatError(f"duplicate Document ID {doc.doc_id}")
            self.documents[doc.doc_id] = doc
        self.chunks: list[Chunk] = [
            chunk for doc in self.documents.values() for chunk in chunk_document(doc)
        ]
        self._by_id = {chunk.chunk_id: chunk for chunk in self.chunks}

    def chunks_for(self, doc_id: str) -> list[Chunk]:
        return [chunk for chunk in self.chunks if chunk.doc_id == doc_id]

    def chunk(self, chunk_id: str) -> Chunk:
        return self._by_id[chunk_id]


def load_corpus(corpus_dir: Path = config.POLICY_CORPUS_DIR) -> Corpus:
    paths = sorted(Path(corpus_dir).glob("*.md"))
    return Corpus(parse_document(path.read_text(), path.name) for path in paths)
