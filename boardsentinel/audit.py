"""Deterministic cross-checks between schematic, PCB and BOM-level data.

Every finding carries a trust level:
  - solid:  mechanically derived, safe to block a release on
  - info:   useful signal, but may be intentional; never blocks by default
  - advice: style / hygiene suggestion

The gate decides which codes may veto. Checks themselves never file a finding
they cannot justify from the project data.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .model import Project

Severity = str
SOLID = "solid"
INFO = "info"
ADVICE = "advice"

UNCONNECTED = {"", "NC", "DNC", "N/C", "NO_CONNECT"}
SUPPLY_PREFIXES = ("VCC", "VDD", "+", "GND", "VSS", "VBUS", "VBAT", "3V3", "5V", "12V")
AUTO_NET_RE = re.compile(r"^(?:N\$\d+|\$[0-9]?N\d+|\$N\d+)$", re.IGNORECASE)
GROUND_NAMES = {
    "GND", "AGND", "DGND", "PGND", "SGND", "GNDA", "GNDD",
    "VSS", "0V", "EARTH", "CHASSIS", "GNDPWR",
}


def _is_auto_net(name: str | None) -> bool:
    return bool(name and AUTO_NET_RE.match(name.strip()))


def _canon_net(name: str | None, aliases: dict[str, str] | None) -> str:
    current = _norm_net(name)
    mapping = aliases or {}
    seen: set[str] = set()
    while current in mapping and current not in seen:
        seen.add(current)
        current = _norm_net(mapping[current])
    return current


def _is_ground_like(name: str | None) -> bool:
    if not name:
        return False
    upper = name.strip().upper()
    if upper in GROUND_NAMES:
        return True
    return upper.startswith("GND") or upper.startswith("VSS") or upper.endswith("GND")


@dataclass
class Finding:
    code: str
    severity: Severity
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "details": self.details,
        }


def _norm_net(net: str | None) -> str:
    if net is None:
        return ""
    return str(net).strip()


def _is_connected(net: str | None) -> bool:
    return _norm_net(net).upper() not in UNCONNECTED


def run_audit(
    project: Project, net_aliases: dict[str, str] | None = None
) -> list[Finding]:
    findings: list[Finding] = []
    sch = project.schematic
    pcb = project.pcb

    # --- component presence -------------------------------------------------
    sch_designators = set(sch.components)
    pcb_designators = set(pcb.components)
    for designator in sorted(sch_designators - pcb_designators):
        comp = sch.components[designator]
        if comp.footprint_uuid or comp.footprint_name:
            findings.append(
                Finding(
                    "COMPONENT_MISSING_IN_PCB",
                    SOLID,
                    f"{designator} has a footprint in the schematic but is missing on the PCB",
                    {"designator": designator, "footprint": comp.footprint_name},
                )
            )
        else:
            findings.append(
                Finding(
                    "NO_FOOTPRINT",
                    INFO,
                    f"{designator} has no footprint; it is expected to be schematic-only",
                    {"designator": designator},
                )
            )
    for designator in sorted(pcb_designators - sch_designators):
        findings.append(
            Finding(
                "COMPONENT_MISSING_IN_SCH",
                SOLID,
                f"{designator} exists on the PCB but not in the schematic",
                {"designator": designator},
            )
        )

    # --- pin / pad net parity ----------------------------------------------
    connected_pins = sum(
        1
        for component in sch.components.values()
        for pin in component.pins.values()
        if _is_connected(pin.net)
    )
    if connected_pins == 0:
        findings.append(
            Finding(
                "SCH_NETLIST_UNAVAILABLE",
                INFO,
                "no pin-to-net assignments were recovered from the schematic; "
                "schematic-to-PCB parity was not evaluated (this is a limitation, not a pass)",
                {"pcb_pad_nets": len(pcb.pad_nets)},
            )
        )
    else:
        for designator in sorted(sch_designators & pcb_designators):
            sch_pins = project.component_netmap(designator)
            pad_nets = project.pcb_padmap(designator)
            has_sch_nets = any(_is_connected(net) for net in sch_pins.values())
            if not has_sch_nets:
                if pad_nets:
                    findings.append(
                        Finding(
                            "COMPONENT_NETLIST_EMPTY",
                            INFO,
                            f"{designator}: no schematic pin is connected; its PCB pad nets "
                            "were not compared",
                            {"designator": designator},
                        )
                    )
                continue
            for number, sch_net in sorted(sch_pins.items()):
                if number not in pad_nets:
                    if _is_connected(sch_net):
                        findings.append(
                            Finding(
                                "PIN_MISSING_ON_PCB",
                                INFO,
                                f"{designator}.{number} is connected in the schematic "
                                f"({sch_net}) but has no PCB pad net",
                                {"designator": designator, "pin": number, "schematic_net": sch_net},
                            )
                        )
                    continue
                pcb_net = pad_nets[number]
                if not _is_connected(sch_net):
                    findings.append(
                        Finding(
                            "PCB_PAD_NET_WITHOUT_SCH_NET",
                            INFO,
                            f"{designator}.{number}: PCB pad is on {pcb_net!r} but the "
                            "schematic pin has no recovered net",
                            {"designator": designator, "pin": number, "pcb_net": pcb_net},
                        )
                    )
                    continue
                if _canon_net(sch_net, net_aliases) != _canon_net(pcb_net, net_aliases):
                    details = {
                        "designator": designator,
                        "pin": number,
                        "schematic_net": sch_net,
                        "pcb_net": pcb_net,
                    }
                    if _is_auto_net(sch_net) or _is_auto_net(pcb_net):
                        findings.append(
                            Finding(
                                "AUTONET_NAME_DIFF",
                                INFO,
                                f"{designator}.{number}: auto-generated net names differ "
                                f"({sch_net!r} vs {pcb_net!r}); not treated as a disconnect",
                                details,
                            )
                        )
                    elif _is_ground_like(sch_net) and _is_ground_like(pcb_net):
                        findings.append(
                            Finding(
                                "GROUND_NET_ALIAS",
                                INFO,
                                f"{designator}.{number}: ground aliases {sch_net!r} vs {pcb_net!r}; "
                                "verify the intended net-tie/pour strategy",
                                details,
                            )
                        )
                    else:
                        findings.append(
                            Finding(
                                "PIN_NET_MISMATCH",
                                SOLID,
                                f"{designator}.{number}: schematic net {sch_net!r} != PCB pad net {pcb_net!r}",
                                details,
                            )
                        )
                elif _norm_net(sch_net) != _norm_net(pcb_net):
                    findings.append(
                        Finding(
                            "NET_ALIAS_APPLIED",
                            INFO,
                            f"{designator}.{number}: {sch_net!r} and {pcb_net!r} are treated as aliases",
                            {
                                "designator": designator,
                                "pin": number,
                                "schematic_net": sch_net,
                                "pcb_net": pcb_net,
                            },
                        )
                    )
            for pad, net in sorted(pad_nets.items()):
                if pad not in sch_pins:
                    findings.append(
                        Finding(
                            "PAD_WITHOUT_SCH_PIN",
                            INFO,
                            f"{designator} pad {pad} exists on the PCB but has no matching schematic pin",
                            {"designator": designator, "pad": pad, "pcb_net": net},
                        )
                    )
                if not _is_connected(net):
                    findings.append(
                        Finding(
                            "PAD_WITHOUT_NET",
                            INFO,
                            f"{designator} pad {pad} has no net on the PCB",
                            {"designator": designator, "pad": pad},
                        )
                    )

    # --- shorts and dangling pins ------------------------------------------
    for designator, comp in sorted(sch.components.items()):
        for number, pin in sorted(comp.pins.items()):
            if pin.net and pin.net.startswith("__SHORT__"):
                findings.append(
                    Finding(
                        "PIN_SHORT",
                        SOLID,
                        f"{designator}.{number} touches wires of different nets: {pin.net}",
                        {"designator": designator, "pin": number, "nets": pin.net},
                    )
                )
            elif pin.net is None:
                pin_name = (pin.name or "").strip().upper()
                if pin_name not in UNCONNECTED and number.strip().upper() not in UNCONNECTED:
                    findings.append(
                        Finding(
                            "UNCONNECTED_PIN",
                            INFO,
                            f"{designator}.{number} ({pin.name}) is not connected",
                            {"designator": designator, "pin": number, "name": pin.name},
                        )
                    )

    for semantic in sorted(sch.unsupported):
        findings.append(
            Finding(
                "UNSUPPORTED_SEMANTIC",
                INFO,
                f"{semantic} semantics are not fully expanded; affected connections may be under-reported",
                {"semantic": semantic},
            )
        )

    # --- net-level hygiene --------------------------------------------------
    for name, net in sorted(sch.nets.items()):
        if len(net.endpoints) == 1:
            findings.append(
                Finding(
                    "SINGLE_PIN_NET",
                    ADVICE,
                    f"net {name!r} has a single pin",
                    {"net": name, "endpoints": sorted(net.endpoints)},
                )
            )
        if not net.endpoints and name:
            findings.append(
                Finding(
                    "NET_WITHOUT_PINS",
                    INFO,
                    f"net {name!r} is declared but has no pins",
                    {"net": name},
                )
            )
        upper = name.upper()
        if upper.startswith(SUPPLY_PREFIXES) and net.endpoints:
            has_flag = any(
                (flag.get("net") or "").upper() == upper for flag in sch.net_flags
            )
            if not has_flag:
                findings.append(
                    Finding(
                        "SUPPLY_WITHOUT_FLAG",
                        INFO,
                        f"supply-looking net {name!r} has no power flag",
                        {"net": name},
                    )
                )

    return findings


def summarize(findings: list[Finding]) -> dict[str, int]:
    summary = {SOLID: 0, INFO: 0, ADVICE: 0}
    for finding in findings:
        summary[finding.severity] = summary.get(finding.severity, 0) + 1
    return summary