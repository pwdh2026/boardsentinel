"""Generate the three runnable demo cases from the clean blink fixture.

The clean project was generated with the official `easyeda/easyeda-eprj3-skill`
from its MIT-licensed `test/fixtures/blink.json` design. The variants below are
produced by appending higher-ticket records to the V3 logs, which is exactly how
the format represents edits.
"""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "tests" / "fixtures" / "blink-clean"
CASES = ROOT / "cases"


def _read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def _envelope(line: str) -> dict:
    text = line.strip().rstrip("|")
    head, _ = json.JSONDecoder().raw_decode(text)
    return head


def _find(lines: list[str], needle: str) -> tuple[str, dict]:
    for line in lines:
        if needle in line:
            head = _envelope(line)
            body = json.loads(line.strip().rstrip("|").split("||", 1)[1].rstrip("|"))
            return head["id"], body
    raise SystemExit(f"pattern not found: {needle}")


def _find_pad_net(lines: list[str], component_id: str, pad: str) -> tuple[str, dict]:
    for line in lines:
        try:
            head = _envelope(line)
        except (json.JSONDecodeError, ValueError):
            continue
        if head.get("type") != "PAD_NET":
            continue
        record_id = str(head.get("id") or "")
        try:
            parts = json.loads(record_id)
        except json.JSONDecodeError:
            continue
        if isinstance(parts, list) and parts[:3] == ["PAD_NET", component_id, pad]:
            body = json.loads(line.strip().rstrip("|").split("||", 1)[1].rstrip("|"))
            return record_id, body
    raise SystemExit(f"PAD_NET not found for {component_id}.{pad}")


def _split_variant(target: Path) -> None:
    shutil.copytree(CLEAN, target)
    page = target / "sch" / "Schematic1" / "P1.esch2"
    lines = _read_lines(page)
    line_id, body = _find(lines, '"lineGroup":"68f0295d162785c7"')
    new_wire = "aabbccdd00000011"
    new_line = "aabbccdd00000012"
    new_attr = "aabbccdd00000013"

    # Rewrite the baseline line in place. A head snapshot is allowed to contain
    # final records only; this also keeps file-order readers (official netlist)
    # and ticket-aware readers agreed on the same geometry.
    updated = dict(body)
    updated["endX"] = 740
    for index, line in enumerate(lines):
        if f'"id":"{line_id}"' in line and '"lineGroup":"68f0295d162785c7"' in line:
            head = _envelope(line)
            lines[index] = (
                json.dumps(head, ensure_ascii=False, separators=(",", ":"))
                + "||"
                + json.dumps(updated, ensure_ascii=False, separators=(",", ":"))
                + "|"
            )
            break
    page.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    records = [
        {"type": "WIRE", "ticket": 90002, "id": new_wire},
        {"type": "LINE", "ticket": 90003, "id": new_line},
        {"type": "ATTR", "ticket": 90004, "id": new_attr},
    ]
    bodies = [
        {"zIndex": 104, "yAxisDirection": "up"},
        {
            "fillColor": None,
            "fillStyle": None,
            "strokeColor": None,
            "strokeStyle": None,
            "strokeWidth": None,
            "startX": 760,
            "startY": 300,
            "endX": 880,
            "endY": 300,
            "lineGroup": new_wire,
            "yAxisDirection": "up",
        },
        {
            "x": 885,
            "y": 300,
            "rotation": 0,
            "color": None,
            "fontFamily": None,
            "fontSize": None,
            "fontWeight": None,
            "italic": None,
            "underline": None,
            "align": "LEFT_MIDDLE",
            "value": "LED_B",
            "keyVisible": False,
            "valueVisible": True,
            "key": "NET",
            "fillColor": None,
            "parentId": new_wire,
            "zIndex": 7,
            "yAxisDirection": "up",
        },
    ]
    with page.open("a", encoding="utf-8", newline="\n") as fh:
        for head, record_body in zip(records, bodies):
            fh.write(json.dumps(head, ensure_ascii=False, separators=(",", ":")))
            fh.write("||")
            fh.write(json.dumps(record_body, ensure_ascii=False, separators=(",", ":")))
            fh.write("|\n")


