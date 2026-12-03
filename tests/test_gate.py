from pathlib import Path

from boardsentinel.gate import GateConfig, run_gate
from boardsentinel.project import load_project

FIXTURES = Path(__file__).parent / "fixtures"


def test_clean_gate_passes():
    result = run_gate(load_project(FIXTURES / "blink-clean"))
    assert result.passed
    assert result.blocking == []


def test_split_gate_blocks_and_names_codes():
    result = run_gate(
        load_project(FIXTURES / "blink-net-split"),
        base=load_project(FIXTURES / "blink-clean"),
    )
    assert not result.passed
    codes = {f.code for f in result.blocking}
    assert "NET_SPLIT" in codes
    assert "PIN_NET_MISMATCH" in codes


def test_require_diff_policy_blocks_snapshot_only():
    config = GateConfig(require_diff=True)
    result = run_gate(load_project(FIXTURES / "blink-clean"), config=config)
    assert not result.passed
    assert any(f.code == "DIFF_REQUIRED" for f in result.blocking)