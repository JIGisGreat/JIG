"""A material's document as the 3D Viewer is given it (docs/editors/3d-viewer.md#shading), so
Material Preview draws what a field worked out on the geometry gives
(docs/graph/fields.md#textures-on-geometry):

- **Z up.** The glTF it draws is Y up (`geometry/axes.py`), so what MaterialX reads of the
  mesh's space, its Position, Normal, Tangent and Bitangent, is turned back to JIG's Z up first,
  as each node of them gives it, and an input that reads one when it's left out (a noise's
  Position) is given it. Its texture coordinates need nothing: the viewer's loader turns glTF's
  V back itself.
- **Its node graphs.** Each node MaterialX defines as a node graph (Grid, Hexagon, Tiled
  Circles…) has its graph in the document, as the libraries write it, which three.js's loader
  draws where it has no node of its own, and in place of its own where it has one."""

from __future__ import annotations

import functools
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from . import document, graphs
from .definitions import definition_of

# The nodes that read the mesh's space, and each geometric property MaterialX defaults to them.
SPATIAL = ("position", "normal", "tangent", "bitangent")
PROPS = {
    f"{letter}{space}": (node, space)
    for letter, node in zip("PNTB", SPATIAL, strict=True)
    for space in ("object", "world")
}


def _unique(name: str, taken: set[str]) -> str:
    k = 1
    while f"{name}{k}" in taken:
        k += 1
    taken.add(f"{name}{k}")
    return f"{name}{k}"


def _node(scope: Any, tag: str, name: str, kind: str, *inputs: dict[str, str]) -> Any:
    """A node added to the scope, each input its attributes."""
    el = etree.SubElement(scope, tag, name=name, type=kind)
    for attributes in inputs:
        etree.SubElement(el, "input", **attributes)
    return el


def _part(name: str, parts: str, channel: str) -> dict[str, str]:
    return {"name": name, "type": "float", "nodename": parts, "output": f"out{channel}"}


def _scope(scope: Any) -> None:
    """One graph (or the document's top), its nodes referring to each other by name."""
    children = [c for c in scope if isinstance(c.tag, str)]
    taken = {str(c.get("name")) for c in children}
    added: set[Any] = set()
    # Each input that reads the space when it's left out, given a node that reads it.
    shared: dict[tuple[str, str], str] = {}
    for el in children:
        d = definition_of(el) if el.tag not in ("input", "output", "nodegraph") else None
        if d is None:
            continue
        given = {str(i.get("name")) for i in el.findall("input")}
        for p in d.inputs:
            prop = PROPS.get(str(p.get("defaultgeomprop")))
            if prop is None or p.name in given:
                continue
            if prop not in shared:
                shared[prop] = _unique(prop[0], taken)
                space = {"name": "space", "type": "string", "value": prop[1]}
                added.add(_node(scope, prop[0], shared[prop], "vector3", space))
            etree.SubElement(el, "input", name=p.name, type="vector3", nodename=shared[prop])
    # Each node that reads it turned: (x, y, z) of glTF's is (x, -z, y) of JIG's.
    turned: dict[str, str] = {}
    for el in [c for c in scope if isinstance(c.tag, str)]:
        if el.tag not in SPATIAL or el.get("type") != "vector3":
            continue
        name = str(el.get("name"))
        parts = _unique(f"{name}_axes", taken)
        down = _unique(f"{name}_down", taken)
        made = _unique(f"{name}_z_up", taken)
        whole = {"name": "in", "type": "vector3", "nodename": name}
        added.add(_node(scope, "separate3", parts, "multioutput", whole))
        minus = {"name": "in2", "type": "float", "value": "-1"}
        added.add(_node(scope, "multiply", down, "float", _part("in1", parts, "z"), minus))
        z = {"name": "in2", "type": "float", "nodename": down}
        x, y = _part("in1", parts, "x"), _part("in3", parts, "y")
        added.add(_node(scope, "combine3", made, "vector3", x, z, y))
        turned[name] = made
    for el in scope:
        if not isinstance(el.tag, str) or el in added:
            continue
        refs = [el] if el.tag == "output" else el.findall("input")
        for r in refs:
            if r.get("nodename") in turned:
                r.set("nodename", turned[str(r.get("nodename"))])


def _implemented(doc: Any) -> None:
    """The node graphs of each node the document uses that MaterialX defines by one, and of
    each node in those, added to it."""
    found = graphs.graphs()
    stack = [d.name for el in doc if isinstance(el.tag, str) and (d := definition_of(el))]
    added: set[str] = set()
    while stack:
        name = stack.pop()
        if name in added or name not in found:
            continue
        added.add(name)
        doc.append(etree.fromstring(graphs.written(name)))
        stack.extend(n.nodedef for n in found[name].nodes.values())


@functools.lru_cache(maxsize=256)
def for_viewer(text: str) -> str:
    """A document as the 3D Viewer is given it: its spatial reads turned to JIG's Z up, as the
    viewer's glTF isn't, and its node graphs in it."""
    doc = document.parsed(text.encode())
    _implemented(doc)
    for scope in [doc, *doc.iter("nodegraph")]:
        _scope(scope)
    return document.text_of(doc).decode()
