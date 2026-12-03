import json
from pathlib import Path

from boardsentinel.cam import run_cam
from boardsentinel.log import parse_file
from boardsentinel.project import load_project

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_file_tolerates_malformed_lines(tmp_path):
    source = tmp_path / "broken.esch2"
    source.write_text(
        '{"type":"DOCHEAD"}||{"docType":"SCH_PAGE","uuid":"x"}|\n'
        "this is not json\n"
        '{"type":"COMPONENT","id":"a"}||{broken}|\n'
        '{"type":"COMPONENT","id":"b","ticket":1}||{"partId":"p"}|\n',
        encoding="utf-8",
    )
    parsed = parse_file(source)
    assert parsed.documents
    assert parsed.warnings
    assert any(doc.doc_type == "SCH_PAGE" for doc in parsed.documents)


def test_cam_empty_directory_blocks(tmp_path):
    project = load_project(FIXTURES / "blink-clean")
    findings, _ = run_cam(project, tmp_path)
    assert any(f.code == "CAM_NO_ARTIFACTS" and f.severity == "solid" for f in findings)


def test_cam_unknown_files_do_not_crash(tmp_path):
    project = load_project(FIXTURES / "blink-clean")
    (tmp_path / "notes.txt").write_text("not a gerber", encoding="utf-8")
    (tmp_path / "data.json").write_text("{}", encoding="utf-8")
    findings, result = run_cam(project, tmp_path)
    assert result.files == ["data.json", "notes.txt"]
    assert any(f.code == "CAM_OUTLINE_MISSING" for f in findings)

def test_zip_path_traversal_is_ignored(tmp_path):
    import zipfile

    project = load_project(FIXTURES / "blink-clean")
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("../evil.txt", "x")
        zf.writestr("good.txt", "x")
    findings, result = run_cam(project, archive)
    assert "good.txt" in result.files
    assert all(".." not in name for name in result.files)
    assert any("unsafe zip entry" in warning for warning in result.warnings)
