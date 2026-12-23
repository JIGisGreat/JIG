"""A dashboard's logic nodes (docs/editors/dashboard/wiring.md#logic-in-the-wiring): Compare,
Boolean Math and Switch, the engine's own nodes placed in the Wiring view between placements, so
what's shown or sent is decided there without a workflow for it. Each is kept in the dashboard's
`logic` list by an id of its own, which shares the placements' ids so a `placement` binding names
either: its type, Switch's Type and Compare's Data Type (`properties`), its inputs' own values
(`values`), and its inputs bound to placements' outputs, other logic nodes' or the dashboard's
parameters (`bindings`).

The editor works them out as values change, as it carries the rest of the wires
(`src/lib/editors/dashboard/wiring-logic.ts`, held to the nodes' own `run` by
`engine/tests/test_dashboard_logic.py` over the cases both read). Here they're checked: what they
take and give is their node's, from the registry, and a change to any input changes the output, so
wiring through them that loops is found as through a placement."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field, field_validator

from .bindings import Binding, only
from .dashboard_wires import Action, Sockets
from .messages import Message, Wrong
from .storage import ID_PATTERN

if TYPE_CHECKING:
    from .registry import Registry

# The nodes the wiring offers: basic logic, which carrying works out without a run.
WIRING_NODES = ("logic.compare", "logic.boolean_math", "logic.switch")


class LogicNode(BaseModel):
    """One logic node in a dashboard's wiring."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    type: str
    # Its node's properties: Switch's Type, Compare's Data Type.
    properties: dict[str, str] = Field(default_factory=dict)
    # Its inputs' own values, by socket id, where they aren't bound.
    values: dict[str, Any] = Field(default_factory=dict)
    # Its inputs bound to a placement's or another logic node's output, or a parameter.
    bindings: dict[str, Binding] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise ValueError(f"invalid logic node id {v!r}")
        return v

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        if v not in WIRING_NODES:
            raise ValueError(f"the wiring has no node {v!r}")
        return v

    @field_validator("bindings")
    @classmethod
    def _bindings(cls, v: dict[str, Binding]) -> dict[str, Binding]:
        only(v.values(), ("placement", "param"), Message("a logic node's input"))
        return v

    @property
    def actions(self) -> list[Action]:
        """A logic node has no events, so no actions: it's wired as a placement is, by values."""
        return []


def logic_sockets(registry: Registry | None, n: LogicNode) -> Sockets:
    """What a logic node offers wires: its node's inputs and outputs, typed for its properties.
    Any input changes every output."""
    spec = registry.nodes.get(n.type) if registry is not None else None
    if registry is None or spec is None:
        return Sockets(Message("a logic node"))
    inputs = {i.id: registry.socket_type(spec, i, n.properties) for i in spec.inputs}
    outputs = {o.id: registry.socket_type(spec, o, n.properties) for o in spec.outputs}
    return Sockets(
        spec.label,
        inputs,
        outputs,
        causes=frozenset(("in", i) for i in inputs),
        effects=frozenset(("out", o) for o in outputs),
    )


def check_logic(registry: Registry | None, nodes: list[LogicNode]) -> None:
    """Refuse a logic node whose properties or own values its node hasn't: a property or an
    input it hasn't, or a choice that isn't one of its options (Compare's Data Type, its
    operation), as the editor's twin would otherwise take one the engine's node can't run."""
    for n in nodes:
        spec = registry.nodes.get(n.type) if registry is not None else None
        if spec is None:
            continue
        props = {p.id: p for p in spec.properties}
        inputs = {i.id: i for i in spec.inputs}
        for key, value in n.properties.items():
            prop = props.get(key)
            if prop is None:
                raise Wrong("{node} has no property {name}", node=spec.label, name=repr(key))
            if prop.options and value not in {o["value"] for o in prop.options}:
                raise Wrong(
                    "{node}: {value} is not one of its options", node=spec.label, value=repr(value)
                )
        for key, value in n.values.items():
            inp = inputs.get(key)
            if inp is None:
                raise Wrong("{node} has no input {name}", node=spec.label, name=repr(key))
            if inp.options and value not in {o["value"] for o in inp.options}:
                raise Wrong(
                    "{node}: {value} is not one of its options", node=spec.label, value=repr(value)
                )
