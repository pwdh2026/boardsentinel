from pathlib import Path

from boardsentinel.gate import run_gate
from boardsentinel.htmlreport import render_html, write_html
from boardsentinel.project import load_project

FIXTURES = Path(__file__).parent / "fixtures"


def test_html_report_contains_blocking_and_diff():
    project = load_project(FIXTURES / "blink-net-split")
    result = run_gate(project, base=load_project(FIXTURES / "blink-clean"))
    page = render_html(project, result)
    assert page.startswith("<!doctype html>")
    assert "BLOCK" in page
    assert "PIN_NET_MISMATCH" in page
    assert "NET_SPLIT" in page
    assert "D1" in page


def test_write_html(tmp_path):
    project = load_project(FIXTURES / "blink-clean")
    result = run_gate(project)
    target = tmp_path / "report.html"
    write_html(target, project, result)
    assert "PASS" in target.read_text(encoding="utf-8")