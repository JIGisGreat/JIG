"""MaterialX's node graphs that implement its definitions (`NG_checkerboard_color3` of
`ND_checkerboard_color3`), read from its own `libraries/` as `definitions.py` reads the
definitions: each node of a graph by name, its definition and inputs, and what the graph's
outputs are. A field works out a node MaterialX defines this way as its graph's nodes
(docs/graph/fields.md#textures-on-geometry); JIG doesn't run MaterialX's code."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from . import values as mx
from .definitions import LIBRARIES, definition_of, node_defs

# What an input of a graph's node is given: a constant (`value`, it), another of its nodes'
# outputs (`node`, its name, the output), or one of the definition's inputs the graph implements
# (`interface`, the input's name).
Given = tuple[str, Any, str]


@dataclass(frozen=True)
class GraphNode:
    name: str
    nodedef: str
    inputs: dict[str, Given]


@dataclass(frozen=True)
class Graph:
    """One `<nodegraph nodedef=…>`: its nodes by name, and each output's node and its output."""

    nodedef: str
    nodes: dict[str, GraphNode]
    outputs: dict[str, tuple[str, str]]


def _given(el: Any) -> Given | None:
    if el.get("interfacename") is not None:
        return ("interface", str(el.get("interfacename")), "")
    if el.get("nodename") is not None:
        return ("node", str(el.get("nodename")), str(el.get("output") or "out"))
    raw = el.get("value")
    if raw is None:
        return None
    kind = str(el.get("type"))
    return ("value", raw if kind in ("string", "filename") else mx.parsed(raw, kind), "")


def _graph(el: Any, nodedef: str) -> Graph | None:
    """A graph's nodes, or None for one with a node the libraries don't define."""
    nodes: dict[str, GraphNode] = {}
    outputs: dict[str, tuple[str, str]] = {}
    for child in el:
        if not isinstance(child.tag, str) or child.tag == "input":
            continue
        if child.tag == "output":
            outputs[str(child.get("name"))] = (
                str(child.get("nodename")),
                str(child.get("output") or "out"),
            )
            continue
        d = definition_of(child)
        if d is None:
            return None
        inputs = {
            str(i.get("name")): found
            for i in child.iter("input")
            if (found := _given(i)) is not None
        }
        nodes[str(child.get("name"))] = GraphNode(str(child.get("name")), d.name, inputs)
    return Graph(nodedef, nodes, outputs)


@cache
def _elements() -> dict[str, Any]:
    """Each definition's `<nodegraph>` as the libraries write it, by the definition's name."""
    found: dict[str, Any] = {}
    defs = node_defs()
    for path in sorted(LIBRARIES.rglob("*_ng.mtlx")):
        for el in etree.parse(str(path)).getroot().iter("nodegraph"):
            nodedef = el.get("nodedef")
            if nodedef is not None and str(nodedef) in defs:
                found[str(nodedef)] = el
    return found


@cache
def graphs() -> dict[str, Graph]:
    """Each definition's graph by the definition's name, for those MaterialX implements so."""
    found: dict[str, Graph] = {}
    for nodedef, el in _elements().items():
        made = _graph(el, nodedef)
        if made is not None:
            found[nodedef] = made
    return found


def written(nodedef: str) -> bytes:
    """A definition's `<nodegraph>` as MaterialX's libraries write it, to put in a document."""
    return etree.tostring(_elements()[nodedef])
