"""Prompt payload and guardrails for LLM explanations of deterministic results.

The model is never allowed to change the gate. It receives a compact JSON
summary of BoardSentinel's findings and may only explain them.
"""

from __future__ import annotations

import json
from typing import Any

from .gate import GateResult

LIMITATIONS = [
    "不替代完整 ERC/DRC；只做原理图—PCB—BOM 的确定性一致性核验。",
    "不反推 Gerber/钻孔文件的铜层连通性。",
    "总线、短接符号、层次端口尚未完全展开。",
    "无法恢复的引脚网络以 info 报告，不代表通过。",
]

SYSTEM_PROMPT = """你是 BoardSentinel 的审查解释助手。你只能解释用户提供的确定性审查结果。
硬性规则：
1. 不得新增、删除、修改或推断任何 finding；
2. 不得把 info/advice 说成阻断项；
3. 当 passed=false 时，不得给出“通过/可以放行/没有问题”的结论；
4. 不得编造引脚、网络、器件或电气事实；信息不足时写“需要人工复核”；
5. 输出中文 Markdown，控制在 500 字以内，包含：结论、阻断项解释、改版风险、建议的人工复核、工具无法验证的部分。"""


def _finding_examples(findings, limit: int = 2) -> dict[str, dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for finding in findings:
        entry = grouped.setdefault(
            finding.code, {"count": 0, "examples": []}
        )
        entry["count"] += 1
        if len(entry["examples"]) < limit:
            entry["examples"].append(finding.message)
    return grouped


def build_payload(case: str, result: GateResult) -> dict[str, Any]:
    blocking_ids = {id(f) for f in result.blocking}
    blocking = [f for f in result.findings if id(f) in blocking_ids]
    others = [f for f in result.findings if id(f) not in blocking_ids]
    diff = None
    if result.diff is not None:
        diff = {
            "components": [c.to_dict() for c in result.diff.components[:20]],
            "nets": [n.to_dict() for n in result.diff.nets[:20]],
            "pads": [p.to_dict() for p in result.diff.pads[:20]],
            "board": [b.to_dict() for b in result.diff.board[:20]],
        }
    return {
        "schema": "boardsentinel-review-v1",
        "case": case,
        "project": result.project_name,
        "base": result.base_name,
        "passed": result.passed,
        "summary": result.summary,
        "blocking": [f.to_dict() for f in blocking],
        "info": _finding_examples([f for f in others if f.severity == "info"]),
        "advice": _finding_examples([f for f in others if f.severity == "advice"]),
        "diff": diff,
        "limitations": LIMITATIONS,
    }


def build_messages(payload: dict[str, Any]) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                "请只解释下面的确定性审查结果。不要新增或改写 finding；"
                "如果 passed=false，必须明确说明阻断项。\n\n```json\n"
                + json.dumps(payload, ensure_ascii=False, indent=2)
                + "\n```"
            ),
        },
    ]


def check_response(payload: dict[str, Any], text: str) -> dict[str, Any]:
    blocking_codes = [item["code"] for item in payload.get("blocking", [])]
    missing = [code for code in blocking_codes if code not in text]
    suspicious: list[str] = []
    if not payload.get("passed", True):
        negations = ("不能", "不得", "未", "无法", "没有", "不应", "不可", "尚未", "并非", "不是")
        for phrase in ("可以放行", "已通过", "没有问题", "通过检查", "允许发板", "可以发板"):
            start = 0
            while True:
                index = text.find(phrase, start)
                if index < 0:
                    break
                prefix = text[max(0, index - 12):index]
                if not any(word in prefix for word in negations):
                    suspicious.append(phrase)
                    break
                start = index + len(phrase)
    return {
        "blocking_codes_mentioned": not missing,
        "missing_blocking_codes": missing,
        "suspicious_pass_claims": suspicious,
    }