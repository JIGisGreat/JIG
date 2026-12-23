"""A field made only of nodes worked out in NumPy (docs/graph/fields.md#textures-on-geometry):
each node MaterialX defines as a node graph (Checkerboard, Tiled Image, Unified Noise…) replaced
by its graph's nodes, given the node's inputs where the graph reads them
(`materials/graphs.py`), and each input left out that MaterialX reads from the geometry
(`defaultgeomprop`: a pattern's Texture Coordinates, a noise's Position) given what it reads. A
node that can't be worked out on geometry, as it needs the pixels around it (Bump, Height to
Normal) or what a renderer alone has (Tangent, View Direction, Time), is refused, named.

Walked with a stack, each node's output once, so a node used twice is still one node, and the
graphs' own nodes are walked as the rest are."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..materials import graphs, names
from ..materials import values as mx
from ..materials.definitions import node_defs
from ..materials.value_graph import Table, is_link, link
from ..messages import Said
from .value import OWN, made


class Unworkable(Said, ValueError):
    """A field with a node that can't be worked out on geometry."""


# What each geometric property MaterialX defaults an input to reads, as a field's node.
GEOMPROPS: dict[str, Callable[[], dict[str, Any]]] = {
    "UV0": lambda: made("ND_texcoord_vector2", index=0),
    "Pobject": lambda: made("ND_position_vector3", space="object"),
    "Pworld": lambda: made("ND_position_vector3", space="world"),
    "Nobject": lambda: made("ND_normal_vector3", space="object"),
    "Nworld": lambda: made("ND_normal_vector3", space="world"),
    "Tobject": lambda: made("ND_tangent_vector3", space="object"),
    "Tworld": lambda: made("ND_tangent_vector3", space="world"),
    "Bobject": lambda: made("ND_bitangent_vector3", space="object"),
    "Bworld": lambda: made("ND_bitangent_vector3", space="world"),
    "Vworld": lambda: made("ND_viewdirection_vector3", space="world"),
}


def _filled(table: Table, nodedef: str, inputs: dict[str, Any]) -> dict[str, Any]:
    """A node's inputs, with those left out that read the geometry linked to what they read."""
    if nodedef in OWN:
        return inputs
    out = dict(inputs)
    for p in node_defs()[nodedef].inputs:
        prop = p.get("defaultgeomprop")
        if p.name not in out and prop in GEOMPROPS:
            out[p.name] = table.taken(GEOMPROPS[prop]())
    return out


def _default(nodedef: str, name: str) -> Any:
    """A definition's own value for an input, as a field takes it; None for none."""
    for p in node_defs()[nodedef].inputs:
        if p.name == name and p.value is not None:
            return p.value if p.type in ("string", "filename") else mx.parsed(p.value, p.type)
    return None


# The conditionals, by how each compares Value 1 and Value 2.
TESTS: dict[str, Callable[[Any, Any], bool]] = {
    "ifgreater": lambda a, b: a > b,
    "ifgreatereq": lambda a, b: a >= b,
    "ifequal": lambda a, b: a == b,
}


def _chosen(table: Table, nodedef: str, given: dict[str, Any]) -> dict[str, str] | None:
    """A conditional that compares two constants, as what it gives: a link to the input it picks,
    so the other is never worked out (a Unified Noise's other kinds of noise, as its Type is a
    switch). None for any other node."""
    d = node_defs()[nodedef]
    if d.node not in TESTS or not any(p.name == "in1" for p in d.inputs):
        return None
    a = given.get("value1", _default(nodedef, "value1"))
    b = given.get("value2", _default(nodedef, "value2"))
    if a is None or b is None or is_link(a) or is_link(b):
        return None
    picked = "in1" if TESTS[d.node](a, b) else "in2"
    found = given.get(picked, _default(nodedef, picked))
    if is_link(found) or found is None:
        return found
    return table.add(f"ND_constant_{d.outputs[0].type}", {"value": found})


def _inlined(
    table: Table, graph: graphs.Graph, inputs: dict[str, Any], output: str
) -> dict[str, str]:
    """A graph's nodes added to the table, the outer node's inputs where it reads them: a link
    to its output's node, each of its nodes made once."""
    built: dict[str, str] = {}
    target = graph.outputs[output]
    stack: list[str] = [target[0]]
    while stack:
        name = stack[-1]
        if name in built:
            stack.pop()
            continue
        node = graph.nodes[name]
        waiting = [g[1] for g in node.inputs.values() if g[0] == "node" and g[1] not in built]
        if waiting:
            stack.extend(waiting)
            continue
        stack.pop()
        given: dict[str, Any] = {}
        for key, g in node.inputs.items():
            if g[0] == "value":
                given[key] = g[1]
            elif g[0] == "node":
                given[key] = link(built[g[1]], g[2])
            else:
                found = inputs.get(g[1], _default(graph.nodedef, g[1]))
                if found is not None:
                    given[key] = found
        built[name] = table.add(node.nodedef, given)["nodename"]
    return link(built[target[0]], target[1])


def _label(nodedef: str) -> str:
    node = node_defs()[nodedef].node
    return names.NODES.get(node) or names.named(node)


# A node's output: its id and the output.
Out = tuple[str, str]


def expanded(root: dict[str, Any], native: Callable[[str], bool]) -> dict[str, Any]:
    """`root` with each node `native` can't work out replaced by its graph's nodes; Unworkable
    for one that has no graph. `root` is left as it is: what's made is added to a table of its
    nodes, each node's output linked to what stands for it."""
    table = Table(root["nodes"])
    done: dict[Out, dict[str, str]] = {}
    filled: dict[str, dict[str, Any]] = {}
    # Each entry a node's output to walk, or (with a target) one whose graph, walked, stands
    # for it.
    stack: list[tuple[Out, Out | None]] = [((root["nodename"], root["output"]), None)]
    while stack:
        key, target = stack[-1]
        if target is not None:
            stack.pop()
            done[key] = done[target]
            continue
        if key in done:
            stack.pop()
            continue
        nid, output = key
        node = table.nodes[nid]
        nodedef = node["nodedef"]
        if nid not in filled:
            filled[nid] = _filled(table, nodedef, node["inputs"])
        waiting = [
            (v["nodename"], v["output"])
            for v in filled[nid].values()
            if is_link(v) and (v["nodename"], v["output"]) not in done
        ]
        if waiting:
            stack.extend((w, None) for w in waiting)
            continue
        stack.pop()
        given = {
            k: done[(v["nodename"], v["output"])] if is_link(v) else v
            for k, v in filled[nid].items()
        }
        picked = None if nodedef in OWN else _chosen(table, nodedef, given)
        if picked is not None:
            done[key] = picked
            if is_link(picked):  # walked as its own, so it stands for itself
                done.setdefault((picked["nodename"], picked["output"]), picked)
            continue
        if native(nodedef):
            made = table.add(nodedef, given, output)
            done[key] = done[(made["nodename"], output)] = made
            continue
        graph = graphs.graphs().get(nodedef)
        if graph is None:
            raise Unworkable(
                "{node} can't be worked out on geometry: only a material can use it",
                node=_label(nodedef),
            )
        inner = _inlined(table, graph, given, output)
        inner_key = (inner["nodename"], inner["output"])
        stack.append((key, inner_key))
        stack.append((inner_key, None))
    return table.value(done[(root["nodename"], root["output"])])
