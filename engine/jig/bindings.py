"""Bindings (docs/editors/layout-editor/interface-and-bindings.md#bindings): where a value comes
from, one model for everything that sets a workflow's inputs or a component's properties. A widget's
properties and data sources bind to typed values, its parameters, data sources' outputs and
controls, and its properties to a data source's menu options too; an
automation's or a task's inputs to typed values and the fields of the event that started it
(docs/automation/automations.md#inputs). The source is named by kind and stable ids, never
assumed to be nearby, so wiring widgets together on a dashboard
(docs/editors/dashboard/apps.md) adds a kind: another placement's output."""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any, Literal

from pydantic import BaseModel, SerializerFunctionWrapHandler, model_serializer, model_validator

from .messages import Listed, Message, Wrong

Kind = Literal["static", "param", "output", "options", "control", "event", "placement", "item"]

# The fields each kind uses.
FIELDS: dict[str, tuple[str, ...]] = {
    "static": ("value",),
    "param": ("param",),
    "output": ("source", "output"),
    # The options of one of a data source's menu inputs (`input`), known without a run.
    "options": ("source", "input"),
    "control": ("component",),
    "event": ("field",),
    "placement": ("placement", "output"),
    # The item a Repeat shows its components for: a field of it (`field`, matched by name), or
    # with none the item itself
    # (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item).
    "item": ("field",),
}

# Kinds whose fields may all be left out: a static's value, an item's field.
OPTIONAL = ("static", "item")
# The fields a kind keeps when they're set, but needn't have: a control's `equals`, which makes
# its value a yes or no (docs/editors/layout-editor/layout.md#visible).
OPTIONAL_FIELDS: dict[str, tuple[str, ...]] = {"control": ("equals",)}

# What runs on its own (an automation, a task) can bind to: there's no screen to read.
UNATTENDED = ("static", "event")


class Binding(BaseModel):
    kind: Kind = "static"
    # static: the value itself.
    value: Any = None
    # param: one of the widget's parameters.
    param: str | None = None
    # output: an output (`output`, a socket id) of a data source's last run (`source`).
    source: str | None = None
    output: str | None = None
    # options: a menu input (`input`, a socket id) of a data source (`source`), its options.
    input: str | None = None
    # control: the current value of a control component; with `equals`, whether it's that value
    # (or a list holding it), a yes or no for a Visible.
    component: str | None = None
    equals: str | None = None
    # event: a field of the event data that started the run (`time`, a task's `title`).
    field: str | None = None
    # placement: an output (`output`, a socket id) of another placement on the same dashboard.
    placement: str | None = None

    @model_validator(mode="after")
    def _complete(self) -> Binding:
        need = () if self.kind in OPTIONAL else FIELDS[self.kind]
        missing = [k for k in need if not getattr(self, k)]
        if missing:
            raise Wrong(
                "a {kind} binding needs {fields}", kind=self.kind, fields=", ".join(missing)
            )
        return self

    @model_serializer(mode="wrap")
    def _own(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        # Only the fields its kind uses, so documents stay readable.
        out = handler(self)
        kept = {k: out[k] for k in OPTIONAL_FIELDS.get(self.kind, ()) if out[k] is not None}
        return {"kind": out["kind"], **{k: out[k] for k in FIELDS[self.kind]}, **kept}


def _evened(v: Any) -> Any:
    """`v` with each whole float inside its dicts and lists made an int, as the editor's JSON
    writes 1.0 as `1`. A copy made with a stack, whatever its depth."""

    def fresh(x: Any) -> Any:
        return {} if isinstance(x, dict) else [] if isinstance(x, list) else x

    def one(x: Any) -> Any:
        return int(x) if isinstance(x, float) and x.is_integer() else x

    root = fresh(v)
    if root is v:
        return one(v)
    todo = [(v, root)]
    while todo:
        src, dst = todo.pop()
        for k, x in src.items() if isinstance(src, dict) else enumerate(src):
            y = fresh(x)
            if y is not x:
                todo.append((x, y))
            else:
                y = one(x)
            if isinstance(dst, dict):
                dst[k] = y
            else:
                dst.append(y)
    return root


def _text(v: Any) -> str:
    """A value as text, as the editor's `String()` gives it: `true`, `2` for 2.0, JSON else."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (dict, list)):
        return json.dumps(_evened(v), separators=(",", ":"), ensure_ascii=False)
    return str(v)


def control_is(value: Any, equals: str) -> bool:
    """Whether a control's value is `equals`: the value as text, or one of a list's. The twin of
    the editor's `controlIs` (`src/lib/graph/bindings.ts`)."""
    if isinstance(value, list):
        return any(_text(v) == equals for v in value)
    return _text(value) == equals


def only(bindings: Iterable[Binding], kinds: Iterable[str], where: Message) -> None:
    """Refuse bindings of kinds that can't be resolved `where` they're used."""
    allowed = tuple(kinds)
    for b in bindings:
        if b.kind not in allowed:
            raise Wrong(
                "{where} can't bind to a {kind}: only {kinds}",
                where=where,
                kind=b.kind,
                kinds=Listed(allowed, either=True),
            )


def unattended(bindings: dict[str, Binding], event: dict[str, Any]) -> dict[str, Any]:
    """Input values from typed values and the event's fields. An unset value, or a field the
    event doesn't have, is left out, so the input keeps its default."""
    out: dict[str, Any] = {}
    for sid, b in bindings.items():
        v = event.get(b.field or "") if b.kind == "event" else b.value
        if v is not None:
            out[sid] = v
    return out
