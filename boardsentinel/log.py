"""Parser for EasyEDA Pro log-based source files (.esch2 / .epcb2 / .epan2).

A source file is a sequence of records, one per line:

    {"type": "...", "id": "...", "ticket": 1}||{...body...}|

`||` separates the envelope from the body. A body of `""` deletes the record.
The format is eventually consistent: for the same (type, id) the record with the
higher ticket wins. Records are grouped into documents by DOCHEAD.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class LogParseError(Exception):
    """Raised when a source file cannot be parsed at all."""


@dataclass(frozen=True)
class Record:
    type: str
    id: str | None
    ticket: int | None
    body: Any
    line: int


@dataclass
class Document:
    doc_type: str
    uuid: str
    client: str | None
    records: list[Record] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def by_type(self, record_type: str) -> list[Record]:
        return [r for r in self.records if r.type == record_type]

    def first(self, record_type: str) -> Record | None:
        for r in self.records:
            if r.type == record_type:
                return r
        return None

    def get(self, record_type: str, record_id: str) -> Record | None:
        for r in self.records:
            if r.type == record_type and r.id == record_id:
                return r
        return None


@dataclass
class ParsedFile:
    path: Path
    documents: list[Document]
    warnings: list[str] = field(default_factory=list)

    def docs_of(self, doc_type: str) -> list[Document]:
        return [d for d in self.documents if d.doc_type == doc_type]


def _split_envelope(line: str) -> tuple[dict[str, Any], Any] | None:
    """Split one source line into (envelope, body).

    Returns None for lines that do not carry a record.
    """
    text = line.strip()
    if not text:
        return None
    if text.endswith("|"):
        text = text[:-1].rstrip()
    try:
        envelope, end = json.JSONDecoder().raw_decode(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(envelope, dict):
        return None
    rest = text[end:].lstrip()
    if not rest.startswith("||"):
        return None
    body_text = rest[2:].strip()
    if body_text.endswith("|"):
        body_text = body_text[:-1].rstrip()
    if body_text == "" or body_text == '""':
        body: Any = ""
    else:
        try:
            body = json.loads(body_text)
        except json.JSONDecodeError:
            return None
    return envelope, body


def _resolve(records: list[Record], warnings: list[str]) -> list[Record]:
    """Apply eventual consistency inside one document."""
    final: dict[tuple[str, str], Record] = {}
    order: list[tuple[str, str]] = []
    for rec in records:
        key = (rec.type, rec.id or rec.type)
        if rec.body == "":
            if key in final:
                del final[key]
            continue
        prev = final.get(key)
        if prev is not None:
            prev_ticket = prev.ticket or 0
            cur_ticket = rec.ticket or 0
            if cur_ticket < prev_ticket:
                warnings.append(
                    f"line {rec.line}: stale {rec.type} {rec.id or ''} "
                    f"(ticket {cur_ticket} < {prev_ticket}); ignored"
                )
                continue
            if cur_ticket == prev_ticket and prev.body != rec.body:
                warnings.append(
                    f"line {rec.line}: duplicate ticket {cur_ticket} for "
                    f"{rec.type} {rec.id or ''} with different bodies; later record kept"
                )
        else:
            order.append(key)
        final[key] = rec
    return [final[k] for k in order]


def parse_file(path: str | Path) -> ParsedFile:
    path = Path(path)
    try:
        raw_text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    warnings: list[str] = []
    documents: list[Document] = []
    current: Document | None = None
    pending: list[Record] = []
    saw_dochead = False

    def flush() -> None:
        nonlocal pending
        if current is None:
            return
        current.records = _resolve(pending, current.warnings)
        pending = []

    for line_no, line in enumerate(raw_text.splitlines(), 1):
        if not line.strip():
            continue
        split = _split_envelope(line)
        if split is None:
            warnings.append(f"{path.name}:{line_no}: unparseable line skipped")
            continue
        envelope, body = split
        record_type = str(envelope.get("type") or "")
        if not record_type:
            warnings.append(f"{path.name}:{line_no}: record without type skipped")
            continue
        record = Record(
            type=record_type,
            id=str(envelope["id"]) if envelope.get("id") is not None else None,
            ticket=envelope.get("ticket") if isinstance(envelope.get("ticket"), int) else None,
            body=body,
            line=line_no,
        )
        if record_type == "DOCHEAD":
            flush()
            saw_dochead = True
            doc_body = body if isinstance(body, dict) else {}
            current = Document(
                doc_type=str(doc_body.get("docType") or ""),
                uuid=str(doc_body.get("uuid") or ""),
                client=doc_body.get("client"),
            )
            documents.append(current)
            continue
        if current is None:
            # Tolerate files without DOCHEAD: synthesize one from the file name.
            current = Document(doc_type="", uuid="", client=None)
            documents.append(current)
        pending.append(record)
    flush()

    if not saw_dochead:
        warnings.append(f"{path.name}: no DOCHEAD found; document type unknown")
    return ParsedFile(path=path, documents=documents, warnings=warnings)