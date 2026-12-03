"""SARIF 2.1.0 output for GitHub code scanning."""

from __future__ import annotations

import json
from typing import Any

from . import __version__
from .gate import GateResult
from .model import Project

SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
SITE = "https://github.com/pwdh2026/boardsentinel"


def _rule(code: str, severity: str) -> dict[str, Any]:
    return {
        "id": code,
        "name": code,
        "shortDescription": {"text": code},
        "fullDescription": {
            "text": f"BoardSentinel finding {code} (trust: {severity})."
        },
        "helpUri": f"{SITE}/blob/master/docs/acceptance.md",
        "properties": {"severity": severity},
    }


def to_sarif(result: GateResult, project: Project) -> dict[str, Any]:
    blocking_ids = {id(f) for f in result.blocking}
    rules: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []
    uri = (
        str(project.index_file.relative_to(project.root)).replace("\\", "/")
        if project.index_file is not None
        else "."
    )
    for finding in result.findings:
        rules.setdefault(finding.code, _rule(finding.code, finding.severity))
        if id(finding) in blocking_ids:
            level = "error"
        elif finding.severity == "solid":
            level = "warning"
        else:
            level = "note"
        results.append(
            {
                "ruleId": finding.code,
                "level": level,
                "message": {"text": finding.message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": uri},
                        }
                    }
                ],
                "properties": {
                    "severity": finding.severity,
                    "blocking": id(finding) in blocking_ids,
                    "details": finding.details,
                },
            }
        )
    return {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "BoardSentinel",
                        "version": __version__,
                        "informationUri": SITE,
                        "rules": list(rules.values()),
                    }
                },
                "results": results,
            }
        ],
    }


def write_sarif(path, result: GateResult, project: Project) -> None:
    from pathlib import Path

    target = Path(path)
    if target.parent and not target.parent.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(to_sarif(result, project), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )