"""Semantic revision diff between two .eprj3 projects.

The diff answers the question a snapshot reviewer cannot answer:
"what changed since the last known-good revision, and which changes are risky?"
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .model import Component, Project

HIGH = "high"
MEDIUM = "medium"
LOW = "low"


@dataclass
class ComponentChange:
    designator: str
    change: str
    fields: dict[str, tuple[Any, Any]] = field(default_factory=dict)
    risk: str = MEDIUM

    def to_dict(self) -> dict[str, Any]:
        return {
            "designator": self.designator,
            "change": self.change,
            "fields": {k: list(v) for k, v in self.fields.items()},
            "risk": self.risk,
        }


@dataclass
class NetChange:
    name: str
    change: str
    risk: str
    base_endpoints: list[list[str]] = field(default_factory=list)
    head_endpoints: list[list[str]] = field(default_factory=list)
    related_nets: list[str] = field(default_factory=list)
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "change": self.change,
            "risk": self.risk,
            "base_endpoints": self.base_endpoints,
            "head_endpoints": self.head_endpoints,
            "related_nets": sorted(self.related_nets),
            "note": self.note,
        }


@dataclass
class PadNetChange:
    designator: str
    pad: str
    change: str
    base_net: str | None = None
    head_net: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "designator": self.designator,
            "pad": self.pad,
            "change": self.change,
            "base_net": self.base_net,
            "head_net": self.head_net,
        }


@dataclass
class BoardChange:
    aspect: str
    risk: str
    note: str

    def to_dict(self) -> dict[str, Any]:
        return {"aspect": self.aspect, "risk": self.risk, "note": self.note}


@dataclass
class DiffResult:
    base_name: str
    head_name: str
    base_root: str = ""
    head_root: str = ""
    components: list[ComponentChange] = field(default_factory=list)
    nets: list[NetChange] = field(default_factory=list)
    pads: list[PadNetChange] = field(default_factory=list)
    board: list[BoardChange] = field(default_factory=list)

    @property
    def high_risk(self) -> list[Any]:
        items: list[Any] = []
        items.extend(c for c in self.components if c.risk == HIGH)
        items.extend(n for n in self.nets if n.risk == HIGH)
        items.extend(p for p in self.pads if p.change == "PAD_NET_CHANGED")
        return items

    def to_dict(self) -> dict[str, Any]:
        return {
            "base": self.base_name,
            "head": self.head_name,
            "base_root": self.base_root,
            "head_root": self.head_root,
            "components": [c.to_dict() for c in self.components],
            "nets": [n.to_dict() for n in self.nets],
            "pads": [p.to_dict() for p in self.pads],
            "board": [b.to_dict() for b in self.board],
            "high_risk_count": len(self.high_risk),
        }


def _component_fields(comp: Component) -> dict[str, Any]:
    return {
        "device": comp.device_name or comp.device_uuid,
        "footprint": comp.footprint_name or comp.footprint_uuid,
        "value": comp.value,
        "pins": len(comp.pins),
    }


def _diff_components(base: Project, head: Project) -> list[ComponentChange]:
    changes: list[ComponentChange] = []
    base_comps = base.schematic.components
    head_comps = head.schematic.components
    for designator in sorted(set(base_comps) | set(head_comps)):
        old = base_comps.get(designator)
        new = head_comps.get(designator)
        if old is None and new is not None:
            changes.append(
                ComponentChange(
                    designator, "added", {"device": (None, new.device_name)}, MEDIUM
                )
            )
            continue
        if old is not None and new is None:
            changes.append(
                ComponentChange(
                    designator, "removed", {"device": (old.device_name, None)}, MEDIUM
                )
            )
            continue
        assert old is not None and new is not None
        old_fields = _component_fields(old)
        new_fields = _component_fields(new)
        delta = {
            key: (old_fields[key], new_fields[key])
            for key in old_fields
            if old_fields[key] != new_fields[key]
        }
        if not delta:
            continue
        if "device" in delta or "footprint" in delta:
            risk = HIGH
        elif "pins" in delta:
            risk = MEDIUM
        else:
            risk = MEDIUM
        changes.append(ComponentChange(designator, "modified", delta, risk))
    return changes


def _endpoint_key(endpoint: tuple[str, str]) -> list[str]:
    return [endpoint[0], endpoint[1]]


def _diff_nets(base: Project, head: Project) -> list[NetChange]:
    base_nets = {
        name: set(net.endpoints)
        for name, net in base.schematic.nets.items()
        if net.endpoints
    }
    head_nets = {
        name: set(net.endpoints)
        for name, net in head.schematic.nets.items()
        if net.endpoints
    }
    changes: list[NetChange] = []
    consumed_base: set[str] = set()
    consumed_head: set[str] = set()

    # splits: one base net's endpoints land on two or more head nets
    for name, endpoints in sorted(base_nets.items()):
        hits = {
            hname: (endpoints & hendpoints)
            for hname, hendpoints in head_nets.items()
            if endpoints & hendpoints
        }
        if len(hits) >= 2 and not any(endpoints <= hend for hend in head_nets.values()):
            changes.append(
                NetChange(
                    name=name,
                    change="NET_SPLIT",
                    risk=HIGH,
                    base_endpoints=[_endpoint_key(e) for e in sorted(endpoints)],
                    related_nets=sorted(hits),
                    note="the net's pins are now spread over multiple nets",
                )
            )
            consumed_base.add(name)
            consumed_head.update(hits)

    # merges: one head net contains pins from two or more base nets
    for hname, hendpoints in sorted(head_nets.items()):
        hits = {
            bname: (hendpoints & bendpoints)
            for bname, bendpoints in base_nets.items()
            if hendpoints & bendpoints
        }
        if len(hits) >= 2:
            if any(c.change == "NET_MERGE" and c.name == hname for c in changes):
                continue
            changes.append(
                NetChange(
                    name=hname,
                    change="NET_MERGE",
                    risk=HIGH,
                    head_endpoints=[_endpoint_key(e) for e in sorted(hendpoints)],
                    related_nets=sorted(hits),
                    note="pins from multiple old nets now share one net",
                )
            )
            consumed_head.add(hname)
            consumed_base.update(hits)

    # renames: identical endpoint sets, different name
    for bname, bendpoints in sorted(base_nets.items()):
        if bname in consumed_base:
            continue
        for hname, hendpoints in sorted(head_nets.items()):
            if hname in consumed_head or hname == bname:
                continue
            if bendpoints == hendpoints:
                changes.append(
                    NetChange(
                        name=bname,
                        change="NET_RENAMED",
                        risk=LOW,
                        base_endpoints=[_endpoint_key(e) for e in sorted(bendpoints)],
                        related_nets=[hname],
                        note=f"renamed to {hname}",
                    )
                )
                consumed_base.add(bname)
                consumed_head.add(hname)
                break

    for bname, bendpoints in sorted(base_nets.items()):
        if bname in consumed_base:
            continue
        if bname not in head_nets:
            changes.append(
                NetChange(
                    bname,
                    "NET_REMOVED",
                    MEDIUM,
                    base_endpoints=[_endpoint_key(e) for e in sorted(bendpoints)],
                )
            )
            continue
        if head_nets[bname] != bendpoints:
            changes.append(
                NetChange(
                    bname,
                    "NET_ENDPOINTS_CHANGED",
                    MEDIUM,
                    base_endpoints=[_endpoint_key(e) for e in sorted(bendpoints)],
                    head_endpoints=[_endpoint_key(e) for e in sorted(head_nets[bname])],
                )
            )
    for hname, hendpoints in sorted(head_nets.items()):
        if hname in consumed_head:
            continue
        if hname not in base_nets:
            changes.append(
                NetChange(
                    hname,
                    "NET_ADDED",
                    MEDIUM,
                    head_endpoints=[_endpoint_key(e) for e in sorted(hendpoints)],
                )
            )
    return changes


def _diff_pads(base: Project, head: Project) -> list[PadNetChange]:
    changes: list[PadNetChange] = []
    keys = set(base.pcb.pad_nets) | set(head.pcb.pad_nets)
    for designator, pad in sorted(keys):
        old = base.pcb.pad_nets.get((designator, pad))
        new = head.pcb.pad_nets.get((designator, pad))
        if old == new:
            continue
        if old is None:
            change = "PAD_ADDED"
        elif new is None:
            change = "PAD_REMOVED"
        else:
            change = "PAD_NET_CHANGED"
        changes.append(PadNetChange(designator, pad, change, old, new))
    return changes


def _outline_key(project: Project) -> list[list[Any]]:
    return [list(path) for path in project.pcb.outline]


def _stackup_key(project: Project) -> list[tuple]:
    out = []
    for layer in project.pcb.stackup:
        out.append(
            (
                layer.get("material"),
                layer.get("thickness"),
                layer.get("permittivity"),
                layer.get("lossTangent"),
            )
        )
    return out


def _diff_board(base: Project, head: Project) -> list[BoardChange]:
    changes: list[BoardChange] = []
    if _outline_key(base) != _outline_key(head):
        changes.append(BoardChange("BOARD_OUTLINE_CHANGED", MEDIUM, "board outline geometry changed"))
    if _stackup_key(base) != _stackup_key(head):
        changes.append(BoardChange("STACKUP_CHANGED", MEDIUM, "layer stackup changed"))
    base_layers = len(base.pcb.stackup)
    head_layers = len(head.pcb.stackup)
    if base_layers and head_layers and base_layers != head_layers:
        changes.append(
            BoardChange(
                "LAYER_COUNT_CHANGED",
                HIGH,
                f"stackup layers {base_layers} -> {head_layers}",
            )
        )
    return changes


def run_diff(base: Project, head: Project) -> DiffResult:
    return DiffResult(
        base_name=base.name,
        head_name=head.name,
        base_root=str(base.root),
        head_root=str(head.root),
        components=_diff_components(base, head),
        nets=_diff_nets(base, head),
        pads=_diff_pads(base, head),
        board=_diff_board(base, head),
    )