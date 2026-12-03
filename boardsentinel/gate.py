"""Release gate: combines audit findings and revision diff under an explicit policy.

Trust and veto are deliberately separated:
a deterministic check can be solid without being allowed to block. The policy
file decides which codes may veto a release; everything else is reported.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .audit import ADVICE, INFO, SOLID, Finding, run_audit, summarize
from .diff import DiffResult, HIGH, LOW, MEDIUM, run_diff
from .cam import run_cam
from .model import Project

DEFAULT_FAIL_ON = {
    "PIN_NET_MISMATCH",
    "COMPONENT_MISSING_IN_PCB",
    "COMPONENT_MISSING_IN_SCH",
    "PIN_SHORT",
    "NET_SPLIT",
    "NET_MERGE",
    "CAM_NO_ARTIFACTS",
    "CAM_COPPER_LAYER_MISSING",
    "CAM_OUTLINE_MISSING",
    "CAM_DRILL_MISSING",
    "CAM_OUTLINE_MISMATCH",
    "CAM_BOM_MISSING",
    "CAM_BOM_EXTRA",
    "CAM_BOM_EMPTY",
    "CAM_BOM_NO_DESIGNATOR",
    "CAM_CPL_EMPTY",
    "CAM_CPL_NO_DESIGNATOR",
    "CAM_CPL_EXTRA",
    "CAM_ARTIFACT_STALE",
}
DEFAULT_WARN_ON = {
    "PIN_MISSING_ON_PCB",
    "PCB_PAD_NET_WITHOUT_SCH_NET",
    "SCH_NETLIST_UNAVAILABLE",
    "COMPONENT_NETLIST_EMPTY",
    "AUTONET_NAME_DIFF",
    "GROUND_NET_ALIAS",
    "PAD_WITHOUT_SCH_PIN",
    "PAD_WITHOUT_NET",
    "SINGLE_PIN_NET",
    "UNCONNECTED_PIN",
    "NO_FOOTPRINT",
    "SUPPLY_WITHOUT_FLAG",
    "NET_WITHOUT_PINS",
    "NET_ADDED",
    "NET_REMOVED",
    "NET_ENDPOINTS_CHANGED",
    "NET_RENAMED",
    "COMPONENT_ADDED",
    "COMPONENT_REMOVED",
    "COMPONENT_MODIFIED",
    "PAD_NET_CHANGED",
    "PAD_ADDED",
    "PAD_REMOVED",
    "BOARD_OUTLINE_CHANGED",
    "STACKUP_CHANGED",
    "LAYER_COUNT_CHANGED",
    "CAM_COPPER_LAYER_EXTRA",
    "CAM_BOM_FOOTPRINT_MISMATCH",
    "CAM_BOM_VALUE_MISMATCH",
    "CAM_CPL_MISSING",
    "CAM_CPL_SIDE_MISMATCH",
    "CAM_DRILL_MIN",
    "CAM_DRILL_MIN_MISMATCH",
    "CAM_DRILL_COUNT",
    "NET_ALIAS_APPLIED",
    "EXCEPTION_APPLIED",
    "UNSUPPORTED_SEMANTIC",
}


@dataclass
class GateConfig:
    fail_on: set[str] = field(default_factory=lambda: set(DEFAULT_FAIL_ON))
    warn_on: set[str] = field(default_factory=lambda: set(DEFAULT_WARN_ON))
    require_diff: bool = False
    net_aliases: dict[str, str] = field(default_factory=dict)
    exceptions: list[dict] = field(default_factory=list)

    @classmethod
    def load(cls, project_root: Path, config_path: str | Path | None = None) -> "GateConfig":
        path = Path(config_path) if config_path else project_root / "boardsentinel.toml"
        if not path.is_file():
            return cls()
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            return cls()
        gate = data.get("gate", {})
        aliases = gate.get("net_aliases", {})
        if not isinstance(aliases, dict):
            aliases = {}
        exceptions = gate.get("exceptions", [])
        if not isinstance(exceptions, list):
            exceptions = []
        return cls(
            fail_on=set(gate.get("fail_on", DEFAULT_FAIL_ON)),
            warn_on=set(gate.get("warn_on", DEFAULT_WARN_ON)),
            require_diff=bool(gate.get("require_diff", False)),
            net_aliases={str(k): str(v) for k, v in aliases.items() if v is not None},
            exceptions=[item for item in exceptions if isinstance(item, dict)],
        )


@dataclass
class GateResult:
    project_name: str
    base_name: str | None
    passed: bool
    findings: list[Finding]
    diff: DiffResult | None
    config: GateConfig
    summary: dict[str, int] = field(default_factory=dict)

    @property
    def blocking(self) -> list[Finding]:
        return [f for f in self.findings if _is_blocking(f, self.config)]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f not in self.blocking]

    def to_dict(self) -> dict[str, Any]:
        return {
            "project": self.project_name,
            "base": self.base_name,
            "passed": self.passed,
            "summary": self.summary,
            "blocking": [f.to_dict() for f in self.blocking],
            "findings": [f.to_dict() for f in self.findings],
            "diff": self.diff.to_dict() if self.diff else None,
            "policy": {
                "fail_on": sorted(self.config.fail_on),
                "warn_on": sorted(self.config.warn_on),
                "require_diff": self.config.require_diff,
            },
        }


def _rule_matches(finding: Finding, rule: dict) -> bool:
    code = str(rule.get("code", ""))
    if code and code != "*" and code != finding.code:
        return False
    for key in ("designator", "pin", "pad", "net", "name"):
        expected = rule.get(key)
        if expected is None:
            continue
        if str(finding.details.get(key)) != str(expected):
            return False
    return True


def _apply_exceptions(findings: list[Finding], rules: list[dict]) -> list[Finding]:
    if not rules:
        return findings
    out: list[Finding] = []
    for finding in findings:
        rule = next((r for r in rules if _rule_matches(finding, r)), None)
        if rule is None:
            out.append(finding)
            continue
        out.append(
            Finding(
                "EXCEPTION_APPLIED",
                INFO,
                f"suppressed {finding.code}: {finding.message} "
                f"(reason: {rule.get('reason', 'no reason recorded')})",
                {
                    "original_code": finding.code,
                    "original_details": finding.details,
                    "reason": rule.get("reason", ""),
                    "owner": rule.get("owner", ""),
                },
            )
        )
    return out


def _is_blocking(finding: Finding, config: GateConfig) -> bool:
    if finding.severity != SOLID:
        return False
    if finding.code in config.fail_on:
        return True
    return finding.code == "DIFF_REQUIRED" and config.require_diff


def _diff_findings(diff: DiffResult) -> list[Finding]:
    findings: list[Finding] = []
    risk_to_severity = {HIGH: SOLID, MEDIUM: INFO, LOW: ADVICE}
    for change in diff.components:
        findings.append(
            Finding(
                f"COMPONENT_{change.change.upper()}",
                risk_to_severity.get(change.risk, INFO),
                f"{change.designator} {change.change}: {change.fields}",
                change.to_dict(),
            )
        )
    for change in diff.nets:
        findings.append(
            Finding(
                change.change,
                risk_to_severity.get(change.risk, INFO),
                f"net {change.name!r}: {change.change}"
                + (f" ({change.note})" if change.note else ""),
                change.to_dict(),
            )
        )
    for change in diff.pads:
        findings.append(
            Finding(
                change.change,
                INFO,
                f"{change.designator}.{change.pad}: pad net {change.base_net!r} -> {change.head_net!r}",
                change.to_dict(),
            )
        )
    for change in diff.board:
        findings.append(
            Finding(change.aspect, risk_to_severity.get(change.risk, INFO), change.note)
        )
    return findings


def run_gate(
    project: Project,
    base: Project | None = None,
    config: GateConfig | None = None,
    artifacts: str | None = None,
    bom: str | None = None,
    cpl: str | None = None,
    manifest: str | None = None,
) -> GateResult:
    config = config or GateConfig.load(project.root)
    findings = run_audit(project, config.net_aliases)
    if artifacts:
        cam_findings, _cam_result = run_cam(project, artifacts, bom, cpl, manifest)
        findings.extend(cam_findings)
    diff = None
    if base is not None:
        diff = run_diff(base, project)
        findings.extend(_diff_findings(diff))
    findings = _apply_exceptions(findings, config.exceptions)
    if config.require_diff and base is None:
        findings.append(
            Finding(
                "DIFF_REQUIRED",
                SOLID,
                "policy requires a base revision for a release gate",
                {},
            )
        )
    summary = summarize(findings)
    blocking = [f for f in findings if _is_blocking(f, config)]
    return GateResult(
        project_name=project.name,
        base_name=base.name if base else None,
        passed=not blocking,
        findings=findings,
        diff=diff,
        config=config,
        summary=summary,
    )