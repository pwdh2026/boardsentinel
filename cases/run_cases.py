#!/usr/bin/env python3
"""Run the three competition cases and check their expected outcomes.

Usage:
    python cases/run_cases.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = Path(__file__).resolve().parent


def run(args: list[str]) -> tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, "-m", "boardsentinel", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    return proc.returncode, proc.stdout + proc.stderr


def main() -> int:
    failures = 0

    code, out = run(["check", str(CASES / "case1-clean" / "project")])
    ok = code == 0 and "solid=0" in out
    print(f"[{'PASS' if ok else 'FAIL'}] case1-clean: expected exit 0 / solid=0, got exit {code}")
    if not ok:
        failures += 1
        print(out)

    code, out = run(
        [
            "gate",
            str(CASES / "case2-net-split" / "head"),
            "--base",
            str(CASES / "case2-net-split" / "base"),
        ]
    )
    ok = code == 1 and "NET_SPLIT" in out and "PIN_NET_MISMATCH" in out
    print(f"[{'PASS' if ok else 'FAIL'}] case2-net-split: expected block with NET_SPLIT, got exit {code}")
    if not ok:
        failures += 1
        print(out)

    code, out = run(
        [
            "gate",
            str(CASES / "case3-padnet-drift" / "head"),
            "--base",
            str(CASES / "case3-padnet-drift" / "base"),
        ]
    )
    ok = code == 1 and "PIN_NET_MISMATCH" in out
    print(f"[{'PASS' if ok else 'FAIL'}] case3-padnet-drift: expected block with PIN_NET_MISMATCH, got exit {code}")
    if not ok:
        failures += 1
        print(out)

    code, out = run(
        [
            "gate",
            str(CASES / "case1-clean" / "project"),
            "--artifacts",
            str(CASES / "case4-cam-missing-drill" / "exports"),
        ]
    )
    ok = code == 1 and "CAM_DRILL_MISSING" in out
    print(
        f"[{'PASS' if ok else 'FAIL'}] case4-cam-missing-drill: "
        f"expected block with CAM_DRILL_MISSING, got exit {code}"
    )
    if not ok:
        failures += 1
        print(out)

    if failures:
        print(f"\n{failures} case(s) failed")
        return 1
    print("\nAll 4 cases passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())