"""Minimal stdio MCP server exposing the read-only audit/diff/gate tools.

The server speaks newline-delimited JSON-RPC 2.0 and never writes to the
project. It is intentionally dependency-free so it can run from a checkout.
"""

from __future__ import annotations

import json
import sys
import traceback
from typing import Any

from . import __version__
from .audit import run_audit, summarize
from .cam import run_cam
from .diff import run_diff
from .gate import GateConfig, run_gate
from .project import load_project

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "boardsentinel_check",
        "annotations": {
            "title": "Cross-check a .eprj3 snapshot",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Cross-check one EasyEDA Pro .eprj3 snapshot: schematic pin nets, "
            "PCB pad nets and BOM-level attributes. Returns findings with "
            "solid/info/advice trust levels."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string", "description": "Path to the .eprj3 directory"}
            },
            "required": ["project"],
        },
    },
    {
        "name": "boardsentinel_diff",
        "annotations": {
            "title": "Semantic revision diff",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Semantic diff between two .eprj3 revisions: components, nets "
            "(split/merge/rename), pad nets and board outline/stackup."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "base": {"type": "string", "description": "Baseline .eprj3 directory"},
                "head": {"type": "string", "description": "New revision .eprj3 directory"},
            },
            "required": ["base", "head"],
        },
    },
    {
        "name": "boardsentinel_cam",
        "annotations": {
            "title": "Structural manufacturing-package check",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Check a Gerber ZIP/directory plus BOM/CPL against the .eprj3 "
            "project: layer set, outline bbox, drill, designators. Structural "
            "only; no copper-connectivity reconstruction."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "artifacts": {"type": "string"},
                "bom": {"type": "string"},
                "cpl": {"type": "string"},
            },
            "required": ["project", "artifacts"],
        },
    },
    {
        "name": "boardsentinel_gate",
        "annotations": {
            "title": "Release gate",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "description": (
            "Run the release gate (audit + optional revision diff) under a policy. "
            "Returns passed/blocking findings; the caller must not fabricate a pass."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string", "description": "Path to the .eprj3 directory"},
                "base": {"type": "string", "description": "Optional baseline revision"},
                "config": {"type": "string", "description": "Optional boardsentinel.toml path"},
                "artifacts": {"type": "string", "description": "Optional Gerber ZIP/directory for CAM checks"},
                "bom": {"type": "string", "description": "Optional exported BOM CSV"},
                "cpl": {"type": "string", "description": "Optional exported CPL CSV"},
                "manifest": {"type": "string", "description": "Optional evidence manifest JSON"},
            },
            "required": ["project"],
        },
    },
]


def _project_summary(project) -> dict[str, Any]:
    return {
        "name": project.name,
        "root": str(project.root),
        "schematic_components": len(project.schematic.components),
        "schematic_nets": len(project.schematic.nets),
        "pcb_components": len(project.pcb.components),
        "pcb_pad_nets": len(project.pcb.pad_nets),
    }


def _content(payload: dict[str, Any]) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}]}


def _call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "boardsentinel_check":
        project = load_project(arguments["project"])
        config = GateConfig.load(project.root)
        findings = run_audit(project, config.net_aliases)
        return _content(
            {
                "project": _project_summary(project),
                "summary": summarize(findings),
                "findings": [f.to_dict() for f in findings],
            }
        )
    if name == "boardsentinel_diff":
        base = load_project(arguments["base"])
        head = load_project(arguments["head"])
        return _content({"diff": run_diff(base, head).to_dict()})
    if name == "boardsentinel_cam":
        project = load_project(arguments["project"])
        findings, _cam = run_cam(
            project,
            arguments["artifacts"],
            arguments.get("bom"),
            arguments.get("cpl"),
            arguments.get("manifest"),
        )
        return _content(
            {
                "project": _project_summary(project),
                "summary": summarize(findings),
                "findings": [f.to_dict() for f in findings],
            }
        )
    if name == "boardsentinel_gate":
        project = load_project(arguments["project"])
        base = load_project(arguments["base"]) if arguments.get("base") else None
        config = GateConfig.load(project.root, arguments.get("config"))
        return _content(
            run_gate(
                project,
                base=base,
                config=config,
                artifacts=arguments.get("artifacts"),
                bom=arguments.get("bom"),
                cpl=arguments.get("cpl"),
                manifest=arguments.get("manifest"),
            ).to_dict()
        )
    raise ValueError(f"unknown tool: {name}")


def handle(request: dict[str, Any]) -> dict[str, Any] | None:
    """Handle one JSON-RPC message. Returns None for notifications."""
    request_id = request.get("id")
    if request_id is None:
        return None  # notification (e.g. notifications/initialized)
    method = request.get("method")
    try:
        if method == "initialize":
            result = {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "boardsentinel", "version": __version__},
            }
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "ping":
            result = {}
        elif method == "tools/call":
            params = request.get("params") or {}
            result = _call_tool(str(params.get("name")), params.get("arguments") or {})
        else:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": f"method not found: {method}"},
            }
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    except Exception as exc:  # surfaced to the agent, never swallowed
        traceback.print_exc(file=sys.stderr)
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32603, "message": f"{type(exc).__name__}: {exc}"},
        }


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            print(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": "parse error"},
                    }
                ),
                flush=True,
            )
            continue
        response = handle(request)
        if response is not None:
            print(json.dumps(response, ensure_ascii=False), flush=True)
    return 0