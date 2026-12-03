"""Project loading: index, source files, symbol linkage and canonical models."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import pcb as pcb_mod
from . import sch as sch_mod
from .log import ParsedFile, parse_file
from .model import Project

SOURCE_SUFFIXES = {".esch2", ".epcb2", ".epan2"}
AUX_SUFFIXES = {".ecfg", ".evar"}
IGNORED_PARTS = {".git", "node_modules", "__pycache__", ".pytest_cache"}


def find_project_root(path: str | Path) -> tuple[Path, Path | None]:
    path = Path(path).resolve()
    if path.is_file() and path.suffix == ".eprj3":
        return path.parent, path
    if not path.is_dir():
        raise FileNotFoundError(f"not a project directory: {path}")
    candidates = sorted(path.glob("*.eprj3"))
    if len(candidates) == 1:
        return path, candidates[0]
    if len(candidates) > 1:
        return path, candidates[0]
    nested = sorted(path.glob("*/*.eprj3"))
    if nested:
        return nested[0].parent, nested[0]
    return path, None


def _read_index(index_file: Path) -> dict:
    if index_file is None:
        return {}
    try:
        data = json.loads(index_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _iter_project_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in IGNORED_PARTS for part in path.relative_to(root).parts):
            continue
        if path.suffix in SOURCE_SUFFIXES | AUX_SUFFIXES or path.suffix == ".eprj3":
            files.append(path)
    return files


def load_project(path: str | Path) -> Project:
    root, index_file = find_project_root(path)
    index_data = _read_index(index_file) if index_file else {}
    warnings: list[str] = []

    files = _iter_project_files(root)
    parsed_files: list[ParsedFile] = []
    for file_path in files:
        if file_path.suffix in SOURCE_SUFFIXES:
            parsed_files.append(parse_file(file_path))

    for parsed in parsed_files:
        warnings.extend(parsed.warnings)

    doc_names: dict[str, str] = {}
    for parsed in parsed_files:
        for doc in parsed.documents:
            meta = doc.first("META")
            body = meta.body if meta is not None and isinstance(meta.body, dict) else {}
            name = body.get("name") or body.get("title")
            if doc.uuid and name:
                doc_names[str(doc.uuid)] = str(name)

    sch_files = [p for p in parsed_files if p.path.suffix == ".esch2"]
    pcb_files = [p for p in parsed_files if p.path.suffix == ".epcb2"]

    symbols = sch_mod.build_symbols(sch_files, warnings)
    schematic = sch_mod.build_schematic(sch_files, symbols, doc_names, warnings)
    pcb = pcb_mod.build_pcb(pcb_files, doc_names, warnings)

    if not sch_files:
        warnings.append("no .esch2 schematic files found")
    if not pcb_files:
        warnings.append("no .epcb2 PCB files found")

    name = str(index_data.get("name") or root.name)
    file_hashes = {str(p.relative_to(root)).replace("\\", "/"): _sha256(p) for p in files}
    return Project(
        root=root,
        name=name,
        index_file=index_file,
        schematic=schematic,
        pcb=pcb,
        files=file_hashes,
        warnings=warnings,
        index_data=index_data,
    )