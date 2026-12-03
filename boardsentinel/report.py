"""Human and machine readable reports."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .audit import ADVICE, INFO, SOLID
from .gate import GateResult
from .model import Project

SEVERITY_LABEL = {SOLID: "阻断候选 (solid)", INFO: "提示 (info)", ADVICE: "建议 (advice)"}
RISK_LABEL = {"high": "高", "medium": "中", "low": "低"}


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def render_markdown(
    project: Project,
    result: GateResult,
    include_hashes: bool = True,
) -> str:
    status = "PASS（允许放行）" if result.passed else "BLOCK（禁止放行）"
    lines: list[str] = []
    lines.append(f"# BoardSentinel 审查报告 — {result.project_name}")
    lines.append("")
    lines.append(f"> 结论：**{status}**")
    if result.base_name:
        base_label = result.base_name
        if result.diff is not None and result.base_name == result.project_name:
            base_label = f"{result.base_name} ({result.diff.base_root})"
        lines.append(f"> 对比基线：`{base_label}` → `{result.project_name}`")
    else:
        lines.append("> 模式：单快照核验（未提供基线版本）")
    lines.append("")
    counts = result.summary
    lines.append("## 摘要")
    lines.append("")
    lines.append(
        _table(
            ["级别", "数量"],
            [
                [SEVERITY_LABEL[SOLID], counts.get(SOLID, 0)],
                [SEVERITY_LABEL[INFO], counts.get(INFO, 0)],
                [SEVERITY_LABEL[ADVICE], counts.get(ADVICE, 0)],
            ],
        )
    )
    lines.append("")
    lines.append(
        f"项目规模：原理图器件 {len(project.schematic.components)} · "
        f"网络 {len(project.schematic.nets)} · "
        f"PCB 器件 {len(project.pcb.components)} · "
        f"焊盘网络 {len(project.pcb.pad_nets)}"
    )
    lines.append("")

    blocking = result.blocking
    if blocking:
        lines.append("## 阻断项")
        lines.append("")
        lines.append(
            _table(
                ["代码", "说明", "定位"],
                [
                    [
                        f.code,
                        f.message,
                        ", ".join(
                            f"{k}={v}"
                            for k, v in f.details.items()
                            if k in ("designator", "pin", "pad", "net")
                        ),
                    ]
                    for f in blocking
                ],
            )
        )
        lines.append("")

    others = [f for f in result.findings if f not in blocking]
    if others:
        lines.append("## 其它发现（只报告，不拦截）")
        lines.append("")
        lines.append(
            _table(
                ["级别", "代码", "说明"],
                [
                    [SEVERITY_LABEL.get(f.severity, f.severity), f.code, f.message]
                    for f in others
                ],
            )
        )
        lines.append("")

    diff = result.diff
    if diff is not None:
        lines.append("## 版本差异")
        lines.append("")
        if diff.components:
            lines.append("### 器件变化")
            lines.append("")
            lines.append(
                _table(
                    ["位号", "变化", "风险", "字段"],
                    [
                        [
                            c.designator,
                            c.change,
                            RISK_LABEL.get(c.risk, c.risk),
                            "; ".join(f"{k}: {v[0]} → {v[1]}" for k, v in c.fields.items()),
                        ]
                        for c in diff.components
                    ],
                )
            )
            lines.append("")
        if diff.nets:
            lines.append("### 网络变化")
            lines.append("")
            lines.append(
                _table(
                    ["网络", "变化", "风险", "关联网络", "备注"],
                    [
                        [
                            n.name,
                            n.change,
                            RISK_LABEL.get(n.risk, n.risk),
                            ", ".join(n.related_nets) or "-",
                            n.note or "-",
                        ]
                        for n in diff.nets
                    ],
                )
            )
            lines.append("")
        if diff.pads:
            lines.append("### 焊盘网络变化")
            lines.append("")
            lines.append(
                _table(
                    ["器件", "焊盘", "变化", "旧网络", "新网络"],
                    [
                        [
                            p.designator,
                            p.pad,
                            p.change,
                            p.base_net or "-",
                            p.head_net or "-",
                        ]
                        for p in diff.pads
                    ],
                )
            )
            lines.append("")
        if diff.board:
            lines.append("### 板级变化")
            lines.append("")
            lines.append(
                _table(
                    ["事项", "风险", "说明"],
                    [[b.aspect, RISK_LABEL.get(b.risk, b.risk), b.note] for b in diff.board],
                )
            )
            lines.append("")

    if include_hashes and project.files:
        lines.append("## 证据")
        lines.append("")
        lines.append(
            _table(
                ["文件", "SHA-256（前 16 位）"],
                [
                    [path, digest[:16]]
                    for path, digest in sorted(project.files.items())
                ],
            )
        )
        lines.append("")
        lines.append(
            "将本报告与 commit / tag 绑定，可证明本次放行针对的是哪一版工程文件。"
        )
        lines.append("")

    lines.append("## 本工具看不见什么")
    lines.append("")
    lines.append(
        "- 不替代 EDA 的完整 DRC/ERC：只做原理图—PCB—BOM 的确定性一致性核验。"
    )
    lines.append(
        "- 不反推 Gerber / 钻孔文件的铜层连通性；交付包核验是对文件证据的绑定，不是几何重建。"
    )
    lines.append(
        "- 总线（BUS）、短接符号（Short Symbol）与跨页层次端口尚未完全展开，遇到时会在诊断中提示。"
    )
    lines.append(
        "- 规则/权重由 `boardsentinel.toml` 决定；本报告不会把“无法证明”的问题说成“没问题”。"
    )
    lines.append("")
    return "\n".join(lines)


def render_console(result: GateResult) -> str:
    status = "PASS" if result.passed else "BLOCK"
    lines = [
        f"BoardSentinel: {result.project_name} - {status}",
        f"  solid={result.summary.get(SOLID, 0)} info={result.summary.get(INFO, 0)} "
        f"advice={result.summary.get(ADVICE, 0)}",
    ]
    if result.base_name:
        lines.append(f"  base: {result.base_name}")
    for finding in result.blocking:
        lines.append(f"  [BLOCK] {finding.code}: {finding.message}")
    for finding in result.findings:
        if finding in result.blocking:
            continue
        lines.append(f"  [{finding.severity.upper()}] {finding.code}: {finding.message}")
    return "\n".join(lines)