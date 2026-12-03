"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .audit import SOLID, run_audit, summarize
from .cam import run_cam
from .diff import run_diff
from .gate import GateConfig, run_gate
from .gitref import GitRefError, cleanup_worktree, resolve_base_ref
from .manifest import build_manifest, verify_manifest
from .mcp import main as run_mcp
from .model import Project
from .project import load_project
from .report import render_console, render_markdown
from .sarif import write_sarif
from .htmlreport import write_html


def _load(path: str) -> Project:
    return load_project(path)


def _print_json(data: dict) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _write_report(path: str | None, text: str) -> None:
    if not path:
        return
    target = Path(path)
    if target.parent and not target.parent.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _project_summary(project: Project) -> dict:
    return {
        "name": project.name,
        "root": str(project.root),
        "index": str(project.index_file) if project.index_file else None,
        "schematic_components": len(project.schematic.components),
        "schematic_nets": len(project.schematic.nets),
        "pcb_components": len(project.pcb.components),
        "pcb_pad_nets": len(project.pcb.pad_nets),
        "files": project.files,
        "warnings": project.warnings + project.schematic.warnings + project.pcb.warnings,
    }


def cmd_check(args: argparse.Namespace) -> int:
    project = _load(args.project)
    config = GateConfig.load(project.root)
    findings = run_audit(project, config.net_aliases)
    summary = summarize(findings)
    payload = {
        "project": _project_summary(project),
        "summary": summary,
        "findings": [f.to_dict() for f in findings],
    }
    if args.json:
        _print_json(payload)
    else:
        print(f"BoardSentinel check: {project.name}")
        print(
            f"  components={len(project.schematic.components)} "
            f"nets={len(project.schematic.nets)} "
            f"pcb_components={len(project.pcb.components)} "
            f"pad_nets={len(project.pcb.pad_nets)}"
        )
        print(f"  solid={summary[SOLID]} info={summary.get('info', 0)} advice={summary.get('advice', 0)}")
        for finding in findings:
            print(f"  [{finding.severity.upper()}] {finding.code}: {finding.message}")
        if project.warnings or project.schematic.warnings or project.pcb.warnings:
            print("  parser warnings:")
            for warning in project.warnings + project.schematic.warnings + project.pcb.warnings:
                print(f"    - {warning}")
    if args.report:
        # Check-level report: reuse the gate renderer without a diff/policy.
        result = run_gate(project)
        _write_report(args.report, render_markdown(project, result))
    if args.strict and summary[SOLID]:
        return 1
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    base = _load(args.base)
    head = _load(args.head)
    diff = run_diff(base, head)
    payload = {
        "base": _project_summary(base),
        "head": _project_summary(head),
        "diff": diff.to_dict(),
    }
    if args.json:
        _print_json(payload)
    else:
        label = base.name
        if base.name == head.name:
            label = f"{base.name} ({base.root})"
        print(f"BoardSentinel diff: {label} → {head.name} ({head.root})")
        print(
            f"  components={len(diff.components)} nets={len(diff.nets)} "
            f"pads={len(diff.pads)} board={len(diff.board)} "
            f"high_risk={len(diff.high_risk)}"
        )
        for change in diff.components:
            print(f"  [component/{change.risk}] {change.designator} {change.change} {change.fields}")
        for change in diff.nets:
            print(f"  [net/{change.risk}] {change.name} {change.change} {change.note}")
        for change in diff.pads:
            print(
                f"  [pad] {change.designator}.{change.pad} {change.change} "
                f"{change.base_net} -> {change.head_net}"
            )
        for change in diff.board:
            print(f"  [board/{change.risk}] {change.aspect} {change.note}")
    if args.report:
        # A gate-style report with the diff attached and no audit noise.
        result = run_gate(head, base=base)
        _write_report(args.report, render_markdown(head, result))
    if args.fail_on_high_risk and diff.high_risk:
        return 1
    return 0


def cmd_gate(args: argparse.Namespace) -> int:
    project = _load(args.project)
    worktree = None
    root = None
    try:
        if args.base_ref:
            base_path, worktree, root = resolve_base_ref(project.root, args.base_ref)
            base = _load(base_path)
        else:
            base = _load(args.base) if args.base else None
        config = GateConfig.load(project.root, args.config)
        result = run_gate(
            project,
            base=base,
            config=config,
            artifacts=args.artifacts,
            bom=args.bom,
            cpl=args.cpl,
        )
    except GitRefError as exc:
        print(f"git ref error: {exc}", file=sys.stderr)
        return 2
    finally:
        if worktree is not None and root is not None:
            cleanup_worktree(worktree, root)
    payload = result.to_dict()
    payload["project_detail"] = _project_summary(project)
    if args.json:
        _print_json(payload)
    else:
        print(render_console(result))
    if args.report:
        _write_report(args.report, render_markdown(project, result))
    if args.sarif:
        write_sarif(args.sarif, result, project)
    if args.html:
        write_html(args.html, project, result)
    return 0 if result.passed else 1


def cmd_manifest(args: argparse.Namespace) -> int:
    project = _load(args.project)
    manifest = build_manifest(project, args.artifact)
    text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        target = Path(args.out)
        if target.parent and not target.parent.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"manifest written to {target} ({len(manifest['files'])} files, "
              f"{len(manifest['artifacts'])} artifacts)")
    else:
        print(text, end="")
    return 0


