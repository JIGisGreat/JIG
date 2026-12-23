"""Wires between a dashboard's placements (docs/editors/dashboard/apps.md): an
input bound to another placement's output (a `placement` binding, `bindings.py`) or to one of the
dashboard's parameters (a `param` binding), and what a placement's events do to others
(`Action`). They're kept on the placement that takes the value or
has the event, by placement id and socket id.

A wire added must reach something: a placement on the dashboard, and an input, output, event or
action it has (`Sockets`, which Operations makes from the form's workflow, the widget's
interface or the editor's descriptor, `editor_sockets.py`). And it mustn't loop: what it starts
is walked with a stack, back to where it began. Wires already saved aren't checked again, so a
workflow changed since doesn't stop the dashboard being changed; a wire to what's gone does
nothing. Nor are wires put back as they were saved (an undo, a redo, a copy), except for loops."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, SerializerFunctionWrapHandler, model_serializer, model_validator

from .bindings import Binding
from .editor_sockets import EditorSockets
from .messages import Message, Wrong
from .types import can_convert

# A form's one action and one event; a widget's one action, beside its interface's events.
RUN = "run"
FINISHED = "finished"
REFRESH = "refresh"


class Action(BaseModel):
    """What one of the placement's events (`event`, a socket id) does to a placement (`placement`,
    its id): runs something there (`do`: Run on a form, Refresh on a widget, one of an area
    widget's actions) or sends a value to one of its inputs (`input`, given `value`: a typed value,
    another placement's output or one of the dashboard's parameters, read when the event
    happens)."""

    event: str
    placement: str
    do: str | None = None
    input: str | None = None
    value: Binding | None = None

    @model_validator(mode="after")
    def _one(self) -> Action:
        if not self.event or not self.placement:
            raise Wrong("an event's action names its event and the placement it acts on")
        if (self.do is None) == (self.input is None):
            raise Wrong("an event's action runs something or sends a value, one of them")
        if self.input is not None and self.value is None:
            raise Wrong("an event's action that sends a value needs the value")
        if self.input is None:
            self.value = None
        elif self.value is not None and self.value.kind not in ("static", "placement", "param"):
            raise Wrong(
                "a value an event sends is a typed value, another placement's output or a parameter"
            )
        return self

    @model_serializer(mode="wrap")
    def _own(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        # Only what it uses, so documents stay readable.
        return {k: v for k, v in handler(self).items() if v is not None}


def named(bindings: dict[str, Binding], actions: list[Action], kind: str = "placement") -> set[str]:
    """The placements a placement's wires name, or with `kind` "param", the parameters."""
    field = "placement" if kind == "placement" else "param"
    out = {getattr(b, field) for b in bindings.values() if getattr(b, field)}
    for a in actions:
        if kind == "placement":
            out.add(a.placement)
        if a.value is not None and getattr(a.value, field):
            out.add(getattr(a.value, field))
    return out


def unwired(
    bindings: dict[str, Binding], actions: list[Action], gone: set[str]
) -> tuple[dict[str, Binding], list[Action]]:
    """A placement's wires without those naming a placement that's `gone`."""
    kept = {k: b for k, b in bindings.items() if b.placement not in gone}
    acts = [a for a in actions if not named({}, [a]) & gone]
    return kept, acts


def without_params(
    bindings: dict[str, Binding], actions: list[Action], gone: set[str]
) -> tuple[dict[str, Binding], list[Action]]:
    """A placement's wires without those naming a parameter that's `gone`: an input goes back to
    its own value, and an event stops sending it."""
    kept = {k: b for k, b in bindings.items() if b.param not in gone}
    acts = [a for a in actions if not named({}, [a], "param") & gone]
    return kept, acts


@dataclass(frozen=True)
class Sockets:
    """What a placement offers wires: inputs and outputs (socket id to socket type), events and
    actions; and what, set or asked of it, changes what it gives (`causes`, an input `("in", id)`
    or an action `("do", id)`) and what changes (`effects`, an output `("out", id)` or an event
    `("event", id)`), so wiring that loops is found through it."""

    name: str | Message
    inputs: dict[str, str] = field(default_factory=dict)
    outputs: dict[str, str] = field(default_factory=dict)
    events: frozenset[str] = frozenset()
    actions: frozenset[str] = frozenset()
    causes: frozenset[tuple[str, str]] = frozenset()
    effects: frozenset[tuple[str, str]] = frozenset()


def form_sockets(name: str | Message, inputs: dict[str, str], outputs: dict[str, str]) -> Sockets:
    """A workflow form: its Group Input and Output sockets, Run, and Finished. Only a run changes
    what it gives; its inputs are read when it runs."""
    return Sockets(
        name,
        inputs,
        outputs,
        frozenset({FINISHED}),
        frozenset({RUN}),
        frozenset({("do", RUN)}),
        frozenset({("event", FINISHED), *(("out", o) for o in outputs)}),
    )


def widget_sockets(
    name: str | Message, params: dict[str, str], outputs: dict[str, str], events: dict[str, bool]
) -> Sockets:
    """A widget: its parameters, outputs and events (`events`: whether a data source's run
    finishing is it, rather than a control's, which only the viewer causes), and Refresh. Its
    parameters and Refresh can change any output and run any data source."""
    return Sockets(
        name,
        params,
        outputs,
        frozenset(events),
        frozenset({REFRESH}),
        frozenset({("do", REFRESH), *(("in", i) for i in params)}),
        frozenset(
            {*(("out", o) for o in outputs), *(("event", e) for e, run in events.items() if run)}
        ),
    )


