import json
from pathlib import Path

from boardsentinel.manifest import build_manifest, verify_manifest
from boardsentinel.project import load_project

FIXTURES = Path(__file__).parent / "fixtures"


def test_manifest_roundtrip_detects_changed_artifact(tmp_path):
    project = load_project(FIXTURES / "blink-clean")
    artifact = tmp_path / "gerber.zip"
    artifact.write_bytes(b"fake gerber export")
    manifest = build_manifest(project, [str(artifact)])
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert verify_manifest(manifest_path) == []

    artifact.write_bytes(b"stale gerber export")
    issues = verify_manifest(manifest_path)
    assert any("changed artifact" in issue for issue in issues)


def test_manifest_detects_changed_project_file(tmp_path):
    project = load_project(FIXTURES / "blink-clean")
    manifest = build_manifest(project)
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    target = project.root / "sch" / "Schematic1" / "P1.esch2"
    original = target.read_text(encoding="utf-8")
    try:
        target.write_text(original + "\n", encoding="utf-8")
        issues = verify_manifest(manifest_path)
        assert any("changed project file" in issue for issue in issues)
    finally:
        target.write_text(original, encoding="utf-8")