"""MaterialX's node definitions, read from its own `libraries/` (docs/nodes/materials.md), kept
here as data with `scripts/materialx-libraries.py`: each `<nodedef>` of a default version, its
inputs and outputs as written, one it inherits from filled in. Read once, the first time they're
asked for, with `lxml`; JIG doesn't run MaterialX's code."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

VERSION = "1.39.5"
LIBRARIES = Path(__file__).parent / "libraries"
DESCRIPTIONS = Path(__file__).parent / "descriptions.json"


@dataclass(frozen=True)
class Port:
    """An input or output of a definition: its name, MaterialX type, and default value as
    MaterialX writes it (`"0.8, 0.8, 0.8"`), with the rest of its attributes (`uimin`, `enum`,
    `defaultgeomprop`…)."""

    name: str
    type: str
    value: str | None = None
    attrs: dict[str, str] = field(default_factory=dict[str, str])

    def get(self, key: str) -> str | None:
        return self.attrs.get(key)


@dataclass(frozen=True)
class NodeDef:
    """One `<nodedef>`: a node's variant for a set of types (`ND_mix_color3`)."""

    name: str
    node: str
    group: str
    library: str  # its file, from libraries/ (`stdlib/stdlib_defs.mtlx`)
    inputs: tuple[Port, ...]
    outputs: tuple[Port, ...]
    attrs: dict[str, str] = field(default_factory=dict[str, str])

    @property
    def variant(self) -> str:
        """Its name after the node's (`color3_float` of `ND_multiply_color3_float`)."""
        return self.name.removeprefix(f"ND_{self.node}").removeprefix("_")


def _port(el: Any) -> Port:
    attrs = {str(k): str(v) for k, v in el.attrib.items() if k not in ("name", "type", "value")}
    return Port(str(el.get("name")), str(el.get("type")), el.get("value"), attrs)


def _merged(own: list[Port], parent: tuple[Port, ...]) -> tuple[Port, ...]:
    """A parent's ports, with the child's in their places and its new ones after them."""
    mine = {p.name: p for p in own}
    out = [mine.pop(p.name, p) for p in parent]
    return (*out, *mine.values())


@cache
def node_defs() -> dict[str, NodeDef]:
    """Every definition of a default version by name, in the libraries' order (their files by
    path, then as written)."""
    raw: dict[str, tuple[Any, str]] = {}
    for path in sorted(LIBRARIES.rglob("*.mtlx")):
        library = path.relative_to(LIBRARIES).as_posix()
        for el in etree.parse(str(path)).getroot().iter("nodedef"):
            raw[str(el.get("name"))] = (el, library)

    made: dict[str, NodeDef] = {}

    def make(name: str) -> NodeDef:
        # Inheritance is a chain a few long at most; walked parent first by a stack.
        chain = [name]
        while (parent := raw[chain[-1]][0].get("inherit")) and parent not in made:
            chain.append(parent)
        for n in reversed(chain):
            el, library = raw[n]
            parent = el.get("inherit")
            base = made[parent] if parent else None
            inputs = [_port(i) for i in el.iter("input")]
            outputs = [_port(o) for o in el.iter("output")]
            attrs = {str(k): str(v) for k, v in el.attrib.items()}
            made[n] = NodeDef(
                name=n,
                node=str(el.get("node")),
                group=str(el.get("nodegroup") or (base.group if base else "")),
                library=library,
                inputs=_merged(inputs, base.inputs) if base else tuple(inputs),
                outputs=_merged(outputs, base.outputs) if base else tuple(outputs),
                attrs=attrs,
            )
        return made[name]

    for name in raw:
        make(name)
    return {
        n: d
        for n, d in made.items()
        if "version" not in d.attrs or d.attrs.get("isdefaultversion") == "true"
    }


def definition_of(el: Any) -> NodeDef | None:
    """A document's node's definition: the one it names, or the library's of its kind whose output
    and inputs are its types. None for one the libraries don't define."""
    defs = node_defs()
    given = el.get("nodedef")
    if given is not None:
        return defs.get(str(given))
    types = {str(i.get("name")): i.get("type") for i in el.iter("input")}
    for d in defs.values():
        if d.node != el.tag or (len(d.outputs) == 1 and d.outputs[0].type != el.get("type")):
            continue
        ports = {p.name: p.type for p in d.inputs}
        if all(ports.get(k) == t for k, t in types.items()):
            return d
    return None


@cache
def descriptions() -> dict[str, dict[str, Any]]:
    """MaterialX's descriptions of its standard nodes and their ports, by node, from its
    specification: `{"doc": …, "ports": {name: …}}`."""
    return json.loads(DESCRIPTIONS.read_text())["nodes"]
