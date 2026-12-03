import io
import zipfile
from pathlib import Path

from boardsentinel.cam import run_cam
from boardsentinel.gate import run_gate
from boardsentinel.project import load_project

FIXTURES = Path(__file__).parent / "fixtures"
EXPORTS = FIXTURES / "blink-exports"
PROJECT = FIXTURES / "blink-clean"


def _rewrite_zip(tmp_path: Path, skip=(), replacements=None) -> Path:
    target = tmp_path / "gerber.zip"
    with zipfile.ZipFile(EXPORTS / "blink_GERBER.zip") as source, zipfile.ZipFile(
        target, "w"
    ) as dest:
        for name in source.namelist():
            if any(token in name for token in skip):
                continue
            data = source.read(name)
            if replacements and name in replacements:
                data = replacements[name]
            dest.writestr(name, data)
    return target


def test_clean_exports_have_no_solid_findings():
    findings, result = run_cam(load_project(PROJECT), EXPORTS)
    assert [f for f in findings if f.severity == "solid"] == []
    assert any(g.category == "outline" for g in result.gerbers)
    assert any(d.name.endswith(".DRL") for d in result.drills)


def test_missing_drill_blocks(tmp_path):
    artifacts = _rewrite_zip(tmp_path, skip=(".DRL",))
    findings, _ = run_cam(load_project(PROJECT), artifacts)
    assert any(f.code == "CAM_DRILL_MISSING" and f.severity == "solid" for f in findings)

    result = run_gate(load_project(PROJECT), artifacts=str(artifacts))
    assert not result.passed
    assert any(f.code == "CAM_DRILL_MISSING" for f in result.blocking)


def test_missing_outline_blocks(tmp_path):
    artifacts = _rewrite_zip(tmp_path, skip=("BoardOutline",))
    findings, _ = run_cam(load_project(PROJECT), artifacts)
    assert any(f.code == "CAM_OUTLINE_MISSING" and f.severity == "solid" for f in findings)


def test_outline_mismatch_blocks(tmp_path):
    fake_outline = (
        "%FSLAX45Y45*%\n%MOMM*%\n%ADD10C,0.254*%\n"
        "G01X0Y0D02*\nG01X1000000Y0D01*\nG01X1000000Y500000D01*\n"
        "G01X0Y500000D01*\nG01X0Y0D01*\nM02*\n"
    ).encode("utf-8")
    artifacts = _rewrite_zip(
        tmp_path, replacements={"Gerber_BoardOutlineLayer.GKO": fake_outline}
    )
    findings, _ = run_cam(load_project(PROJECT), artifacts)
    assert any(f.code == "CAM_OUTLINE_MISMATCH" and f.severity == "solid" for f in findings)


def test_bom_missing_designator_blocks(tmp_path):
    bom = tmp_path / "bom.csv"
    bom.write_text(
        "No.\tQuantity\tDesignator\tFootprint\tValue\tDevice\n"
        "1\t1\tJ1\tHDR_2P\t\t\n"
        "2\t1\tR1\tR0603\t\t\n",
        encoding="utf-16",
    )
    findings, _ = run_cam(load_project(PROJECT), EXPORTS, bom_path=bom)
    assert any(f.code == "CAM_BOM_MISSING" and f.severity == "solid" for f in findings)

def test_manifest_stale_artifacts_block(tmp_path):
    from boardsentinel.manifest import build_manifest, verify_manifest

    exports = tmp_path / "exports"
    import shutil

    shutil.copytree(EXPORTS, exports)
    project = load_project(PROJECT)
    artifact_files = [
        exports / "blink_GERBER.zip",
        exports / "blink_BOM.csv",
        exports / "blink_CPL.csv",
    ]
    manifest = build_manifest(project, [str(path) for path in artifact_files])
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(__import__("json").dumps(manifest), encoding="utf-8")
    assert verify_manifest(manifest_path) == []

    # Change the copied BOM after the manifest was created.
    bom = exports / "blink_BOM.csv"
    bom.write_text(
        "No.\tQuantity\tDesignator\tFootprint\tValue\tDevice\n"
        "1\t1\tJ1\tHDR_2P\t\t\n",
        encoding="utf-16",
    )
    findings, _ = run_cam(
        project, exports, manifest_path=manifest_path
    )
    assert any(
        f.code == "CAM_ARTIFACT_STALE" and f.severity == "solid" for f in findings
    )
