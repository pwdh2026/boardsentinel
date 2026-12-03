from pathlib import Path

from boardsentinel.audit import SOLID, run_audit
from boardsentinel.project import load_project

FIXTURES = Path(__file__).parent / "fixtures"


def _solid(findings):
    return [f for f in findings if f.severity == SOLID]


def test_clean_project_has_no_solid_findings():
    findings = run_audit(load_project(FIXTURES / "blink-clean"))
    assert _solid(findings) == []


def test_pad_net_drift_is_solid_mismatch():
    findings = _solid(run_audit(load_project(FIXTURES / "blink-padnet-drift")))
    codes = [f.code for f in findings]
    assert "PIN_NET_MISMATCH" in codes
    mismatch = next(f for f in findings if f.code == "PIN_NET_MISMATCH")
    assert mismatch.details["designator"] == "R1"
    assert mismatch.details["pin"] == "2"


def test_unrecoverable_schematic_netlist_never_blocks():
    project = load_project(FIXTURES / "blink-clean")
    for component in project.schematic.components.values():
        for pin in component.pins.values():
            pin.net = None
    findings = run_audit(project)
    assert _solid(findings) == []
    assert any(f.code == "SCH_NETLIST_UNAVAILABLE" for f in findings)


def test_split_project_has_mismatch_and_single_pin_advice():
    findings = run_audit(load_project(FIXTURES / "blink-net-split"))
    assert any(f.code == "PIN_NET_MISMATCH" and f.severity == SOLID for f in findings)
    assert any(f.code == "SINGLE_PIN_NET" for f in findings)

def _audit_with_nets(sch_net, pcb_net):
    project = load_project(FIXTURES / "blink-clean")
    project.schematic.components["R1"].pins["2"].net = sch_net
    project.pcb.pad_nets[("R1", "2")] = pcb_net
    return run_audit(project)


def test_ground_alias_is_informational():
    findings = _audit_with_nets("DGND", "GND")
    assert _solid(findings) == []
    assert any(f.code == "GROUND_NET_ALIAS" for f in findings)


def test_autonet_name_difference_is_informational():
    findings = _audit_with_nets("N$6", "$2N6")
    assert _solid(findings) == []
    assert any(f.code == "AUTONET_NAME_DIFF" for f in findings)


def test_real_mismatch_still_blocks():
    findings = _audit_with_nets("LED_A", "CTRL")
    assert any(f.code == "PIN_NET_MISMATCH" and f.severity == SOLID for f in findings)


def test_unsupported_semantics_are_reported():
    project = load_project(FIXTURES / "blink-clean")
    project.schematic.unsupported.add("bus")
    findings = run_audit(project)
    assert any(f.code == "UNSUPPORTED_SEMANTIC" and f.severity == "info" for f in findings)
