"""Schematic parsing: symbols, components, wires and pin-to-net recovery.

Net recovery follows the same contract as the official EasyEDA Pro tooling:

- a pin connects to a wire only when a wire endpoint lands on the pin tip;
- a wire group names its segments through a ``NET`` attribute;
- power/port symbols name nets through ``Global Net Name`` (and legacy ``Name``);
- net labels are ``_NETLABEL_`` attributes sitting on a wire;
- groups with several unnamed pins get auto names (``N$1``...), which are
  unstable across tools and are treated as unverifiable by the audit layer.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, Iterable

from .log import Document, ParsedFile
from .model import Component, Net, PinDef, PinNet, Schematic, SymbolDef

NET_FLAG_TYPES = {18, 19}
NON_ELECTRICAL_TYPES = {20, 21}
SHORT_SYMBOL_TYPE = 22
COORD_TOL = 1e-3


def _norm_key(key: Any) -> str:
    return str(key or "").strip().lower().replace(" ", "").replace("_", "")


def _attrs_by_parent(doc: Document) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for rec in doc.by_type("ATTR"):
        body = rec.body
        if not isinstance(body, dict) or body.get("parentId") is None:
            continue
        key = body.get("key")
        if key is None:
            continue
        value = body.get("value")
        out.setdefault(str(body["parentId"]), {})[str(key)] = (
            "" if value is None else str(value)
        )
    return out


def _doc_meta(doc: Document) -> dict[str, Any]:
    rec = doc.first("META")
    return rec.body if rec is not None and isinstance(rec.body, dict) else {}


def _doc_name(doc: Document) -> str:
    meta = _doc_meta(doc)
    return str(meta.get("name") or meta.get("title") or "")


def _symbol_type(doc: Document) -> int | None:
    meta = _doc_meta(doc)
    value = meta.get("docType", meta.get("type"))
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def build_symbols(files: Iterable[ParsedFile], warnings: list[str]) -> dict[str, SymbolDef]:
    symbols: dict[str, SymbolDef] = {}
    for parsed in files:
        for doc in parsed.docs_of("SYMBOL"):
            symbol = SymbolDef(
                uuid=doc.uuid,
                name=_doc_name(doc),
                symbol_type=_symbol_type(doc),
            )
            attrs_by_parent = _attrs_by_parent(doc)
            for rec in doc.by_type("PIN"):
                if not isinstance(rec.body, dict) or rec.id is None:
                    continue
                part_id = str(rec.body.get("partId") or "")
                attrs = attrs_by_parent.get(rec.id, {})
                number = None
                name = ""
                for key, value in attrs.items():
                    nk = _norm_key(key)
                    if nk in ("pinnumber", "number"):
                        number = value
                    elif nk in ("pinname", "name"):
                        name = value
                if number is None:
                    warnings.append(f"{doc.uuid}: pin {rec.id} has no number; skipped")
                    continue
                pin = PinDef(
                    number=str(number),
                    name=name,
                    x=float(rec.body.get("x", 0.0) or 0.0),
                    y=float(rec.body.get("y", 0.0) or 0.0),
                )
                symbol.parts.setdefault(part_id, {})[rec.id] = pin
            if not symbol.parts and doc.by_type("PIN"):
                warnings.append(f"{doc.uuid}: symbol has pins but none could be resolved")
            symbols[doc.uuid] = symbol
    return symbols


@dataclass
class WireGroup:
    net: str | None
    segments: list[tuple[float, float, float, float]]


@dataclass
class Terminal:
    designator: str
    number: str
    x: float
    y: float
    hint: str | None
    page: str


def _transform(
    x: float, y: float, rotation: float, mirror: bool, ox: float, oy: float
) -> tuple[float, float]:
    rad = math.radians(rotation)
    ca, sa = math.cos(rad), math.sin(rad)
    xr = x * ca - y * sa
    yr = x * sa + y * ca
    if mirror:
        xr = -xr
    return ox + xr, oy + yr


def _round_point(x: float, y: float) -> tuple[float, float]:
    return round(x, 3), round(y, 3)


def _point_on_segment(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float, tol: float = COORD_TOL
) -> bool:
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < tol:
        return math.hypot(px - x1, py - y1) <= tol
    distance = abs((px - x1) * dy - (py - y1) * dx) / length
    if distance > tol:
        return False
    dot = (px - x1) * dx + (py - y1) * dy
    return -tol <= dot <= length * length + tol


def _load_wires(doc: Document) -> list[WireGroup]:
    wires: dict[str, WireGroup] = {}
    for rec in doc.by_type("WIRE"):
        if rec.id is None:
            continue
        wires[rec.id] = WireGroup(net=None, segments=[])
    for rec in doc.by_type("ATTR"):
        body = rec.body
        if not isinstance(body, dict) or body.get("key") != "NET":
            continue
        wire = wires.get(str(body.get("parentId") or ""))
        if wire is None:
            continue
        value = body.get("value")
        if value:
            wire.net = str(value)
    for rec in doc.by_type("LINE"):
        body = rec.body
        if not isinstance(body, dict):
            continue
        group = wires.get(str(body.get("lineGroup") or ""))
        if group is None:
            continue
        try:
            group.segments.append(
                (
                    float(body.get("startX", 0.0) or 0.0),
                    float(body.get("startY", 0.0) or 0.0),
                    float(body.get("endX", 0.0) or 0.0),
                    float(body.get("endY", 0.0) or 0.0),
                )
            )
        except (TypeError, ValueError):
            continue
    return list(wires.values())


def _net_labels(doc: Document) -> list[tuple[float, float, str]]:
    labels: list[tuple[float, float, str]] = []
    for rec in doc.by_type("ATTR"):
        body = rec.body
        if not isinstance(body, dict) or body.get("key") != "_NETLABEL_":
            continue
        net = body.get("value")
        x, y = body.get("x"), body.get("y")
        if not net or x is None or y is None:
            continue
        try:
            labels.append((float(x), float(y), str(net)))
        except (TypeError, ValueError):
            continue
    for rec in doc.by_type("NETLABEL"):
        body = rec.body
        if not isinstance(body, dict):
            continue
        net = body.get("net") or body.get("netName") or body.get("name")
        x = body.get("x", body.get("positionX"))
        y = body.get("y", body.get("positionY"))
        if net is None or x is None or y is None:
            continue
        try:
            labels.append((float(x), float(y), str(net)))
        except (TypeError, ValueError):
            continue
    return labels


class _UnionFind:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))

    def find(self, item: int) -> int:
        parent = self.parent
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(self, left: int, right: int) -> None:
        root_left, root_right = self.find(left), self.find(right)
        if root_left != root_right:
            self.parent[root_right] = root_left


@dataclass
class _Segment:
    x1: float
    y1: float
    x2: float
    y2: float
    net: str | None
    wire: int


def build_schematic(
    files: Iterable[ParsedFile],
    symbols: dict[str, SymbolDef],
    doc_names: dict[str, str],
    warnings: list[str],
) -> Schematic:
    schematic = Schematic()
    wire_net_by_page: dict[str, set[str]] = {}

    for parsed in files:
        for doc in parsed.docs_of("SCH_PAGE"):
            meta = _doc_meta(doc)
            page = str(meta.get("name") or meta.get("title") or doc.uuid)
            wires = _load_wires(doc)
            if doc.by_type("BUS"):
                schematic.unsupported.add("bus")
            wire_net_by_page.setdefault(page, set())
            for wire in wires:
                if wire.net:
                    wire_net_by_page[page].add(wire.net)
            labels = _net_labels(doc)
            attrs_by_parent = _attrs_by_parent(doc)
            terminals: list[Terminal] = []

            for rec in doc.by_type("COMPONENT"):
                body = rec.body
                if not isinstance(body, dict) or rec.id is None:
                    continue
                attrs = dict(attrs_by_parent.get(rec.id, {}))
                body_attrs = body.get("attrs")
                if isinstance(body_attrs, dict):
                    for key, value in body_attrs.items():
                        if value is not None:
                            attrs.setdefault(str(key), str(value))
                symbol_uuid = attrs.get("Symbol") or ""
                symbol = symbols.get(symbol_uuid)
                designator = (attrs.get("Designator") or "").strip()
                global_net = (attrs.get("Global Net Name") or "").strip()
                hint = global_net or _first_nonempty(attrs, ("Name", "NET", "Net"))
                x = float(body.get("x", 0.0) or 0.0)
                y = float(body.get("y", 0.0) or 0.0)
                rotation = float(body.get("rotation", 0.0) or 0.0)
                mirror = bool(body.get("isMirror"))
                pins = symbol.pins_for(str(body.get("partId") or "")) if symbol else {}

                if global_net or (
                    not designator
                    and (hint or (symbol is not None and symbol.symbol_type in NET_FLAG_TYPES))
                ):
                    net_name = hint or (symbol.name if symbol else "") or None
                    schematic.net_flags.append(
                        {"page": page, "net": net_name or "", "symbol": symbol.name if symbol else ""}
                    )
                    if net_name:
                        terminals.append(Terminal("", "", x, y, net_name, page))
                        for pin in pins.values():
                            tx, ty = _transform(pin.x, pin.y, rotation, False, x, y)
                            terminals.append(Terminal("", "", tx, ty, net_name, page))
                    continue
                if symbol is not None and symbol.symbol_type in NON_ELECTRICAL_TYPES:
                    continue
                if not designator:
                    continue

                device_name, device_uuid = _device_info(attrs, doc_names)
                footprint_uuid = attrs.get("Footprint") or None
                footprint_name = attrs.get("FootprintName") or (
                    doc_names.get(footprint_uuid) if footprint_uuid else None
                )
                component = Component(
                    designator=designator,
                    page=page,
                    device_name=device_name,
                    device_uuid=device_uuid,
                    footprint_name=footprint_name,
                    footprint_uuid=footprint_uuid,
                    value=attrs.get("Value") or attrs.get("Name") or None,
                    attributes=attrs,
                    x=x,
                    y=y,
                    rotation=rotation,
                    mirror=mirror,
                )
                if symbol is not None and symbol.symbol_type == SHORT_SYMBOL_TYPE:
                    schematic.unsupported.add("short_symbol")
                    warnings.append(
                        f"{page}:{designator}: short symbol is not resolved by BoardSentinel; "
                        "nets joined by this symbol are reported as separate"
                    )
                for pin in pins.values():
                    tx, ty = _transform(pin.x, pin.y, rotation, False, x, y)
                    component.pins[pin.number] = PinNet(
                        number=pin.number, name=pin.name, net=None
                    )
                    terminals.append(Terminal(designator, pin.number, tx, ty, None, page))
                _attach_component(schematic, component, page, warnings)

            for x, y, net in labels:
                terminals.append(Terminal("", "", x, y, net, page))

            _resolve_page(terminals, wires, schematic, page, warnings)

    for designator, component in schematic.components.items():
        for number, pin in component.pins.items():
            if pin.net is None or pin.net == "" or pin.net.startswith("__SHORT__"):
                continue
            net = schematic.nets.setdefault(pin.net, Net(name=pin.net))
            net.endpoints.add((designator, number))
    for page, names in wire_net_by_page.items():
        for name in names:
            schematic.nets.setdefault(name, Net(name=name))
    for net in schematic.nets.values():
        net.single_pin = len(net.endpoints) == 1
    return schematic


def _first_nonempty(attrs: dict[str, str], keys: Iterable[str]) -> str | None:
    for key in keys:
        if attrs.get(key):
            return attrs[key]
    return None


def _device_info(
    attrs: dict[str, str], doc_names: dict[str, str]
) -> tuple[str | None, str | None]:
    raw = attrs.get("DeviceName")
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed.get("name"), parsed.get("uuid")
        except json.JSONDecodeError:
            pass
    device_uuid = attrs.get("Device")
    if device_uuid:
        return doc_names.get(device_uuid), device_uuid
    return None, None


def _attach_component(
    schematic: Schematic, component: Component, page: str, warnings: list[str]
) -> None:
    existing = schematic.components.get(component.designator)
    if existing is None:
        schematic.components[component.designator] = component
        return
    if existing.page == page:
        warnings.append(f"{page}: duplicate designator {component.designator}; merged")
    else:
        existing.page = f"{existing.page},{page}"
    for number, pin in component.pins.items():
        old = existing.pins.get(number)
        if old is None:
            existing.pins[number] = pin
        elif old.net != pin.net:
            warnings.append(
                f"{component.designator}: pin {number} appears on multiple pages with "
                f"different nets ({old.net!r} vs {pin.net!r})"
            )


def _resolve_page(
    terminals: list[Terminal],
    wires: list[WireGroup],
    schematic: Schematic,
    page: str,
    warnings: list[str],
) -> None:
    segments: list[_Segment] = []
    wire_segments: list[list[int]] = []
    for wire_index, wire in enumerate(wires):
        current: list[int] = []
        for x1, y1, x2, y2 in wire.segments:
            current.append(len(segments))
            segments.append(_Segment(x1, y1, x2, y2, wire.net, wire_index))
        wire_segments.append(current)
    if not segments:
        for terminal in terminals:
            if not terminal.designator:
                continue
            component = schematic.components.get(terminal.designator)
            if component and terminal.number in component.pins:
                warnings.append(
                    f"{page}:{terminal.designator}.{terminal.number}: pin is not connected "
                    "to any named wire"
                )
        return

    uf = _UnionFind(len(segments))
    endpoint_owner: dict[tuple[float, float], int] = {}
    for index, segment in enumerate(segments):
        for x, y in ((segment.x1, segment.y1), (segment.x2, segment.y2)):
            key = _round_point(x, y)
            if key in endpoint_owner:
                uf.union(index, endpoint_owner[key])
            else:
                endpoint_owner[key] = index
    # A named wire group is one logical wire even if its runs are disjoint.
    for wire_index, wire in enumerate(wires):
        if wire.net and wire_segments[wire_index]:
            first = wire_segments[wire_index][0]
            for other in wire_segments[wire_index][1:]:
                uf.union(first, other)

    root_nets: dict[int, set[str]] = {}
    for index, segment in enumerate(segments):
        if segment.net:
            root_nets.setdefault(uf.find(index), set()).add(segment.net)

    def roots_on_segment(x: float, y: float) -> set[int]:
        roots: set[int] = set()
        for index, segment in enumerate(segments):
            if _point_on_segment(x, y, segment.x1, segment.y1, segment.x2, segment.y2):
                roots.add(uf.find(index))
        return roots

    def roots_at_endpoint(x: float, y: float) -> set[int]:
        key = _round_point(x, y)
        roots: set[int] = set()
        for index, segment in enumerate(segments):
            if _round_point(segment.x1, segment.y1) == key or _round_point(
                segment.x2, segment.y2
            ) == key:
                roots.add(uf.find(index))
        return roots

    # Labels/flags name every wire they touch.
    point_hints: dict[tuple[float, float], set[str]] = {}
    for terminal in terminals:
        if terminal.designator or not terminal.hint:
            continue
        roots = roots_on_segment(terminal.x, terminal.y)
        if not roots:
            point_hints.setdefault(_round_point(terminal.x, terminal.y), set()).add(
                terminal.hint
            )
            continue
        for root in roots:
            root_nets.setdefault(root, set()).add(terminal.hint)

    for root, nets in root_nets.items():
        if len(nets) > 1:
            warnings.append(
                f"{page}: connected wire network carries multiple net names: "
                f"{', '.join(sorted(nets))}"
            )

    pin_roots: dict[tuple[str, str], set[int]] = {}
    pin_points: dict[tuple[str, str], tuple[float, float]] = {}
    for terminal in terminals:
        if not terminal.designator:
            continue
        component = schematic.components.get(terminal.designator)
        if component is None or terminal.number not in component.pins:
            continue
        pin = component.pins[terminal.number]
        roots = roots_at_endpoint(terminal.x, terminal.y)
        pin_roots[(terminal.designator, terminal.number)] = roots
        pin_points[(terminal.designator, terminal.number)] = _round_point(
            terminal.x, terminal.y
        )
        nets: set[str] = set()
        for root in roots:
            nets.update(root_nets.get(root, set()))
        nets.update(point_hints.get(_round_point(terminal.x, terminal.y), set()))
        if len(nets) > 1:
            combined = "|".join(sorted(nets))
            pin.net = f"__SHORT__({combined})"
            warnings.append(
                f"{page}:{terminal.designator}.{terminal.number}: pin touches wires of "
                f"different nets: {combined}"
            )
        elif len(nets) == 1:
            pin.net = next(iter(nets))
        else:
            pin.net = None

    # A power flag sitting directly on a pin names the point.
    point_nets: dict[tuple[float, float], set[str]] = {}
    for key, point in pin_points.items():
        pin = schematic.components[key[0]].pins[key[1]]
        if pin.net and not pin.net.startswith("__SHORT__"):
            point_nets.setdefault(point, set()).add(pin.net)
    for key, point in pin_points.items():
        pin = schematic.components[key[0]].pins[key[1]]
        if pin.net is not None:
            continue
        nets = point_nets.get(point, set())
        if len(nets) == 1:
            pin.net = next(iter(nets))

    # Two or more unnamed pins in one group become an auto net (N$1...).
    groups: dict[Any, list[tuple[str, str]]] = {}
    for key, roots in pin_roots.items():
        pin = schematic.components[key[0]].pins[key[1]]
        if pin.net is not None:
            continue
        if roots:
            group_key: Any = ("r", tuple(sorted(roots)))
        else:
            group_key = ("p", pin_points[key])
        groups.setdefault(group_key, []).append(key)
    auto_index = 0
    for group in groups.values():
        if len(group) < 2:
            continue
        auto_index += 1
        name = f"N${auto_index}"
        for designator, number in group:
            schematic.components[designator].pins[number].net = name

    for key, _roots in pin_roots.items():
        pin = schematic.components[key[0]].pins[key[1]]
        if pin.net is None:
            warnings.append(
                f"{page}:{key[0]}.{key[1]}: pin is not connected to any named wire"
            )