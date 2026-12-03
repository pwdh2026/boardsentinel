"""Schematic parsing: symbols, components, wires and pin-to-net recovery."""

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


def _norm_key(key: Any) -> str:
    return str(key or "").strip().lower().replace(" ", "").replace("_", "")


def _attr_map(doc: Document, parent_id: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for rec in doc.by_type("ATTR"):
        body = rec.body
        if not isinstance(body, dict) or body.get("parentId") != parent_id:
            continue
        key = body.get("key")
        if key is None:
            continue
        value = body.get("value")
        out[str(key)] = "" if value is None else str(value)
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
            pin_attrs: dict[str, dict[str, str]] = {}
            for rec in doc.by_type("PIN"):
                if not isinstance(rec.body, dict) or rec.id is None:
                    continue
                part_id = str(rec.body.get("partId") or "")
                attrs = _attr_map(doc, rec.id)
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


def _point_on_segment(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float, tol: float = 1e-4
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
        attrs = _attr_map(doc, rec.id)
        net = None
        for key, value in attrs.items():
            if _norm_key(key) == "net" and value:
                net = value
                break
        wires[rec.id] = WireGroup(net=net, segments=[])
    for rec in doc.by_type("LINE"):
        body = rec.body
        if not isinstance(body, dict):
            continue
        group_id = str(body.get("lineGroup") or "")
        group = wires.get(group_id)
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
    """Best-effort support for standalone net labels (NETLABEL records)."""
    labels: list[tuple[float, float, str]] = []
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


def build_schematic(
    files: Iterable[ParsedFile],
    symbols: dict[str, SymbolDef],
    doc_names: dict[str, str],
    warnings: list[str],
) -> Schematic:
    schematic = Schematic()
    terminals: list[tuple[str, str, float, float, str | None, str]] = []
    # (designator, pin number, x, y, net hint, page)
    wire_net_by_page: dict[str, set[str]] = {}

    for parsed in files:
        for doc in parsed.docs_of("SCH_PAGE"):
            meta = _doc_meta(doc)
            page = str(meta.get("name") or meta.get("title") or doc.uuid)
            wires = _load_wires(doc)
            wire_net_by_page.setdefault(page, set())
            for wire in wires:
                if wire.net:
                    wire_net_by_page[page].add(wire.net)
            labels = _net_labels(doc)

            for rec in doc.by_type("COMPONENT"):
                body = rec.body
                if not isinstance(body, dict) or rec.id is None:
                    continue
                attrs = _attr_map(doc, rec.id)
                body_attrs = body.get("attrs")
                if isinstance(body_attrs, dict):
                    for key, value in body_attrs.items():
                        if value is not None:
                            attrs.setdefault(str(key), str(value))
                symbol_uuid = attrs.get("Symbol") or ""
                symbol = symbols.get(symbol_uuid)
                designator = (attrs.get("Designator") or "").strip()
                net_hint = None
                for key in ("Name", "NET", "Net"):
                    if attrs.get(key):
                        net_hint = attrs[key]
                        break
                if symbol is not None and symbol.symbol_type in NET_FLAG_TYPES:
                    schematic.net_flags.append(
                        {
                            "page": page,
                            "net": net_hint or symbol.name,
                            "symbol": symbol.name,
                        }
                    )
                    for pin in symbol.pins_for(str(body.get("partId") or "")).values():
                        tx, ty = _transform(
                            pin.x,
                            pin.y,
                            float(body.get("rotation", 0.0) or 0.0),
                            bool(body.get("isMirror")),
                            float(body.get("x", 0.0) or 0.0),
                            float(body.get("y", 0.0) or 0.0),
                        )
                        terminals.append(
                            ("", "", tx, ty, net_hint or symbol.name, page)
                        )
                    continue
                if symbol is not None and symbol.symbol_type in NON_ELECTRICAL_TYPES:
                    continue
                if not designator:
                    continue
                device_name, device_uuid = _device_info(attrs, body_attrs, doc_names)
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
                    x=float(body.get("x", 0.0) or 0.0),
                    y=float(body.get("y", 0.0) or 0.0),
                    rotation=float(body.get("rotation", 0.0) or 0.0),
                    mirror=bool(body.get("isMirror")),
                )
                if symbol is not None and symbol.symbol_type == SHORT_SYMBOL_TYPE:
                    warnings.append(
                        f"{page}:{designator}: short symbol is not resolved by BoardSentinel; "
                        "nets joined by this symbol are reported as separate"
                    )
                pins = symbol.pins_for(str(body.get("partId") or "")) if symbol else {}
                for pin in pins.values():
                    tx, ty = _transform(
                        pin.x,
                        pin.y,
                        component.rotation,
                        component.mirror,
                        component.x,
                        component.y,
                    )
                    component.pins[pin.number] = PinNet(
                        number=pin.number, name=pin.name, net=None
                    )
                    terminals.append((designator, pin.number, tx, ty, None, page))
                _attach_component(schematic, component, page, warnings)

            # Net labels: attach a terminal whose hint is the label name.
            for x, y, net in labels:
                terminals.append(("", "", x, y, net, page))

            # Resolve pin nets against this page's wire geometry.
            _resolve_terminals(
                terminals=[t for t in terminals if t[5] == page],
                wires=wires,
                schematic=schematic,
                page=page,
                warnings=warnings,
            )

    # Build the net table from resolved pins.
    for designator, component in schematic.components.items():
        for number, pin in component.pins.items():
            if pin.net is None or pin.net == "":
                continue
            if pin.net.startswith("__SHORT__"):
                continue
            net = schematic.nets.setdefault(pin.net, Net(name=pin.net))
            net.endpoints.add((designator, number))
    for page, names in wire_net_by_page.items():
        for name in names:
            schematic.nets.setdefault(name, Net(name=name))
    for net in schematic.nets.values():
        net.single_pin = len(net.endpoints) == 1
    return schematic


def _device_info(
    attrs: dict[str, str],
    body_attrs: dict | None,
    doc_names: dict[str, str],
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


def _resolve_terminals(
    terminals: list[tuple[str, str, float, float, str | None, str]],
    wires: list[WireGroup],
    schematic: Schematic,
    page: str,
    warnings: list[str],
) -> None:
    for designator, number, x, y, hint, _page in terminals:
        touching: set[str] = set()
        for wire in wires:
            if not wire.net:
                continue
            if any(_point_on_segment(x, y, *seg) for seg in wire.segments):
                touching.add(wire.net)
        if hint:
            touching.add(hint)
        if not designator:
            # Net flag / label terminal: nothing to assign, but flag conflicts.
            continue
        component = schematic.components.get(designator)
        if component is None:
            continue
        pin = component.pins.get(number)
        if pin is None:
            continue
        if len(touching) > 1:
            combined = "|".join(sorted(touching))
            pin.net = f"__SHORT__({combined})"
            warnings.append(
                f"{page}:{designator}.{number}: pin touches wires of different nets: "
                f"{combined}"
            )
        elif len(touching) == 1:
            pin.net = next(iter(touching))
        else:
            pin.net = hint
        if pin.net is None:
            warnings.append(
                f"{page}:{designator}.{number}: pin is not connected to any wire"
            )