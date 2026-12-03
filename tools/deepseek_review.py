#!/usr/bin/env python3
"""Generate a reproducible DeepSeek explanation record for BoardSentinel.

The API key is read from DEEPSEEK_API_KEY only. It is never written to the
record, the repository, or stdout.

Usage:
    DEEPSEEK_API_KEY=... python tools/deepseek_review.py --suite cases \
        --model deepseek-v4-pro --out docs/model-runs/deepseek-2026-12-03.md
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boardsentinel import __version__  # noqa: E402
from boardsentinel.explain import build_messages, build_payload, check_response  # noqa: E402
from boardsentinel.gate import run_gate  # noqa: E402
from boardsentinel.project import load_project  # noqa: E402

CASES = {
    "case1-clean": ("cases/case1-clean/project", None, None),
    "case2-net-split": ("cases/case2-net-split/head", "cases/case2-net-split/base", None),
    "case3-padnet-drift": ("cases/case3-padnet-drift/head", "cases/case3-padnet-drift/base", None),
    "case4-cam-missing-drill": (
        "cases/case1-clean/project",
        None,
        "cases/case4-cam-missing-drill/exports",
    ),
}


def call_deepseek(
    base_url: str,
    model: str,
    api_key: str,
    messages: list[dict[str, str]],
    max_tokens: int,
) -> dict:
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": max_tokens,
        "stream": False,
    }
    request = urllib.request.Request(
        base_url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        body = exc.read()[:500].decode("utf-8", "replace")
        raise RuntimeError(f"DeepSeek HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"DeepSeek connection failed: {exc.reason}") from exc


def write_record(out_path: Path, record: dict) -> Path:
    json_path = out_path.with_suffix(".json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# DeepSeek 审查解释验证记录",
        "",
        f"- 生成时间：{record['generated_at']}",
        f"- 提供方：DeepSeek（{record['base_url_host']}）",
        f"- 模型：请求 `{record['requested_model']}`，返回 `{record['returned_model']}`",
        f"- BoardSentinel：{record['boardsentinel_version']}",
        "- 说明：确定性 finding 由 BoardSentinel 计算；DeepSeek 只解释，不参与判据。",
        "- 密钥：通过 `DEEPSEEK_API_KEY` 环境变量提供，未写入本记录或仓库。",
        "",
    ]
    for case in record["cases"]:
        lines.append(f"## {case['case']}")
        lines.append("")
        lines.append(
            f"- 闸门：{'PASS' if case['passed'] else 'BLOCK'}；"
            f"solid={case['summary'].get('solid', 0)} "
            f"info={case['summary'].get('info', 0)} "
            f"advice={case['summary'].get('advice', 0)}"
        )
        if case.get("blocking_codes"):
            lines.append(f"- 阻断代码：{', '.join(case['blocking_codes'])}")
        lines.append("")
        lines.append("### 模型输出")
        lines.append("")
        lines.append(case["response"])
        lines.append("")
        lines.append("### 守卫检查")
        lines.append("")
        lines.append(f"- 阻断代码是否保留：{case['guardrail']['blocking_codes_mentioned']}")
        if case["guardrail"]["missing_blocking_codes"]:
            lines.append(
                f"- 缺失代码：{', '.join(case['guardrail']['missing_blocking_codes'])}"
            )
        if case["guardrail"]["suspicious_pass_claims"]:
            lines.append(
                "- ⚠️ 可疑放行措辞："
                + ", ".join(case["guardrail"]["suspicious_pass_claims"])
            )
        else:
            lines.append("- 未检测到可疑放行措辞")
        lines.append("")
        if case.get("usage"):
            lines.append(f"- 用量：{json.dumps(case['usage'], ensure_ascii=False)}")
            lines.append("")
        lines.append("<details><summary>确定性输入</summary>")
        lines.append("")
        lines.append("```json")
        lines.append(json.dumps(case["payload"], ensure_ascii=False, indent=2))
        lines.append("```")
        lines.append("")
        lines.append("</details>")
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["cases"], default="cases")
    parser.add_argument("--model", default=os.environ.get("DEEPSEEK_MODEL", "deepseek-flash"))
    parser.add_argument(
        "--base-url",
        default=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )
    parser.add_argument("--max-tokens", type=int, default=6000)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("DEEPSEEK_API_KEY is not set", file=sys.stderr)
        return 2

    out_path = Path(args.out)
    generated_at = datetime.now(timezone.utc).isoformat()
    cases = []
    returned_model = args.model
    for name, (project_path, base_path, artifacts) in CASES.items():
        project = load_project(ROOT / project_path)
        base = load_project(ROOT / base_path) if base_path else None
        result = run_gate(project, base=base, artifacts=artifacts)
        payload = build_payload(name, result)
        messages = build_messages(payload)
        data = call_deepseek(
            args.base_url, args.model, api_key, messages, args.max_tokens
        )
        choice = (data.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content", "")
        returned_model = data.get("model") or returned_model
        guardrail = check_response(payload, text)
        cases.append(
            {
                "case": name,
                "passed": payload["passed"],
                "summary": payload["summary"],
                "blocking_codes": [item["code"] for item in payload["blocking"]],
                "payload": payload,
                "response": text,
                "guardrail": guardrail,
                "usage": data.get("usage"),
                "api_id": data.get("id"),
            }
        )
        print(
            f"{name}: passed={payload['passed']} "
            f"guardrail={'ok' if not guardrail['missing_blocking_codes'] and not guardrail['suspicious_pass_claims'] else 'CHECK'}"
        )
        time.sleep(0.5)

    record = {
        "schema": "deepseek-verification-v1",
        "generated_at": generated_at,
        "provider": "DeepSeek",
        "base_url_host": urlparse(args.base_url).hostname,
        "requested_model": args.model,
        "returned_model": returned_model,
        "boardsentinel_version": __version__,
        "cases": cases,
    }
    json_path = write_record(out_path, record)
    print(f"record written: {out_path} / {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())