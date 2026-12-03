"""Self-contained HTML report (no external assets)."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from .gate import GateResult
from .model import Project

SEVERITY_LABEL = {"solid": "阻断候选 (solid)", "info": "提示 (info)", "advice": "建议 (advice)"}
RISK_LABEL = {"high": "高", "medium": "中", "low": "低"}

STYLE = """
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Microsoft YaHei',sans-serif;
margin:0;background:#f5f6f8;color:#1f2328}
main{max-width:1100px;margin:0 auto;padding:32px 24px 64px}
h1{font-size:24px;margin:0 0 8px}h2{font-size:18px;margin:28px 0 12px}
.sub{color:#59636e;margin:0 0 18px}
.status{display:inline-block;padding:6px 14px;border-radius:999px;font-weight:600;color:#fff}
.pass{background:#1a7f37}.block{background:#cf222e}
.cards{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0 6px}
.card{background:#fff;border:1px solid #d0d7de;border-radius:10px;padding:12px 16px;min-width:130px}
.card b{display:block;font-size:22px;margin-top:4px}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #d0d7de;border-radius:8px;overflow:hidden}
th,td{padding:8px 10px;border-bottom:1px solid #eaeef2;text-align:left;vertical-align:top;font-size:13px}
th{background:#f6f8fa;font-weight:600}tr:last-child td{border-bottom:none}
code{background:#eff1f3;padding:1px 5px;border-radius:4px;font-size:12px}
details{background:#fff;border:1px solid #d0d7de;border-radius:8px;padding:10px 14px;margin-top:10px}
.muted{color:#59636e;font-size:12px}
"""


def _e(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    head = "".join(f"<th>{_e(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{_e(cell)}</td>" for cell in row) + "</tr>" for row in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render_html(project: Project, result: GateResult) -> str:
    status = "PASS（允许放行）" if result.passed else "BLOCK（禁止放行）"
    status_class = "pass" if result.passed else "block"
    parts: list[str] = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        f"<title>BoardSentinel — {_e(result.project_name)}</title>",
        f"<style>{STYLE}</style></head><body><main>",
        f"<h1>BoardSentinel 审查报告 — {_e(result.project_name)}</h1>",
        f"<p class='sub'>结论：<span class='status {status_class}'>{_e(status)}</span>"
        + (
            f"　对比基线：<code>{_e(result.base_name)}</code>"
            if result.base_name
            else "　模式：单快照"
        )
        + "</p>",
        "<div class='cards'>",
        f"<div class='card'>solid<b>{result.summary.get('solid', 0)}</b></div>",
        f"<div class='card'>info<b>{result.summary.get('info', 0)}</b></div>",
        f"<div class='card'>advice<b>{result.summary.get('advice', 0)}</b></div>",
        f"<div class='card'>原理图器件<b>{len(project.schematic.components)}</b></div>",
        f"<div class='card'>网络<b>{len(project.schematic.nets)}</b></div>",
        f"<div class='card'>PCB 焊盘网络<b>{len(project.pcb.pad_nets)}</b></div>",
        "</div>",
    ]

    if result.blocking:
        parts.append("<h2>阻断项</h2>")
        parts.append(
            _table(
                ["代码", "说明"],
                [[f.code, f.message] for f in result.blocking],
            )
        )
    others = [f for f in result.findings if f not in result.blocking]
    if others:
        parts.append("<h2>其它发现（只报告，不拦截）</h2>")
        parts.append(
            _table(
                ["级别", "代码", "说明"],
                [[SEVERITY_LABEL.get(f.severity, f.severity), f.code, f.message] for f in others],
            )
        )

    diff = result.diff
    if diff is not None:
        parts.append("<h2>版本差异</h2>")
        if diff.components:
            parts.append("<h3>器件变化</h3>")
            parts.append(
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
        if diff.nets:
            parts.append("<h3>网络变化</h3>")
            parts.append(
                _table(
                    ["网络", "变化", "风险", "关联网络", "备注"],
                    [
                        [
                            n.name,
                            n.change,
                            RISK_LABEL.get(n.risk, n.risk),
                            ", ".join(n.related_nets),
                            n.note,
                        ]
                        for n in diff.nets
                    ],
                )
            )
        if diff.pads:
            parts.append("<h3>焊盘网络变化</h3>")
            parts.append(
                _table(
                    ["器件", "焊盘", "变化", "旧网络", "新网络"],
                    [
                        [p.designator, p.pad, p.change, p.base_net or "-", p.head_net or "-"]
                        for p in diff.pads
                    ],
                )
            )
        if diff.board:
            parts.append("<h3>板级变化</h3>")
            parts.append(
                _table(
                    ["事项", "风险", "说明"],
                    [[b.aspect, RISK_LABEL.get(b.risk, b.risk), b.note] for b in diff.board],
                )
            )

    if project.files:
        summary = _table(
            ["文件", "SHA-256（前 16 位）"],
            [[path, digest[:16]] for path, digest in sorted(project.files.items())],
        )
        parts.append("<h2>证据</h2>")
        parts.append(f"<details><summary>工程文件 SHA-256（{len(project.files)} 个）</summary>{summary}</details>")

    parts.append("<h2>本工具看不见什么</h2><ul>")
    for item in (
        "不替代完整 ERC/DRC，只做原理图—PCB—BOM 的确定性一致性核验。",
        "交付包只做结构核验，不反推 Gerber 铜层连通性。",
        "总线、短接符号、层次端口尚未完全展开。",
        "无法恢复的引脚网络以 info 报告，不代表通过。",
    ):
        parts.append(f"<li>{_e(item)}</li>")
    parts.append("</ul>")
    parts.append(
        "<p class='muted'>BoardSentinel · "
        + _e(result.project_name)
        + " · "
        + _e(json.dumps(result.summary, ensure_ascii=False))
        + "</p></main></body></html>"
    )
    return "".join(parts)


def write_html(path: str | Path, project: Project, result: GateResult) -> None:
    target = Path(path)
    if target.parent and not target.parent.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_html(project, result), encoding="utf-8")