def _drift_variant(target: Path) -> None:
    shutil.copytree(CLEAN, target)
    pcb = target / "pcb" / "PCB1.epcb2"
    lines = _read_lines(pcb)
    record_id, body = _find_pad_net(lines, "296ac907b5143213", "2")
    updated = dict(body)
    updated["padNet"] = "CTRL"
    for index, line in enumerate(lines):
        try:
            head = _envelope(line)
        except (json.JSONDecodeError, ValueError):
            continue
        if head.get("id") == record_id:
            lines[index] = (
                json.dumps(head, ensure_ascii=False, separators=(",", ":"))
                + "||"
                + json.dumps(updated, ensure_ascii=False, separators=(",", ":"))
                + "|"
            )
            break
    pcb.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    if not CLEAN.exists():
        raise SystemExit(f"clean fixture missing: {CLEAN}")
    cases = CASES
    cases.mkdir(parents=True, exist_ok=True)
    for name in ("case1-clean", "case2-net-split", "case3-padnet-drift", "case4-cam-missing-drill"):
        target = cases / name
        if target.exists():
            shutil.rmtree(target)

    # case 1: clean snapshot
    shutil.copytree(CLEAN, cases / "case1-clean" / "project")

    # case 2: net split between schematic and PCB
    split_head = ROOT / "tests" / "fixtures" / "blink-net-split"
    if split_head.exists():
        shutil.rmtree(split_head)
    _split_variant(split_head)
    shutil.copytree(CLEAN, cases / "case2-net-split" / "base")
    shutil.copytree(split_head, cases / "case2-net-split" / "head")

    # case 3: PCB pad-net drift
    drift_head = ROOT / "tests" / "fixtures" / "blink-padnet-drift"
    if drift_head.exists():
        shutil.rmtree(drift_head)
    _drift_variant(drift_head)
    shutil.copytree(CLEAN, cases / "case3-padnet-drift" / "base")
    shutil.copytree(drift_head, cases / "case3-padnet-drift" / "head")

    # case 4: same clean project, but the fab exports are missing drill files
    case4_exports = cases / "case4-cam-missing-drill" / "exports"
    shutil.copytree(ROOT / "tests" / "fixtures" / "blink-exports", case4_exports)
    gerber_zip = case4_exports / "blink_GERBER.zip"
    staged_zip = case4_exports / "blink_GERBER.tmp"
    with zipfile.ZipFile(gerber_zip) as source, zipfile.ZipFile(staged_zip, "w") as dest:
        for name in source.namelist():
            if name.upper().endswith(".DRL"):
                continue
            dest.writestr(name, source.read(name))
    staged_zip.replace(gerber_zip)

    manifest = {
        "case1-clean": {
            "project": "case1-clean/project",
            "command": "check",
            "expected_exit": 0,
            "expected": "solid=0",
        },
        "case2-net-split": {
            "base": "case2-net-split/base",
            "head": "case2-net-split/head",
            "command": "gate diff",
            "expected_exit": 1,
            "expected": "NET_SPLIT + PIN_NET_MISMATCH",
        },
        "case3-padnet-drift": {
            "base": "case3-padnet-drift/base",
            "head": "case3-padnet-drift/head",
            "command": "gate diff",
            "expected_exit": 1,
            "expected": "PIN_NET_MISMATCH",
        },
        "case4-cam-missing-drill": {
            "project": "case1-clean/project",
            "artifacts": "case4-cam-missing-drill/exports",
            "command": "gate --artifacts",
            "expected_exit": 1,
            "expected": "CAM_DRILL_MISSING",
        },
    }
    (cases / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("cases written to", cases)


if __name__ == "__main__":
    main()