def area_sockets(name: str | Message, d: EditorSockets) -> Sockets:
    """An area widget: what its editor's descriptor declares. Anything set or asked of it can
    change what it gives."""
    return Sockets(
        name,
        d.inputs,
        d.outputs,
        frozenset(),
        frozenset(d.actions),
        frozenset({*(("in", i) for i in d.inputs), *(("do", a) for a in d.actions)}),
        frozenset(("out", o) for o in d.outputs),
    )


# An end of a wire: a placement id, its side (in, out, event, do, or its own hub) and a socket.
End = tuple[str, str, str]


def _wires(pid: str, bindings: dict[str, Binding], actions: list[Action]) -> Iterator[tuple]:
    """A placement's wires, each as a key that says all of it, for telling new from saved."""
    for i, b in bindings.items():
        yield ("bind", pid, i, b.placement, b.output, b.param)
    for a in actions:
        yield ("act", pid, a.model_dump_json())


def check(
    placements: list[Any],
    before: list[Any],
    sockets: Callable[[Any], Sockets],
    params: dict[str, str] | None = None,
    restored: bool = False,
) -> None:
    """Refuse a wire added to `placements` (what was saved is `before`) that reaches nothing or
    whose types don't convert, and one that makes the wiring loop. `sockets` says what a
    placement offers, and `params` the dashboard's parameters' types. A parameter is given from
    outside, so a wire from one never loops. With `restored`, the wires are put back as they
    were saved, so only loops are refused. Only the placements new wires reach are asked what
    they offer: those a wire added names, and those the walk for loops passes through."""
    given = Sockets(Message("the dashboard"), outputs=dict(params or {}))
    by_id = {p.id: p for p in placements}
    seen: dict[str, Sockets] = {}

    def of(pid: str) -> Sockets:
        if pid not in seen:
            seen[pid] = sockets(by_id[pid]) if pid in by_id else Sockets(pid)
        return seen[pid]

    saved = {w for p in before for w in _wires(p.id, p.bindings, p.actions)}
    edges: dict[End, list[End]] = {}
    added: list[tuple[End, End, str, str]] = []

    def link(u: End, v: End, new: bool, a: str, b: str) -> None:
        edges.setdefault(u, []).append(v)
        if new:
            added.append((u, v, a, b))

    for p in placements:
        for i, b in p.bindings.items():
            new = ("bind", p.id, i, b.placement, b.output, b.param) not in saved
            if b.kind == "param":
                if new and not restored:
                    _check_value(of(p.id), i, given, b.param or "")
                continue
            src = b.placement or ""
            if new and not restored:
                _check_value(of(p.id), i, of(src), b.output or "")
            link((src, "out", b.output or ""), (p.id, "in", i), new, src, p.id)
        for a in p.actions:
            new = ("act", p.id, a.model_dump_json()) not in saved
            if new and not restored:
                _check_action(of(p.id), of(a.placement), a, of, given)
            to = (a.placement, "do", a.do) if a.do is not None else (a.placement, "in", a.input)
            link((p.id, "event", a.event), (to[0], to[1], to[2] or ""), new, p.id, a.placement)

    def onward(end: End) -> Iterator[End]:
        # The wires from an end, and through its placement: what's set or asked of it changes
        # what it gives.
        yield from edges.get(end, ())
        pid, side, socket = end
        mine = of(pid)
        if side == "hub":
            for e in mine.effects:
                yield (pid, *e)
        elif (side, socket) in mine.causes:
            yield (pid, "hub", "")

    for u, v, a, b in added:
        if _reaches(onward, v, u):
            raise Wrong(
                "wiring “{source}” to “{target}” loops back on itself",
                source=of(a).name,
                target=of(b).name,
            )


def _check_action(
    mine: Sockets, there: Sockets, a: Action, of: Callable[[str], Sockets], given: Sockets
) -> None:
    if a.event not in mine.events:
        raise Wrong("“{name}” has no event {event}", name=mine.name, event=a.event)
    if a.do is not None and a.do not in there.actions:
        raise Wrong("“{name}” can't {action}", name=there.name, action=a.do)
    if a.input is not None:
        v = a.value
        if v is not None and v.kind == "placement":
            _check_value(there, a.input, of(v.placement or ""), v.output or "")
        elif v is not None and v.kind == "param":
            _check_value(there, a.input, given, v.param or "")
        elif a.input not in there.inputs:
            raise Wrong("“{name}” has no input {input}", name=there.name, input=a.input)


def _check_value(into: Sockets, socket: str, src: Sockets, output: str) -> None:
    if socket not in into.inputs:
        raise Wrong("“{name}” has no input {input}", name=into.name, input=socket)
    if output not in src.outputs:
        raise Wrong("“{name}” has no output {output}", name=src.name, output=output)
    if not can_convert(src.outputs[output], into.inputs[socket]):
        raise Wrong(
            "“{source}”'s {output} can't be converted to “{target}”'s {input}",
            source=src.name,
            output=output,
            target=into.name,
            input=socket,
        )


def _reaches(onward: Callable[[End], Iterator[End]], start: End, goal: End) -> bool:
    """Whether `goal` is reached from `start` along the wires, walked with a stack."""
    stack = [start]
    seen = {start}
    while stack:
        end = stack.pop()
        if end == goal:
            return True
        for nxt in onward(end):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return False


def loop_in(
    placements: list[Any], sockets: Callable[[Any], Sockets], params: dict[str, str] | None = None
) -> Wrong | None:
    """The first wire that makes a saved dashboard's wiring loop, or None. Wires are checked for
    loops as they're added, but a widget's interface can change afterwards (an event or an input
    that now reads its own result), so the saved ones are checked again, all as new, for loops
    only."""
    try:
        check(placements, [], sockets, params, restored=True)
    except Wrong as e:
        return e
    return None
