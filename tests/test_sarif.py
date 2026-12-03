import json
from pathlib import Path

from boardsentinel.gate import run_gate
from boardsentinel.project import load_project
from boardsentinel.sarif import to_sarif, write_sarif

FIXTURES = Path(__file__).parent / "fixtures"


def test_split_sarif_marks_blocking_as_error():
    project = load_project(FIXTURES / "blink-net-split")
    result = run_gate(project, base=load_project(FIXTURES / "blink-clean"))
    sarif = to_sarif(result, project)
    assert sarif["version"] == "2.1.0"
    results = sarif["runs"][0]["results"]
    errors = {r["ruleId"] for r in results if r["level"] == "error"}
    assert errors == {"PIN_NET_MISMATCH", "NET_SPLIT"}
    rules = {r["id"] for r in sarif["runs"][0]["tool"]["driver"]["rules"]}
    assert errors <= rules


def test_clean_sarif_has_no_results(tmp_path):
    project = load_project(FIXTURES / "blink-clean")
    result = run_gate(project)
    sarif = to_sarif(result, project)
    assert sarif["runs"][0]["results"] == []
    target = tmp_path / "out.sarif"
    write_sarif(target, result, project)
    loaded = json.loads(target.read_text(encoding="utf-8"))
    assert loaded["runs"][0]["tool"]["driver"]["name"] == "BoardSentinel"