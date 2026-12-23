"""A shader value's shape (docs/graph/fields.md#the-value): MaterialX's own, a node graph, its
nodes by id and the output read, `{"nodes": {id: {"nodedef", "inputs"}}, "nodename", "output"}`,
each input a constant or a link to another node's output, `{"nodename", "output"}`. A node used
twice is one node linked twice, so a value holds each node once, however its nodes share.

A node's id is made from what it is, its definition and inputs, its links naming their nodes'
ids: the same node made twice is the same id, so two values' nodes are merged by putting them
together, and a value's JSON is the same for the same calculation. Its nodes are in order, each
after those it links to, and only those its output reads."""

from __future__ import annotations

import hashlib
import json
from typing import Any

Nodes = dict[str, dict[str, Any]]


def is_shader_value(value: Any) -> bool:
    return isinstance(value, dict) and "nodename" in value and "nodes" in value


def is_link(value: Any) -> bool:
    """Whether a node's input is a link to another node's output rather than a constant."""
    return isinstance(value, dict) and "nodename" in value


def link(nodename: str, output: str = "out") -> dict[str, str]:
    return {"nodename": nodename, "output": output}


def node_id(nodedef: str, inputs: dict[str, Any]) -> str:
    """A node's id, from its definition and inputs, each link by its node's id."""
    text = json.dumps([nodedef, inputs], sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.blake2b(text.encode(), digest_size=8).hexdigest()


def node_value(nodedef: str, inputs: dict[str, Any], output: str = "out") -> dict[str, Any]:
    """A node's output as a shader value, given its inputs: each a constant or a shader value,
    whose nodes it takes."""
    given = [v for v in inputs.values() if is_shader_value(v)]
    nodes: Nodes = {}
    if given:
        largest = max(given, key=lambda v: len(v["nodes"]))
        nodes = dict(largest["nodes"])
        for v in given:
            if v is not largest:
                nodes.update(v["nodes"])
    ins = {
        k: link(v["nodename"], v["output"]) if is_shader_value(v) else v for k, v in inputs.items()
    }
    nid = node_id(nodedef, ins)
    nodes[nid] = {"nodedef": nodedef, "inputs": ins}
    return {"nodes": nodes, "nodename": nid, "output": output}


def node_of(value: dict[str, Any]) -> dict[str, Any]:
    """The node whose output a shader value reads."""
    return value["nodes"][value["nodename"]]


def nodedef_of(value: dict[str, Any]) -> str:
    return str(node_of(value)["nodedef"])


def pruned(nodes: Nodes, nodename: str, output: str = "out") -> dict[str, Any]:
    """The value of a node's output among `nodes`: those it reads, each after what it links to,
    by a stack."""
    order: Nodes = {}
    stack: list[tuple[str, bool]] = [(nodename, False)]
    while stack:
        nid, ready = stack.pop()
        if nid in order:
            continue
        node = nodes[nid]
        if ready:
            order[nid] = node
            continue
        stack.append((nid, True))
        for v in reversed(list(node["inputs"].values())):
            if is_link(v) and v["nodename"] not in order:
                stack.append((v["nodename"], False))
    return {"nodes": order, "nodename": nodename, "output": output}


def given(value: dict[str, Any], name: str) -> Any:
    """What a shader value's node is given for an input: its constant, a shader value for a
    link, None for none."""
    found = node_of(value)["inputs"].get(name)
    return pruned(value["nodes"], found["nodename"], found["output"]) if is_link(found) else found


class Table:
    """Nodes added to a value's as it's remade (`fields/expanded.py`, `into_material.py`): each
    node added by its id, and the value of one of them at the end."""

    def __init__(self, nodes: Nodes | None = None) -> None:
        self.nodes: Nodes = dict(nodes or {})

    def add(self, nodedef: str, inputs: dict[str, Any], output: str = "out") -> dict[str, str]:
        """A node of these inputs, constants and links among the table's nodes: a link to it."""
        nid = node_id(nodedef, inputs)
        self.nodes.setdefault(nid, {"nodedef": nodedef, "inputs": inputs})
        return link(nid, output)

    def taken(self, value: dict[str, Any]) -> dict[str, str]:
        """A shader value's nodes added: a link to its output."""
        self.nodes.update(value["nodes"])
        return link(value["nodename"], value["output"])

    def value(self, found: dict[str, str]) -> dict[str, Any]:
        return pruned(self.nodes, found["nodename"], found["output"])


def from_tree(value: Any) -> Any:
    """A shader value written as a tree, each input its node in full, as JIG made them before
    H114, as a graph; anything else as it is. Its nodes are made in order by a stack."""
    if not (isinstance(value, dict) and "nodedef" in value and "nodename" not in value):
        return value
    done: dict[int, dict[str, Any]] = {}
    stack: list[tuple[dict[str, Any], bool]] = [(value, False)]
    while stack:
        tree, ready = stack.pop()
        if id(tree) in done:
            continue
        inputs = tree.get("inputs") or {}
        trees = [v for v in inputs.values() if isinstance(v, dict) and "nodedef" in v]
        if not ready:
            stack.append((tree, True))
            stack.extend((v, False) for v in trees if id(v) not in done)
            continue
        made = {k: done[id(v)] if v in trees else v for k, v in inputs.items()}
        done[id(tree)] = node_value(str(tree["nodedef"]), made, str(tree.get("output", "out")))
    return done[id(value)]
