from pathlib import Path

from boardsentinel.project import load_project

FIXTURES = Path(__file__).parent / "fixtures"


def test_clean_blink_netlist():
    project = load_project(FIXTURES / "blink-clean")
    assert set(project.schematic.components) == {"J1", "R1", "D1"}
    assert project.schematic.components["R1"].pins["1"].net == "CTRL"
    assert project.schematic.components["R1"].pins["2"].net == "LED_A"
    assert project.schematic.components["D1"].pins["1"].net == "LED_A"
    assert project.schematic.components["D1"].pins["2"].net == "GND"
    assert project.pcb.pad_nets[("R1", "2")] == "LED_A"
    assert project.pcb.pad_nets[("J1", "2")] == "GND"
    assert project.pcb.components["D1"].footprint_name == "LED0603"


def test_split_variant_netlist():
    project = load_project(FIXTURES / "blink-net-split")
    assert project.schematic.components["R1"].pins["2"].net == "LED_A"
    assert project.schematic.components["D1"].pins["1"].net == "LED_B"


def test_drift_variant_pad_net():
    project = load_project(FIXTURES / "blink-padnet-drift")
    assert project.pcb.pad_nets[("R1", "2")] == "CTRL"