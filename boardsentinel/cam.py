"""Structural manufacturing-package checks (Gerber / drill / BOM / CPL).

This layer verifies that the files sent to the fab belong to the same board
revision as the .eprj3 project. It deliberately does NOT reconstruct copper
connectivity; see the limitations in the report.

Checks:
  - expected copper layers are present (from the project's used copper LAYERs);
  - outline and drill files exist;
  - the Gerber outline bounding box matches the project board outline;
  - BOM/CPL designators (and, when available, footprint/value) match the project;
  - drill minimum diameter is reported against the project via drill.

Gerber/drill parsing is intentionally structural: coordinates, apertures, flash
counts, drill hits and bounds. It handles the RS-274X and Excellon subset emitted
by the EasyEDA Pro client and common JLCPCB exports.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .audit import ADVICE, INFO, SOLID, Finding
from .manifest import verify_manifest
from .model import Project

GERBER_SUFFIXES = {
    ".gtl": "copper_top",
    ".gbl": "copper_bottom",
    ".gts": "mask_top",
    ".gbs": "mask_bottom",
    ".gto": "silk_top",
    ".gbo": "silk_bottom",
    ".gtp": "paste_top",
    ".gbp": "paste_bottom",
    ".gko": "outline",
    ".gm1": "outline",
    ".drl": "drill",
}

OUTLINE_TOLERANCE_MM = 0.5
DRILL_TOLERANCE_MM = 0.05
MAX_ZIP_FILES = 5000
MAX_ZIP_BYTES = 200 * 1024 * 1024


@dataclass
class GerberInfo:
    name: str
    category: str | None
    unit: str
    bbox: tuple[float, float, float, float] | None  # xmin, ymin, xmax, ymax in mm
    flashes: int
    draws: int
    apertures: int
    file_function: str | None = None

    @property
    def width(self) -> float | None:
        return None if self.bbox is None else self.bbox[2] - self.bbox[0]

    @property
    def height(self) -> float | None:
        return None if self.bbox is None else self.bbox[3] - self.bbox[1]


@dataclass
class DrillInfo:
    name: str
    unit: str
    hits: int
    min_diameter_mm: float | None
    bbox: tuple[float, float, float, float] | None


@dataclass
class CamResult:
    files: list[str] = field(default_factory=list)
    gerbers: list[GerberInfo] = field(default_factory=list)
    drills: list[DrillInfo] = field(default_factory=list)
    bom_designators: set[str] = field(default_factory=set)
    cpl_designators: set[str] = field(default_factory=set)
    warnings: list[str] = field(default_factory=list)


def _zip_entries(archive: zipfile.ZipFile, warnings: list[str]):
    total = 0
    count = 0
    for info in archive.infolist():
        if info.is_dir():
            continue
        name = info.filename.replace("\\", "/")
        parts = [part for part in name.split("/") if part]
        if name.startswith("/") or any(part == ".." for part in parts):
            warnings.append(f"ignored unsafe zip entry: {name}")
            continue
        count += 1
        total += info.file_size
        if count > MAX_ZIP_FILES or total > MAX_ZIP_BYTES:
            warnings.append("zip entry/size limit exceeded; remaining entries ignored")
            break
        yield name, archive.read(info)


def _read_artifacts(path: Path) -> tuple[dict[str, bytes], list[str]]:
    files: dict[str, bytes] = {}
    warnings: list[str] = []
    if path.is_dir():
        for item in sorted(path.rglob("*")):
            if item.is_file() and not item.is_symlink():
                try:
                    data = item.read_bytes()
                except OSError as exc:
                    warnings.append(f"cannot read {item}: {exc}")
                    continue
                if data[:4] == b"PK\x03\x04":
                    try:
                        with zipfile.ZipFile(io.BytesIO(data)) as archive:
                            for name, content in _zip_entries(archive, warnings):
                                files[name] = content
                    except zipfile.BadZipFile:
                        warnings.append(f"bad zip: {item}")
                else:
                    files[item.name] = data
    elif path.is_file():
        data = path.read_bytes()
        if data[:4] == b"PK\x03\x04":
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for name, content in _zip_entries(archive, warnings):
                    files[name] = content
        else:
            files[path.name] = data
    else:
        raise FileNotFoundError(f"artifact path not found: {path}")
    return files, warnings


def _classify(name: str, data: bytes) -> str | None:
    lower = name.lower()
    suffix = Path(lower).suffix
    if suffix in GERBER_SUFFIXES:
        return GERBER_SUFFIXES[suffix]
    if "drill" in lower and suffix in (".drl", ".txt", ""):
        return "drill"
    if "outline" in lower or "edge_cuts" in lower:
        return "outline"
    if "toplayer" in lower or lower.endswith("f_cu") or lower.endswith(".cu.gbr"):
        return "copper_top"
    if "bottomlayer" in lower or lower.endswith("b_cu"):
        return "copper_bottom"
    if "top" in lower and "copper" in lower:
        return "copper_top"
    if "bottom" in lower and "copper" in lower:
        return "copper_bottom"
    if "silk" in lower:
        return "silk_top" if "top" in lower or "f_" in lower else "silk_bottom"
    if "mask" in lower:
        return "mask_top" if "top" in lower or "f_" in lower else "mask_bottom"
    if "paste" in lower:
        return "paste_top" if "top" in lower or "f_" in lower else "paste_bottom"
    text = data[:400].decode("ascii", "ignore")
    match = re.search(r"%TF\.FileFunction,([^*%]+)\*%", text)
    if match:
        function = match.group(1).lower()
        if "copper" in function:
            if "top" in function or "l1" in function:
                return "copper_top"
            if "bot" in function:
                return "copper_bottom"
            return "copper_inner"
        if "soldermask" in function:
            return "mask_top" if "top" in function else "mask_bottom"
        if "legend" in function or "silkscreen" in function:
            return "silk_top" if "top" in function else "silk_bottom"
        if "paste" in function:
            return "paste_top" if "top" in function else "paste_bottom"
        if "profile" in function:
            return "outline"
    return None


def parse_gerber(name: str, data: bytes, category: str | None = None) -> GerberInfo:
    text = data.decode("utf-8", "replace")
    unit = "in" if "%MOIN" in text else "mm"
    function_match = re.search(r"%TF\.FileFunction,([^*%]+)\*%", text)
    function = function_match.group(1) if function_match else None
    decimals = 4
    fs_match = re.search(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%", text)
    if fs_match:
        decimals = int(fs_match.group(2))
    apertures = len(re.findall(r"%ADD\d+[^*%]*\*%", text))
    last_x = last_y = 0
    xmin = ymin = math.inf
    xmax = ymax = -math.inf
    flashes = draws = 0
    for match in re.finditer(r"X(-?\d+)?Y(-?\d+)?D0?([123])\*", text):
        if match.group(1) is not None:
            last_x = int(match.group(1))
        if match.group(2) is not None:
            last_y = int(match.group(2))
        scale = 10 ** decimals
        x = last_x / scale
        y = last_y / scale
        if unit == "in":
            x *= 25.4
            y *= 25.4
        xmin, xmax = min(xmin, x), max(xmax, x)
        ymin, ymax = min(ymin, y), max(ymax, y)
        if match.group(3) == "3":
            flashes += 1
        elif match.group(3) == "1":
            draws += 1
    bbox = None if xmin == math.inf else (xmin, ymin, xmax, ymax)
    return GerberInfo(
        name=name,
        category=category,
        unit=unit,
        bbox=bbox,
        flashes=flashes,
        draws=draws,
        apertures=apertures,
        file_function=function,
    )


def parse_drill(name: str, data: bytes) -> DrillInfo:
    text = data.decode("utf-8", "replace")
    unit = "in" if re.search(r"\bINCH\b", text, re.IGNORECASE) else "mm"
    tools: dict[int, float] = {}
    for match in re.finditer(r"T(\d+)C([\d.]+)", text):
        tools[int(match.group(1))] = float(match.group(2))
    current: int | None = None
    hits = 0
    min_d = None
    xmin = ymin = math.inf
    xmax = ymax = -math.inf
    for line in text.splitlines():
        line = line.strip()
        tool_match = re.fullmatch(r"T(\d+)", line)
        if tool_match:
            current = int(tool_match.group(1))
            continue
        coord = re.match(r"X([-\d.]+)Y([-\d.]+)", line)
        if not coord:
            continue
        hits += 1
        x = float(coord.group(1))
        y = float(coord.group(2))
        if unit == "in":
            x *= 25.4
            y *= 25.4
        xmin, xmax = min(xmin, x), max(xmax, x)
        ymin, ymax = min(ymin, y), max(ymax, y)
        if current is not None and current in tools:
            diameter = tools[current] * (25.4 if unit == "in" else 1.0)
            min_d = diameter if min_d is None else min(min_d, diameter)
    bbox = None if xmin == math.inf else (xmin, ymin, xmax, ymax)
    return DrillInfo(name=name, unit=unit, hits=hits, min_diameter_mm=min_d, bbox=bbox)


def _decode_text(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    if b"\x00" in data[:200]:
        try:
            return data.decode("utf-16-le")
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8-sig", "replace")


def _read_table(data: bytes) -> list[dict[str, str]]:
    text = _decode_text(data)
    sample = "\n".join(text.splitlines()[:5])
    delimiter = "\t" if sample.count("\t") >= sample.count(",") else ","
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    if not rows:
        return []
    header = [cell.strip().strip('"').lower().replace(" ", "").replace("_", "") for cell in rows[0]]
    out: list[dict[str, str]] = []
    for row in rows[1:]:
        if not row or not any(cell.strip() for cell in row):
            continue
        out.append(
            {
                header[index]: (row[index].strip().strip('"') if index < len(row) else "")
                for index in range(len(header))
            }
        )
    return out


def _designators(value: str) -> set[str]:
    return {item.strip() for item in re.split(r"[,;\s]+", value or "") if item.strip()}


def _project_bbox_mm(project: Project) -> tuple[float, float] | None:
    xs: list[float] = []
    ys: list[float] = []
    for path in project.pcb.outline:
        # .eprj3 PCB coordinates are in mil; a POLY path is a flat list of
        # commands and coordinate pairs. Pair the numbers within each path.
        numbers = [float(value) for value in path if isinstance(value, (int, float))]
        for index in range(0, len(numbers) - 1, 2):
            xs.append(numbers[index] * 0.0254)
            ys.append(numbers[index + 1] * 0.0254)
    if not xs or not ys:
        return None
    return (max(xs) - min(xs), max(ys) - min(ys))


def _bom_check(project: Project, rows: list[dict[str, str]]) -> list[Finding]:
    findings: list[Finding] = []
    if not rows:
        return [Finding("CAM_BOM_EMPTY", SOLID, "BOM file has no data rows")]
    designator_key = next(
        (key for key in ("designator", "refdes", "ref", "reference", "位号") if key in rows[0]),
        None,
    )
    if designator_key is None:
        return [Finding("CAM_BOM_NO_DESIGNATOR", SOLID, "BOM has no designator column")]
    bom_parts: set[str] = set()
    bom_meta: dict[str, dict[str, str]] = {}
    for row in rows:
        parts = _designators(row.get(designator_key, ""))
        for part in parts:
            bom_parts.add(part)
            bom_meta[part] = row
    expected = {
        designator
        for designator, comp in project.schematic.components.items()
        if comp.footprint_uuid or comp.footprint_name
    }
    missing = sorted(expected - bom_parts)
    extra = sorted(bom_parts - expected)
    if missing:
        findings.append(
            Finding(
                "CAM_BOM_MISSING",
                SOLID,
                f"BOM is missing project designators: {', '.join(missing)}",
                {"missing": missing},
            )
        )
    if extra:
        findings.append(
            Finding(
                "CAM_BOM_EXTRA",
                SOLID,
                f"BOM has designators not in the project: {', '.join(extra)}",
                {"extra": extra},
            )
        )
    footprint_key = next(
        (key for key in ("footprint", "package", "封装") if key in rows[0]), None
    )
    value_key = next((key for key in ("value", "comment", "值") if key in rows[0]), None)
    value_mismatch: list[str] = []
    footprint_mismatch: list[str] = []
    for designator in sorted(expected & bom_parts):
        comp = project.schematic.components[designator]
        row = bom_meta.get(designator, {})
        if footprint_key and comp.footprint_name and row.get(footprint_key):
            if comp.footprint_name.strip().lower() != row[footprint_key].strip().lower():
                footprint_mismatch.append(designator)
        if value_key and comp.value and row.get(value_key):
            if comp.value.strip().lower() != row[value_key].strip().lower():
                value_mismatch.append(designator)
    if footprint_mismatch:
        findings.append(
            Finding(
                "CAM_BOM_FOOTPRINT_MISMATCH",
                INFO,
                f"BOM footprint differs from schematic: {', '.join(footprint_mismatch)}",
                {"designators": footprint_mismatch},
            )
        )
    if value_mismatch:
        findings.append(
            Finding(
                "CAM_BOM_VALUE_MISMATCH",
                INFO,
                f"BOM value differs from schematic: {', '.join(value_mismatch)}",
                {"designators": value_mismatch},
            )
        )
    return findings


def _cpl_check(project: Project, rows: list[dict[str, str]]) -> list[Finding]:
    findings: list[Finding] = []
    if not rows:
        return [Finding("CAM_CPL_EMPTY", SOLID, "CPL file has no data rows")]
    designator_key = next(
        (key for key in ("designator", "refdes", "ref", "reference", "位号") if key in rows[0]),
        None,
    )
    if designator_key is None:
        return [Finding("CAM_CPL_NO_DESIGNATOR", SOLID, "CPL has no designator column")]
    cpl_parts: set[str] = set()
    cpl_side: dict[str, str] = {}
    layer_key = next((key for key in ("layer", "side", "面") if key in rows[0]), None)
    for row in rows:
        for part in _designators(row.get(designator_key, "")):
            cpl_parts.add(part)
            if layer_key:
                cpl_side[part] = row.get(layer_key, "").strip().upper()
    expected = set(project.pcb.components)
    missing = sorted(expected - cpl_parts)
    extra = sorted(cpl_parts - expected)
    if extra:
        findings.append(
            Finding(
                "CAM_CPL_EXTRA",
                SOLID,
                f"CPL has designators not on the PCB: {', '.join(extra)}",
                {"extra": extra},
            )
        )
    if missing:
        findings.append(
            Finding(
                "CAM_CPL_MISSING",
                INFO,
                f"CPL omits PCB designators (could be through-hole/not placed): {', '.join(missing)}",
                {"missing": missing},
            )
        )
    side_mismatch: list[str] = []
    for designator in sorted(expected & cpl_parts):
        if not layer_key:
            break
        comp = project.pcb.components[designator]
        expected_side = "T" if comp.layer_id == 1 else "B"
        actual = cpl_side.get(designator, "")
        if actual and actual[0] not in (expected_side, "T" if expected_side == "T" else "B"):
            side_mismatch.append(designator)
    if side_mismatch:
        findings.append(
            Finding(
                "CAM_CPL_SIDE_MISMATCH",
                INFO,
                f"CPL layer differs from project placement: {', '.join(side_mismatch)}",
                {"designators": side_mismatch},
            )
        )
    return findings


def run_cam(
    project: Project,
    artifacts: str | Path,
    bom_path: str | Path | None = None,
    cpl_path: str | Path | None = None,
    manifest_path: str | Path | None = None,
) -> tuple[list[Finding], CamResult]:
    result = CamResult()
    artifact_path = Path(artifacts)
    if artifact_path.is_dir():
        for item in sorted(artifact_path.rglob("*")):
            if not item.is_file() or item.suffix.lower() != ".csv":
                continue
            lower = item.name.lower()
            if bom_path is None and "bom" in lower:
                bom_path = item
            if cpl_path is None and any(token in lower for token in ("cpl", "pick", "place")):
                cpl_path = item
    files, warnings = _read_artifacts(artifact_path)
    result.files = sorted(files)
    result.warnings.extend(warnings)
    if not files:
        return [Finding("CAM_NO_ARTIFACTS", SOLID, "no Gerber/drill/BOM/CPL files found")], result

    for name, data in files.items():
        if name.lower().endswith((".csv", ".xlsx", ".xls")):
            continue
        category = _classify(name, data)
        if category == "drill" or name.lower().endswith(".drl"):
            result.drills.append(parse_drill(name, data))
        elif category and category.startswith(("copper", "mask", "silk", "paste", "outline")):
            result.gerbers.append(parse_gerber(name, data, category))
        else:
            text = data[:200].decode("ascii", "ignore")
            if text.startswith(("G04", "G75", "%FS", "M48")) or "%TF" in text:
                result.gerbers.append(parse_gerber(name, data, None))

    copper = [g for g in result.gerbers if g.category and g.category.startswith("copper")]
    outline = next((g for g in result.gerbers if g.category == "outline"), None)
    expected_copper = len(project.pcb.copper_layer_ids) or 2
    findings: list[Finding] = []
    if len(copper) < expected_copper:
        findings.append(
            Finding(
                "CAM_COPPER_LAYER_MISSING",
                SOLID,
                f"expected {expected_copper} copper layer(s), found {len(copper)}",
                {"expected": expected_copper, "found": [g.name for g in copper]},
            )
        )
    if len(copper) > expected_copper:
        findings.append(
            Finding(
                "CAM_COPPER_LAYER_EXTRA",
                INFO,
                f"found {len(copper)} copper layer(s), project uses {expected_copper}",
                {"found": [g.name for g in copper]},
            )
        )
    if outline is None:
        findings.append(Finding("CAM_OUTLINE_MISSING", SOLID, "no board outline Gerber found"))
    if not result.drills:
        findings.append(Finding("CAM_DRILL_MISSING", SOLID, "no Excellon drill file found"))

    project_size = _project_bbox_mm(project)
    if outline is not None and outline.bbox is not None and project_size is not None:
        width = outline.width or 0
        height = outline.height or 0
        expected_w, expected_h = project_size
        if abs(width - expected_w) > OUTLINE_TOLERANCE_MM or abs(height - expected_h) > OUTLINE_TOLERANCE_MM:
            findings.append(
                Finding(
                    "CAM_OUTLINE_MISMATCH",
                    SOLID,
                    f"outline Gerber {width:.2f}×{height:.2f} mm != project {expected_w:.2f}×{expected_h:.2f} mm",
                    {
                        "gerber_mm": [width, height],
                        "project_mm": [expected_w, expected_h],
                        "file": outline.name,
                    },
                )
            )

    via_drills = [
        float(v.get("holeDiameter")) * 0.0254
        for v in project.pcb.vias
        if v.get("holeDiameter") not in (None, 0)
    ]
    drill_min = min((d.min_diameter_mm for d in result.drills if d.min_diameter_mm), default=None)
    if via_drills and drill_min is not None:
        project_min = min(via_drills)
        if abs(drill_min - project_min) > DRILL_TOLERANCE_MM:
            findings.append(
                Finding(
                    "CAM_DRILL_MIN_MISMATCH",
                    INFO,
                    f"drill minimum {drill_min:.3f} mm vs project via minimum {project_min:.3f} mm",
                    {"drill_mm": drill_min, "project_mm": project_min},
                )
            )
        else:
            findings.append(
                Finding(
                    "CAM_DRILL_MIN",
                    INFO,
                    f"drill minimum {drill_min:.3f} mm matches the smallest project via hole",
                    {"drill_mm": drill_min, "project_mm": project_min},
                )
            )
    hits = sum(d.hits for d in result.drills)
    if result.drills and project.pcb.vias:
        findings.append(
            Finding(
                "CAM_DRILL_COUNT",
                INFO,
                f"drill hits={hits}, project vias={len(project.pcb.vias)} (pads may add holes)",
                {"drill_hits": hits, "project_vias": len(project.pcb.vias)},
            )
        )

    if bom_path is not None:
        bom_rows = _read_table(Path(bom_path).read_bytes())
        result.bom_designators = {
            part
            for row in bom_rows
            for key in ("designator", "refdes", "ref", "reference", "位号")
            for part in _designators(row.get(key, ""))
        }
        findings.extend(_bom_check(project, bom_rows))
    if cpl_path is not None:
        cpl_rows = _read_table(Path(cpl_path).read_bytes())
        result.cpl_designators = {
            part
            for row in cpl_rows
            for key in ("designator", "refdes", "ref", "reference", "位号")
            for part in _designators(row.get(key, ""))
        }
        findings.extend(_cpl_check(project, cpl_rows))
    if manifest_path is not None:
        for issue in verify_manifest(manifest_path):
            findings.append(
                Finding(
                    "CAM_ARTIFACT_STALE",
                    SOLID,
                    f"artifact evidence mismatch: {issue}",
                    {"issue": issue},
                )
            )
    return findings, result