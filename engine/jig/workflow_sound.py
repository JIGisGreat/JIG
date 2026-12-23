"""What a workflow mustn't be saved with, whoever saves it (the editor's Ctrl+S, an agent, Save
Workflow): ids the editor draws and the runs address by, said twice, and a group that contains
itself. Each is something that locks the editor out of the document or stops every run of it, so
it's refused when it's written rather than found on opening. Walks use explicit stacks."""

from __future__ import annotations

from collections.abc import Callable

from .document import Group, Workflow
from .library import is_linked, parse_key

Key = tuple[str, str]


def duplicates(wf: Workflow) -> list[tuple[str, str, str]]:
    """(group id, what, the id) for each node id and interface socket id a group has twice."""
    out: list[tuple[str, str, str]] = []
    for gid, g in wf.groups.items():
        for what, ids in (
            ("node", [n.id for n in g.nodes]),
            ("input socket", [s.id for s in g.interface.inputs]),
            ("output socket", [s.id for s in g.interface.outputs]),
        ):
            seen: set[str] = set()
            for i in ids:
                if i in seen and (gid, what, i) not in out:
                    out.append((gid, what, i))
                seen.add(i)
    return out


def contains_itself(wf: Workflow, load: Callable[[str], Workflow | None]) -> str | None:
    """The name of a group of `wf` that contains itself, directly or through other groups and
    other saved workflows' (`load` reads those; `wf` is read as it's now, not as it was saved).
    A cycle among other workflows that doesn't pass through `wf` isn't this save's."""

    def group(key: Key) -> Group | None:
        src = wf if key[0] == wf.id else load(key[0])
        return src.groups.get(key[1]) if src else None

    def children(key: Key) -> list[Key]:
        g = group(key)
        if g is None or g.link is not None:
            return []
        out: list[Key] = []
        for n in g.nodes:
            if not n.group:
                continue
            ref = parse_key(n.group)
            if ref:
                out.append(ref)
            elif not is_linked(n.group):
                out.append((key[0], n.group))
        return out

    state: dict[Key, int] = {}  # 1 = on the stack, 2 = done
    for gid, g in wf.groups.items():
        start = (wf.id, gid)
        if g.link is not None or start in state:
            continue
        state[start] = 1
        stack = [(start, iter(children(start)))]
        while stack:
            at, kids = stack[-1]
            kid = next(kids, None)
            if kid is None:
                state[at] = 2
                stack.pop()
            elif state.get(kid) == 1:
                on = [k for k, _ in stack]
                if any(k[0] == wf.id for k in on[on.index(kid) :]):
                    found = group(kid)
                    return (found.name if found and found.name else kid[1]) if found else kid[1]
            elif kid not in state:
                state[kid] = 1
                stack.append((kid, iter(children(kid))))
    return None
