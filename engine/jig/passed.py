"""What a value passed in can't do (docs/ai/tools/approving.md): a tool goes
unasked only by a *Never Ask* set on its node or picked in a tools value, so one that arrives
through a link, or a group's or workflow's input, is Default when it runs. So is every *Never Ask*
inside content passed in that holds approvals (an agent's changes, a skill's tools, a workflow
document): what a model writes can't set one."""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .compiler import FlatNode

# What a tool entry is, and the approval that lets a model call it unasked.
TOOL_KINDS = ("node", "workflow", "agent", "category", "catalogue", "mcp")
NEVER = "never"
DEFAULT = "default"


def is_entry(v: Any) -> bool:
    """Whether a value is a tool entry, `{kind, ref, approval?, …}`."""
    return isinstance(v, dict) and v.get("kind") in TOOL_KINDS and isinstance(v.get("ref"), str)


def nevers(doc: Any) -> Iterator[tuple[dict[str, Any], str, str]]:
    """Every Never Ask in a document, at any depth, in order: a tool entry's approval, a Tool
    Approval, and a node's own value of either, as (the dict holding it, its key, the node's type
    or ""). One passed in (linked, or a group's or workflow's input) is Default when it runs
    (`Input.typed_only`), so these are all an import resets. Walked with a stack."""
    stack: list[tuple[Any, str]] = [(doc, "")]
    while stack:
        v, node = stack.pop()
        if isinstance(v, list):
            stack += [(x, "") for x in reversed(v)]
            continue
        if not isinstance(v, dict):
            continue
        own = str(v.get("type") or "") if isinstance(v.get("values"), dict) else ""
        later = []
        for k, x in v.items():
            approval = k == "approval" and (node or is_entry(v))
            if x == NEVER and (k == "tool_approval" or approval):
                yield v, k, node
            elif isinstance(x, (dict, list)):
                later.append((x, own if k == "values" else ""))
        stack += reversed(later)


def without_nevers(value: Any) -> Any:
    """A copy of a value with every Never Ask in it (`nevers`) made Default; the value itself when
    it has none."""
    if not isinstance(value, (dict, list)) or next(nevers(value), None) is None:
        return value
    value = copy.deepcopy(value)
    for holder, k, _ in list(nevers(value)):
        holder[k] = DEFAULT
    return value


def asking(value: Any) -> Any:
    """A tools value with its Never Ask entries made Default: what one made from a value of another
    type gives, as only a tools picker, or an approval set on its node, can let a tool go unasked
    (docs/ai/tools/approving.md)."""
    if not isinstance(value, list):
        return value
    never = [isinstance(v, dict) and v.get("approval") == NEVER for v in value]
    return [{**v, "approval": DEFAULT} if n else v for v, n in zip(value, never, strict=True)]


def passed_value(inp: Any, value: Any) -> Any:
    """A value an input takes passed in rather than set on its node: its default for one that
    counts only set there (an approval's Never Ask), and with every Never Ask inside it Default
    for one that holds approvals (`Input.approvals_inside`)."""
    if isinstance(value, str) and value in inp.typed_only:
        return inp.default
    return without_nevers(value) if getattr(inp, "approvals_inside", False) else value


def typed_only(node: FlatNode, kwargs: dict[str, Any]) -> None:
    """An input's value that counts only set on the node (an approval's Never Ask), passed
    in instead: its default, as for a field picked as a socket (Update Agent's). Content passed in
    that holds approvals has its Never Asks made Default."""

    def passed(sid: str) -> bool:
        src = node.inputs.get(sid)
        return src is not None and not src.own

    for inp in node.spec.inputs:
        if inp.id in kwargs and passed(inp.id):
            kwargs[inp.id] = passed_value(inp, kwargs[inp.id])
    for lst in node.spec.items:
        fields = {f.id: f for f in lst.fields}
        for sid, name in node.items.get(lst.id, []) if fields else []:
            if (f := fields.get(name)) and name in kwargs[lst.id] and passed(sid):
                kwargs[lst.id][name] = passed_value(f, kwargs[lst.id][name])


# What an approval a model writes can come to at most: asking once per chat.
ONCE = "once"


def _key(entry: dict[str, Any]) -> tuple[str, str]:
    return str(entry.get("kind")), str(entry.get("ref"))


# The tools an entry list resolves to, by tool key, each as its own approval and an entry that
# names just that tool (`operations/approvals.py`'s `capped_agent`).
Resolved = dict[str, tuple[str, dict[str, Any]]]


def capped(
    before: tuple[list[Any], str] | None,
    tools: list[Any],
    approval: str,
    preference: str,
    resolve: Callable[[list[Any]], Resolved],
) -> tuple[list[Any], str]:
    """An agent's tool entries and Tool Approval as a model's call writes them, asking at least
    once per chat wherever what it changed would otherwise go unasked, by what each tool comes to
    and not by the entries written: a Tool Approval it changed that comes to Never Ask through
    Preferences' (`preference`) is *Ask Once per Chat*, and so is each tool that comes to Never
    Ask now and didn't before (`before`: the entries and Tool Approval it had), through the
    agent's Tool Approval, Preferences', a category or a catalogue too. Such a tool's own entry
    is capped, or one is added for it, since an entry for one tool wins over a category's. So
    one approved change can't let a tool go unasked for good, by adding it, raising its
    approval, or taking away the entry that asked
    (docs/ai/tools/approving.md#never-ask-by-any-route)."""
    had_tools, had_approval = before if before is not None else ([], None)
    if approval != had_approval and (preference if approval == DEFAULT else approval) == NEVER:
        approval = ONCE

    def level(own: str, agent: str | None) -> str:
        if own != DEFAULT:
            return own
        return preference if agent in (None, DEFAULT) else agent

    had_entries = {
        (e.get("kind"), e.get("ref"), e.get("approval", DEFAULT)) for e in had_tools if is_entry(e)
    }
    out = list(tools)
    # An entry added or whose approval changed that brings in a tool at Never Ask asks once,
    # whatever it names (a category's, a catalogue's, a server's).
    for i, e in enumerate(out):
        if not is_entry(e) or (e["kind"], e["ref"], e.get("approval", DEFAULT)) in had_entries:
            continue
        if any(level(own, approval) == NEVER for own, _ in resolve([e]).values()):
            out[i] = {**e, "approval": ONCE}
    # Then every tool that comes to Never Ask now and didn't before, an entry taken away that
    # asked for it too, has an entry of its own that asks once.
    was = resolve(had_tools) if had_tools else {}
    for key, (own, entry) in resolve(out).items():
        if level(own, approval) != NEVER:
            continue
        if key in was and level(was[key][0], had_approval) == NEVER:
            continue  # it was the user's, and stays so
        direct = next(
            (i for i, e in enumerate(out) if is_entry(e) and _key(e) == _key(entry)), None
        )
        if direct is None:
            out.append({**entry, "approval": ONCE})
        else:
            out[direct] = {**out[direct], "approval": ONCE}
    return out, approval
