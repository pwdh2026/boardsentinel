from pathlib import Path

from boardsentinel.diff import HIGH, run_diff
from boardsentinel.project import load_project

FIXTURES = Path(__file__).parent / "fixtures"


def test_clean_to_clean_has_no_diff():
    base = load_project(FIXTURES / "blink-clean")
    head = load_project(FIXTURES / "blink-clean")
    diff = run_diff(base, head)
    assert diff.components == []
    assert diff.nets == []
    assert diff.pads == []
    assert diff.board == []


def test_net_split_is_high_risk():
    diff = run_diff(
        load_project(FIXTURES / "blink-clean"),
        load_project(FIXTURES / "blink-net-split"),
    )
    splits = [n for n in diff.nets if n.change == "NET_SPLIT"]
    assert splits and splits[0].risk == HIGH
    assert splits[0].name == "LED_A"
    assert "LED_B" in splits[0].related_nets


def test_pad_net_change_is_reported():
    diff = run_diff(
        load_project(FIXTURES / "blink-clean"),
        load_project(FIXTURES / "blink-padnet-drift"),
    )
    changed = [p for p in diff.pads if p.change == "PAD_NET_CHANGED"]
    assert any(p.designator == "R1" and p.pad == "2" for p in changed)