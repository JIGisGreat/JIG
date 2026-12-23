"""The workflow format's step for materials merged with JIG's nodes (docs/graph/model.md#versions-
and-migration), kept apart from `migrate.py`, which lists it in `STEPS`.

What it moves is `migrate_materials.json`, written out once as data from MaterialX's definitions,
the socket ids `materials/making.py` gave them and JIG's node that did what each Type did, as
version 13 had them: a later change to any of those doesn't change what a version 13 workflow
becomes. Each MaterialX node there has its default Type and its Types, each one `null` where it
stays as it was, or its ports (name, type, socket id, the default given where it's left unset,
and `true` where it takes no value), its outputs (name, type, socket id) and its `twin`."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

from .migrate_ids import fresher

Doc = dict[str, Any]
Kind = dict[str, Any]
# MaterialX's value sockets before they were JIG's own (`materials/values.py`).
OLD_TYPES = {
    "mx_float": "float",
    "mx_integer": "int",
    "mx_boolean": "bool",
    "mx_colour3": "colour",
    "mx_colour4": "colour",
    "mx_vector2": "vector2",
    "mx_vector3": "vector3",
    "mx_vector4": "vector4",
}
SIZES = {"vector2": 2, "vector3": 3, "vector4": 4}
BASES = ("float", "integer", "boolean", "color3", "color4", "vector2", "vector3", "vector4")
# The sockets of JIG's nodes a vector's or colour's Type moves a number onto that take one
# number, as version 14 had them: given the number itself, not a vector or a grey of it.
SINGLE = {
    "math.combine_xyz": {"x", "y", "z", "w"},
    "math.combine_colour": {"red", "green", "blue", "alpha"},
    "math.mix": {"factor"},
    "math.vector_math": {"scale", "ior"},
}


@cache
def _nodes() -> dict[str, Kind]:
    return json.loads((Path(__file__).parent / "migrate_materials.json").read_text())


def materials_merged(doc: Doc) -> Doc:
    """Version 14: MaterialX's value sockets became JIG's own, and its math, conditional,
    channel and compositing nodes JIG's (docs/nodes/materials.md#merged-with-jigs-nodes). A
    group's MaterialX sockets are JIG's of the type; each MaterialX node JIG's do the same for
    is that node, its values and links moved to its sockets, and one left unset given
    MaterialX's default (an If Greater a Compare deciding a Switch, or of a Boolean Type that
    Compare alone); a Convert linked is its link, as links convert; Mix's Shader is Mix Shader.
    The rest stay as they were."""
    stack: list[Any] = [doc.get("groups") or {}]
    while stack:  # every socket's type, wherever a group keeps one
        item = stack.pop()
        if isinstance(item, dict):
            if item.get("type") in OLD_TYPES:
                item["type"] = OLD_TYPES[item["type"]]
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    for group in (doc.get("groups") or {}).values():
        _group(group)
    return doc


def _group(group: dict[str, Any]) -> None:
    nodes = group.get("nodes") or []
    links = group.setdefault("links", [])
    ids = {n.get("id") for n in nodes} | {lk.get("id") for lk in links}

    fresh = fresher(ids)

    for n in list(nodes):
        kind = str(n.get("type") or "")
        name = kind.removeprefix("material.")
        made = _nodes().get(name) if kind.startswith("material.") else None
        if made is None:
            continue
        variant = (n.get("properties") or {}).get("data_type") or made["default"]
        if variant not in made["types"]:
            continue
        d: Kind | None = made["types"][variant]
        if name == "convert":
            _unconverted(n, nodes, links)
        elif d is None:
            continue
        elif (twin := d.get("twin")) is None:  # Mix of shaders
            _moved(n, d, variant, links, "material.mix_shader", {}, {}, None)
            n["properties"] = {}
        else:
            compare = twin.get("compare")
            cid = fresh(f"{n['id']}_compare") if compare and _switched(twin) else None
            fixed = dict(twin.get("values", {}))
            if compare and cid is None:  # a Boolean Type: the Compare itself, its operation
                fixed["operation"] = compare
            _moved(n, d, variant, links, twin["type"], fixed, twin.get("inputs", {}), twin)
            n["properties"] = dict(twin.get("properties", {}))
            if cid is not None:
                _compare(n, cid, compare, nodes, links, fresh)


def _switched(twin: Kind) -> bool:
    return twin["type"] == "logic.switch"


def _base(variant: str) -> str:
    """The type a Type works on: `vector3` of `vector3FA`, `float` of `floatI`."""
    return next((t for t in BASES if variant.startswith(t)), variant)


def _to(lk: dict[str, Any]) -> list[Any]:
    return list(lk.get("to") or [None, None])


def _from(lk: dict[str, Any]) -> list[Any]:
    return list(lk.get("from") or [None, None])


def _moved(
    n: dict[str, Any],
    d: Kind,
    variant: str,
    links: list[dict[str, Any]],
    kind: str,
    fixed: dict[str, Any],
    ports: dict[str, str],
    twin: Kind | None,
) -> None:
    """A node made `kind`, each port's value or link on its socket (`ports`, its own name
    where none's given), and each output's links."""
    nid = n["id"]
    old = n.get("values") or {}
    values: dict[str, Any] = {}
    base = _base(variant)
    compared = twin is not None and twin.get("compare") is not None
    switched = twin is not None and _switched(twin)
    for name, port, sid, default, *hidden in d["inputs"]:
        target = ports.get(name, name if twin is None else "")
        if compared and name in ("value1", "value2"):  # the Compare's, or its own
            target = ("a" if name == "value1" else "b") if not switched else name
        into = [lk for lk in links if _to(lk)[:2] == [nid, sid]]
        for lk in into:
            lk["to"] = [nid, target, *_to(lk)[2:]]
        if into or not target or hidden:
            continue
        given = old.get(sid, default)
        if given is None:
            continue
        tested = compared and name in ("value1", "value2")  # a number the Compare takes
        single = target in SINGLE.get(kind, ())
        values[target] = given if tested or single else _value(given, port, base)
    for name, _, sid in d["outputs"]:
        out = name if twin is None else twin.get("outputs", {}).get(name, name)
        for lk in links:
            if _from(lk)[:2] == [nid, sid]:
                lk["from"] = [nid, out, *_from(lk)[2:]]
    n["type"] = kind
    n["values"] = {**values, **fixed}


def _value(given: Any, port: str, base: str) -> Any:
    """A port's value as its new socket takes it: a number of a vector's Type its every
    component, and of a colour's, its grey."""
    if isinstance(given, list | str | dict):
        return given
    if port in ("float", "integer") and base in SIZES:
        return [float(given)] * SIZES[base]
    if port == "float" and base == "color3":  # linear, as sRGB's hex, opaque
        v = min(max(float(given), 0.0), 1.0)
        c = round((12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055) * 255)
        return f"#{c:02x}{c:02x}{c:02x}ff"
    return given


