"""A model's tool-call arguments, checked and converted to what the tool's inputs take, and the
hints a linked input takes from the number input it feeds."""

from __future__ import annotations

import contextlib
import difflib
import json
from typing import TYPE_CHECKING, Any

from ..document import Workflow
from ..messages import Message
from .params import Param
from .tools import Tool

if TYPE_CHECKING:
    from ..registry import Registry


def json_args(value: Any) -> dict[str, Any]:
    """A tool call's arguments as an object (some models send them as a JSON string). Arguments
    that aren't one are `broken_arguments`, which the call is failed with before this is asked."""
    if isinstance(value, str):
        try:
            value = json.loads(value) if value.strip() else {}
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def broken_arguments(value: Any) -> Message | None:
    """Why a call's arguments aren't an object of values by name: JSON text that doesn't parse
    (cut off, or not JSON at all), or a list or a single value. Read as none, the call would be
    asked about with nothing shown and run with its defaults, which isn't what the model meant
    (docs/ai/tools/nodes-as-tools.md). None for an object, or nothing at all."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError as e:
            return Message(
                "The arguments aren't valid JSON ({error}), so nothing was done. Give them as a "
                "JSON object of values by name.",
                error=str(e),
            )
    if isinstance(value, dict):
        return None
    if isinstance(value, list):
        return Message(
            "The arguments are a list, not an object, so nothing was done. Give them as a JSON "
            "object of values by name."
        )
    return Message(
        "The arguments are a single value, not an object, so nothing was done. Give them as a "
        "JSON object of values by name."
    )


def argument(p: Param, value: Any) -> Any:
    """A model's argument for a parameter: for a JSON one (HTTP Request's Headers, Run Command's
    Arguments), an object or a list written as JSON text read as one, as models often write
    them. Text that isn't JSON stays text."""
    if p.type == "json" and isinstance(value, str) and value.strip()[:1] in ("{", "["):
        with contextlib.suppress(ValueError):
            return json.loads(value)
    return value


def plural_arguments(tool: Tool, args: dict[str, Any]) -> dict[str, Any]:
    """The arguments, with one the tool doesn't take read as the input whose name is it with an
    "s" added or taken off: models write Create Automation's `trigger` for `triggers` even after
    being told (N1). Not when that input is given too."""
    taken = {p.name for p in tool.params}
    named = dict(args)
    for k in args:
        if k in taken:
            continue
        other = k[:-1] if k.endswith("s") else k + "s"
        if other in taken and other not in named:
            named[other] = named.pop(k)
    return named


def unknown_arguments(tool: Tool, args: dict[str, Any]) -> Message | None:
    """Why a call's arguments don't fit its tool: those it doesn't take, which would otherwise be
    dropped without a word (a model gave Create Task `due_date`), with the nearest it does take
    when one is close, a sentence each. None when they fit; a null or empty value asks for
    nothing, so it counts as left out, as it does for the tool's own."""
    taken = [p.name for p in tool.params]
    wrong = [k for k, v in args.items() if k not in taken and v not in (None, "", [], {})]
    if not wrong:
        return None
    near = {w: close[0] for w in wrong if (close := difflib.get_close_matches(w, taken, 1, 0.6))}
    said = [
        Message(
            "{tool} has no {names}, so nothing was done.",
            tool=tool.label,
            names=", ".join(repr(w) for w in wrong),
        ),
        *(
            Message("Did you mean {near} for {wrong}?", near=repr(near[w]), wrong=repr(w))
            for w in wrong
            if w in near
        ),
        Message("It takes: {names}.", names=", ".join(taken))
        if taken
        else Message("It takes nothing."),
    ]
    out = said[-1]
    for one in reversed(said[:-1]):
        out = Message("{sentence} {more}", sentence=one, more=out)
    return out


def missing_arguments(tool: Tool, args: dict[str, Any]) -> Message | None:
    """Why a call can't be made without what its tool requires. A workflow tool's required
    inputs, those its schema lists (left out or null): run without one, it works on nothing and
    says it succeeded. And an object a tool requires: an Update tool's Changes, when no field
    was picked (tools.py), left out or empty would change nothing and say it was done. None
    when all are given."""
    workflow = tool.kind == "workflow"
    missing = [
        p.name
        for p in tool.params
        if not p.optional
        and (
            (p.object and not args.get(p.name))
            or (workflow and p.default in (None, "") and args.get(p.name) is None)
        )
    ]
    if not missing:
        return None
    return Message(
        "{tool} needs {names}, so nothing was done.",
        tool=tool.label,
        names=", ".join(repr(n) for n in missing),
    )


# ── Widget hints ──────────────────────────────────────────────────────────────


# A number input's limits, which an input linked to it takes as hints.
NUMBER_LIMITS = ("min", "max", "soft_min", "soft_max", "step")


def input_hints(wf: Workflow, registry: Registry) -> dict[str, dict[str, Any]]:
    """How each of a workflow's inputs should be edited, from the node inputs it's linked to
    inside: suggestions, a menu's options, multi-line text, a path, a number's limits, the
    connections that use a model's setting. The first
    input to offer each wins, as in the node editor's `widgetHints`; reroutes and group
    instances are followed with a stack. For the agent form and other places a workflow's inputs
    are set outside a graph."""
    out: dict[str, dict[str, Any]] = {}
    root = wf.groups.get(wf.root)
    if root is None:
        return out
    for sock in root.interface.inputs:
        hints: dict[str, Any] = {}
        stack = [(wf.root, sock.id)]
        seen: set[tuple[str, str]] = set()
        while stack:
            gid, sid = stack.pop()
            if (gid, sid) in seen:
                continue
            seen.add((gid, sid))
            g = wf.groups.get(gid)
            if g is None:
                continue
            nodes = {n.id: n for n in g.nodes}
            sources = [
                (n.id, sid)
                for n in g.nodes
                if (spec := registry.nodes.get(n.type)) and spec.kind == "group_input"
            ]
            visited: set[str] = set()
            while sources:
                node_id, out_id = sources.pop()
                for lk in g.links:
                    if lk.from_ != (node_id, out_id):
                        continue
                    target = nodes.get(lk.to[0])
                    spec = registry.nodes.get(target.type) if target else None
                    if target is None or spec is None:
                        continue
                    if spec.kind == "reroute" and target.id not in visited:
                        visited.add(target.id)
                        sources.append((target.id, spec.outputs[0].id if spec.outputs else ""))
                    elif spec.kind == "group" and target.group:
                        stack.append((target.group, lk.to[1]))
                    else:
                        fields = [f for lst in spec.items for f in lst.fields]
                        inp = next((i for i in [*spec.inputs, *fields] if i.id == lk.to[1]), None)
                        if inp is None:
                            continue
                        if inp.suggest:
                            hints.setdefault("suggest", inp.suggest)
                        options = inp.options
                        if (menu := registry.menu_list(spec, inp.id)) is not None:
                            its = target.items.get(menu.id, [])
                            options = [{"value": it.id, "label": it.name} for it in its]
                        if options:
                            hints.setdefault("options", options)
                        if inp.multiline:
                            hints["multiline"] = True
                        if inp.subtype and "subtype" not in hints:
                            hints["subtype"] = inp.subtype
                            if inp.picture:
                                hints["picture"] = inp.picture
                        if inp.connections is not None:
                            hints.setdefault("connections", list(inp.connections))
                        for limit in NUMBER_LIMITS:
                            if (v := getattr(inp, limit)) is not None:
                                hints.setdefault(limit, v)
        if hints:
            out[sock.id] = hints
    return out
