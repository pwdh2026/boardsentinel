"""PCB parsing: component instances, pad-to-net mapping, outline and stackup."""

from __future__ import annotations

import json
from typing import Any, Iterable

from .log import Document, ParsedFile
from .model import Pcb, PcbComponent


def _doc_meta(doc: Document) -> dict[str, Any]:
    rec = doc.first("META")
    return rec.body if rec is not None and isinstance(rec.body, dict) else {}


def _attrs_by_parent(doc: Document) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for rec in doc.by_type("ATTR"):
        body = rec.body
        if not isinstance(body, dict):
            continue
        parent = body.get("parentId")
        key = body.get("key")
        if parent is None or key is None:
            continue
        out.setdefault(str(parent), {})[str(key)] = (
            "" if body.get("value") is None else str(body.get("value"))
        )
    return out


def _device_name(attrs: dict[str, str], body_attrs: dict | None) -> tuple[str | None, str | None]:
    raw = attrs.get("DeviceName")
    if not raw and isinstance(body_attrs, dict):
        raw = body_attrs.get("DeviceName")
    if raw:
        try:
            parsed = json.loads(str(raw))
            if isinstance(parsed, dict):
                return parsed.get("name"), parsed.get("uuid")
        except json.JSONDecodeError:
            pass
    device_uuid = attrs.get("Device")
    return None, device_uuid


def _parse_pad_net_id(record_id: str | None) -> tuple[str | None, str | None]:
    if not record_id:
        return None, None
    if record_id.startswith("["):
        try:
            arr = json.loads(record_id)
        except json.JSONDecodeError:
            return None, None
        if isinstance(arr, list) and len(arr) >= 3 and arr[0] == "PAD_NET":
            return str(arr[1]), str(arr[2])
    return None, None


def build_pcb(
    files: Iterable[ParsedFile],
    doc_names: dict[str, str],
    warnings: list[str],
) -> Pcb:
    pcb = Pcb()
    component_id_to_designator: dict[str, str] = {}
    for parsed in files:
        for doc in parsed.docs_of("PCB"):
            attrs_by_parent = _attrs_by_parent(doc)
            for rec in doc.by_type("COMPONENT"):
                body = rec.body
                if not isinstance(body, dict) or rec.id is None:
                    continue
                attrs = attrs_by_parent.get(rec.id, {})
                designator = (attrs.get("Designator") or "").strip()
                if not designator:
                    warnings.append(
                        f"{parsed.path.name}: PCB component {rec.id} has no designator; skipped"
                    )
                    continue
                device_name, device_uuid = _device_name(attrs, body.get("attrs"))
                footprint_uuid = attrs.get("Footprint") or None
                footprint_name = attrs.get("FootprintName") or (
                    doc_names.get(footprint_uuid) if footprint_uuid else None
                )
                pcb.components[designator] = PcbComponent(
                    designator=designator,
                    device_name=device_name,
                    device_uuid=device_uuid,
                    footprint_name=footprint_name,
                    footprint_uuid=footprint_uuid,
                    x=float(body.get("x", 0.0) or 0.0),
                    y=float(body.get("y", 0.0) or 0.0),
                    angle=float(body.get("angle", 0.0) or 0.0),
                    layer_id=int(body.get("layerId", 1) or 1),
                )
                component_id_to_designator[rec.id] = designator

            for rec in doc.by_type("PAD_NET"):
                body = rec.body
                if not isinstance(body, dict):
                    continue
                component_id, pad_num = _parse_pad_net_id(rec.id)
                if component_id is None or pad_num is None:
                    continue
                designator = component_id_to_designator.get(component_id)
                if designator is None:
                    warnings.append(
                        f"{parsed.path.name}: PAD_NET for unknown component {component_id}"
                    )
                    continue
                net = body.get("padNet")
                if net is None:
                    continue
                pcb.pad_nets[(designator, pad_num)] = str(net)

            for rec in doc.by_type("NET"):
                record_id = rec.id or ""
                if record_id.startswith("["):
                    try:
                        arr = json.loads(record_id)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(arr, list) and len(arr) >= 2 and arr[0] == "NET":
                        name = str(arr[1] or "")
                        if name:
                            pcb.nets.add(name)
                elif isinstance(rec.body, dict) and rec.body.get("netName"):
                    pcb.nets.add(str(rec.body["netName"]))

            for rec in doc.by_type("POLY"):
                body = rec.body
                if not isinstance(body, dict):
                    continue
                if int(body.get("layerId", 0) or 0) != 11:
                    continue
                path = body.get("path")
                if isinstance(path, list):
                    pcb.outline.append(path)

            for rec in doc.by_type("LAYER_PHYS"):
                if isinstance(rec.body, dict):
                    pcb.stackup.append(rec.body)

            for rec in doc.by_type("LAYER"):
                body = rec.body
                if not isinstance(body, dict) or not body.get("use"):
                    continue
                layer_type = str(body.get("layerType") or "")
                name = str(body.get("layerName") or "")
                layer_id = None
                if rec.id and rec.id.startswith("["):
                    try:
                        arr = json.loads(rec.id)
                    except json.JSONDecodeError:
                        arr = None
                    if isinstance(arr, list) and len(arr) == 2 and arr[0] == "LAYER":
                        layer_id = int(arr[1])
                if layer_id is None:
                    continue
                if layer_type in ("TOP", "BOTTOM", "INNER"):
                    pcb.copper_layer_ids.add(layer_id)
                elif layer_type == "SIGNAL" and any(
                    token in name.lower() for token in ("inner", "mid", "in1", "in2", "in3", "in4")
                ):
                    pcb.copper_layer_ids.add(layer_id)

            for rec in doc.by_type("VIA"):
                if isinstance(rec.body, dict):
                    pcb.vias.append(rec.body)

    if not pcb.outline:
        warnings.append("PCB has no board outline POLY on layer 11")
    return pcb