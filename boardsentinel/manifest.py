"""Artifact evidence manifests.

The manifest binds one project revision (and any exported manufacturing files)
to SHA-256 hashes. `verify-manifest` re-hashes the files later to detect a stale
Gerber/BOM or a modified project.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .model import Project


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(project: Project, artifacts: list[str] | None = None) -> dict[str, Any]:
    artifact_entries: dict[str, dict[str, Any]] = {}
    for artifact in artifacts or []:
        path = Path(artifact).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"artifact not found: {path}")
        artifact_entries[str(path)] = {
            "sha256": _sha256(path),
            "size": path.stat().st_size,
        }
    return {
        "schema": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "project": {
            "name": project.name,
            "root": str(project.root),
            "index": str(project.index_file) if project.index_file else None,
        },
        "files": dict(sorted(project.files.items())),
        "artifacts": artifact_entries,
    }


def verify_manifest(manifest_path: str | Path) -> list[str]:
    path = Path(manifest_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    issues: list[str] = []
    project = data.get("project", {})
    root = Path(project.get("root") or ".")
    for relative, expected in data.get("files", {}).items():
        target = root / relative
        if not target.is_file():
            issues.append(f"missing project file: {target}")
            continue
        actual = _sha256(target)
        if actual != expected:
            issues.append(f"changed project file: {target}")
    for artifact, entry in data.get("artifacts", {}).items():
        target = Path(artifact)
        if not target.is_file():
            issues.append(f"missing artifact: {target}")
            continue
        actual = _sha256(target)
        if actual != entry.get("sha256"):
            issues.append(f"changed artifact: {target}")
    return issues