def _compare(
    n: dict[str, Any],
    cid: str,
    op: str,
    nodes: list[dict[str, Any]],
    links: list[dict[str, Any]],
    fresh: Any,
) -> None:
    """A Compare before a Switch made of an If, given its two values, deciding it."""
    x, y = (n.get("position") or (0, 0))[:2]
    values = n.get("values") or {}
    compare: dict[str, Any] = {
        "id": cid,
        "type": "logic.compare",
        "position": [x - 200, y],
        "values": {"operation": op},
        **({"parent": n["parent"]} if n.get("parent") else {}),
    }
    for mine, theirs in (("value1", "a"), ("value2", "b")):
        if mine in values:
            compare["values"][theirs] = values.pop(mine)
        for lk in links:
            if _to(lk)[:2] == [n["id"], mine]:
                lk["to"] = [cid, theirs, *_to(lk)[2:]]
    nodes.append(compare)
    links.append(
        {"id": fresh(f"{n['id']}_link"), "from": [cid, "result"], "to": [n["id"], "switch"]}
    )


def _unconverted(
    n: dict[str, Any], nodes: list[dict[str, Any]], links: list[dict[str, Any]]
) -> None:
    """A Convert that's linked made its link: what it was given linked where it went."""
    nid = n["id"]
    into = [lk for lk in links if _to(lk)[0] == nid]
    if not into:
        return
    source = _from(into[0])
    for lk in links:
        if _from(lk)[0] == nid:
            lk["from"] = list(source)
    links[:] = [lk for lk in links if lk not in into]
    nodes.remove(n)