def cmd_verify_manifest(args: argparse.Namespace) -> int:
    issues = verify_manifest(args.manifest)
    if issues:
        print(f"manifest verification FAILED ({len(issues)} issue(s))")
        for issue in issues:
            print(f"  - {issue}")
        return 1
    print("manifest verification OK: all project files and artifacts match")
    return 0


def cmd_cam(args: argparse.Namespace) -> int:
    project = _load(args.project)
    findings, cam_result = run_cam(
        project, args.artifacts, args.bom, args.cpl, args.manifest
    )
    summary = summarize(findings)
    if args.json:
        _print_json(
            {
                "project": _project_summary(project),
                "summary": summary,
                "findings": [f.to_dict() for f in findings],
                "cam": {
                    "files": cam_result.files,
                    "gerbers": [g.name for g in cam_result.gerbers],
                    "drills": [d.name for d in cam_result.drills],
                    "bom_designators": sorted(cam_result.bom_designators),
                    "cpl_designators": sorted(cam_result.cpl_designators),
                },
            }
        )
    else:
        print(f"BoardSentinel cam: {project.name}")
        print(f"  solid={summary[SOLID]} info={summary.get('info', 0)} advice={summary.get('advice', 0)}")
        for finding in findings:
            print(f"  [{finding.severity.upper()}] {finding.code}: {finding.message}")
    return 1 if summary[SOLID] else 0


def cmd_mcp(_args: argparse.Namespace) -> int:
    return run_mcp()


def cmd_doctor(_args: argparse.Namespace) -> int:
    print("BoardSentinel doctor")
    print(f"  version: {__version__}")
    print(f"  python: {sys.version.split()[0]}")
    print(f"  cwd: {Path.cwd()}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="boardsentinel",
        description="Hardware revision sentinel for EasyEDA Pro .eprj3 projects.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="cross-check one project snapshot")
    p_check.add_argument("project", help="project directory or .eprj3 file")
    p_check.add_argument("--json", action="store_true")
    p_check.add_argument("--report", help="write a Markdown report")
    p_check.add_argument("--strict", action="store_true", help="exit 1 if solid findings exist")
    p_check.set_defaults(func=cmd_check)

    p_diff = sub.add_parser("diff", help="semantic diff between two revisions")
    p_diff.add_argument("base", help="baseline project")
    p_diff.add_argument("head", help="new project revision")
    p_diff.add_argument("--json", action="store_true")
    p_diff.add_argument("--report", help="write a Markdown report")
    p_diff.add_argument(
        "--fail-on-high-risk",
        action="store_true",
        help="exit 1 when high-risk changes are present",
    )
    p_diff.set_defaults(func=cmd_diff)

    p_gate = sub.add_parser("gate", help="release gate (audit + optional revision diff)")
    p_gate.add_argument("project", help="project directory or .eprj3 file")
    base_group = p_gate.add_mutually_exclusive_group()
    base_group.add_argument("--base", help="baseline project directory")
    base_group.add_argument(
        "--base-ref", help="git ref (tag/branch/commit) checked out into a temporary worktree"
    )
    p_gate.add_argument("--config", help="policy TOML (default: <project>/boardsentinel.toml)")
    p_gate.add_argument("--artifacts", help="Gerber ZIP/directory for CAM checks")
    p_gate.add_argument("--bom", help="Exported BOM CSV")
    p_gate.add_argument("--cpl", help="Exported CPL CSV")
    p_gate.add_argument("--manifest", help="manifest JSON for evidence verification")
    p_gate.add_argument("--json", action="store_true")
    p_gate.add_argument("--report", help="write a Markdown report")
    p_gate.add_argument("--sarif", help="write SARIF 2.1.0 for GitHub code scanning")
    p_gate.add_argument("--html", help="write a self-contained HTML report")
    p_gate.set_defaults(func=cmd_gate)

    p_manifest = sub.add_parser(
        "manifest", help="bind project files and artifacts to SHA-256 evidence"
    )
    p_manifest.add_argument("project", help="project directory or .eprj3 file")
    p_manifest.add_argument(
        "--artifact",
        action="append",
        default=[],
        help="exported artifact to bind (Gerber zip, BOM, CPL...); repeatable",
    )
    p_manifest.add_argument("--out", help="write manifest JSON to this path")
    p_manifest.set_defaults(func=cmd_manifest)

    p_verify = sub.add_parser(
        "verify-manifest", help="re-hash project files and artifacts against a manifest"
    )
    p_verify.add_argument("manifest", help="manifest JSON produced by `manifest`")
    p_verify.set_defaults(func=cmd_verify_manifest)

    p_cam = sub.add_parser("cam", help="structural Gerber/drill/BOM/CPL checks")
    p_cam.add_argument("project", help="project directory or .eprj3 file")
    p_cam.add_argument("--artifacts", required=True, help="Gerber ZIP/directory")
    p_cam.add_argument("--bom", help="BOM CSV (auto-detected in a directory)")
    p_cam.add_argument("--cpl", help="CPL CSV (auto-detected in a directory)")
    p_cam.add_argument("--manifest", help="manifest JSON for artifact/project hash verification")
    p_cam.add_argument("--json", action="store_true")
    p_cam.set_defaults(func=cmd_cam)

    p_mcp = sub.add_parser("mcp", help="run the read-only MCP stdio server")
    p_mcp.set_defaults(func=cmd_mcp)

    p_doctor = sub.add_parser("doctor", help="environment sanity check")
    p_doctor.set_defaults(func=cmd_doctor)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())