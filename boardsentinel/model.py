"""Canonical in-memory model shared by the checks, diff and report layers."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class PinDef:
    number: str
    name: str
    x: float
    y: float


@dataclass
class SymbolDef:
    uuid: str
    name: str
    symbol_type: int | None
    # partId -> {pin id -> pin definition}
    parts: dict[str, dict[str, PinDef]] = field(default_factory=dict)

    def pins_for(self, part_id: str | None) -> dict[str, PinDef]:
        if part_id is not None and part_id in self.parts:
            return self.parts[part_id]
        if not part_id and len(self.parts) == 1:
            return next(iter(self.parts.values()))
        # Fall back to the union of all parts; multi-part designators without a
        # part selector are unusual but should not crash the parser.
        merged: dict[str, PinDef] = {}
        for pins in self.parts.values():
            merged.update(pins)
        return merged


@dataclass
class PinNet:
    number: str
    name: str
    net: str | None


@dataclass
class Component:
    designator: str
    page: str
    device_name: str | None = None
    device_uuid: str | None = None
    footprint_name: str | None = None
    footprint_uuid: str | None = None
    value: str | None = None
    attributes: dict[str, str] = field(default_factory=dict)
    pins: dict[str, PinNet] = field(default_factory=dict)
    x: float = 0.0
    y: float = 0.0
    rotation: float = 0.0
    mirror: bool = False

    @property
    def is_bom_part(self) -> bool:
        return bool(self.designator)


@dataclass
class Net:
    name: str
    endpoints: set[tuple[str, str]] = field(default_factory=set)
    single_pin: bool = False


@dataclass
class Schematic:
    components: dict[str, Component] = field(default_factory=dict)
    nets: dict[str, Net] = field(default_factory=dict)
    net_flags: list[dict[str, str]] = field(default_factory=list)
    unsupported: set[str] = field(default_factory=set)
    warnings: list[str] = field(default_factory=list)


@dataclass
class PcbComponent:
    designator: str
    device_name: str | None = None
    device_uuid: str | None = None
    footprint_name: str | None = None
    footprint_uuid: str | None = None
    x: float = 0.0
    y: float = 0.0
    angle: float = 0.0
    layer_id: int = 1


@dataclass
class Pcb:
    components: dict[str, PcbComponent] = field(default_factory=dict)
    pad_nets: dict[tuple[str, str], str] = field(default_factory=dict)
    nets: set[str] = field(default_factory=set)
    outline: list[list[float]] = field(default_factory=list)
    stackup: list[dict] = field(default_factory=list)
    vias: list[dict] = field(default_factory=list)
    copper_layer_ids: set[int] = field(default_factory=set)
    warnings: list[str] = field(default_factory=list)


@dataclass
class Project:
    root: Path
    name: str
    index_file: Path | None
    schematic: Schematic
    pcb: Pcb
    files: dict[str, str] = field(default_factory=dict)  # relative path -> sha256
    warnings: list[str] = field(default_factory=list)
    index_data: dict = field(default_factory=dict)

    @property
    def has_pcb(self) -> bool:
        return bool(self.pcb.components or self.pcb.pad_nets)

    @property
    def designators(self) -> set[str]:
        return set(self.schematic.components) | set(self.pcb.components)

    def component_netmap(self, designator: str) -> dict[str, str | None]:
        comp = self.schematic.components.get(designator)
        if comp is None:
            return {}
        return {num: pin.net for num, pin in comp.pins.items()}

    def pcb_padmap(self, designator: str) -> dict[str, str]:
        return {
            pad: net
            for (des, pad), net in self.pcb.pad_nets.items()
            if des == designator
        }