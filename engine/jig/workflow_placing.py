"""Nodes written without a position placed (docs/ai/building-workflows.md#placing): in columns
from what feeds them, left to right as a graph is built by hand, each beside what feeds it and
never over another, a frame's nodes together as a block. Positions given are kept. The engine
doesn't draw nodes, so their sizes are the editor's as near as it can tell (`_size`)."""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from typing import Any

from .compiler.plan import fixed_sockets
from .compiler.sockets import NodeSockets
from .document import Group, NodeInstance, Workflow
from .registry import Registry

# The editor's sizes at scale 1 (`--ne-node-width`, `--ne-row-height`, `FRAME_SIZE`, and as
# measured in it), in the document's units: a node's width, a socket's row, its header and the
# space under its rows, a text area's row, a link's slot in a multi-input and a Preview's fold.
WIDTH = 176
ROW = 24
HEADER = 46
TALL = 96
SLOT = 16
FOLD = 88
REROUTE = 16
FRAME = (240, 160)
# Room round a block's nodes for its frame: the editor's 16 at the sides and below, and its label
# above, rounded up to the grid.
EDGE = (20, 40)
# Space between columns, and between nodes in one; places are on a grid this fine.
GAP_X = 84  # a column every 260, on the grid
GAP_Y = 40
GRID = 20


@dataclass
class _Box:
    x: float
    y: float
    w: float
    h: float


def unplaced(doc: dict[str, Any]) -> set[tuple[str, str]]:
    """The nodes a document gives no position, by group and node id."""
    out = set()
    for gid, g in (doc.get("groups") or {}).items():
        for n in (g.get("nodes") or []) if isinstance(g, dict) else []:
            if isinstance(n, dict) and "position" not in n and isinstance(n.get("id"), str):
                out.add((gid, n["id"]))
    return out


def placed(wf: Workflow, missing: set[tuple[str, str]], reg: Registry) -> Workflow:
    """`wf` with the nodes in `missing` placed, group by group."""
    if not missing:
        return wf
    sockets = NodeSockets(wf, reg)
    groups = dict(wf.groups)
    for gid, g in wf.groups.items():
        ids = {nid for (mg, nid) in missing if mg == gid}
        if ids:
            groups[gid] = _place_group(gid, g, ids, reg, sockets)
    return wf.model_copy(update={"groups": groups})


def _size(
    gid: str, n: NodeInstance, reg: Registry, sockets: NodeSockets, into: dict[str, int]
) -> tuple[float, float]:
    """How big the editor draws `n` (as measured in it at scale 1): its header, a row per socket
    and property, a text area for a multi-line input with nothing linked into it, a multi-input
    as tall as its links, Group Input's and Output's empty socket, a Preview's fold, and a row
    for each panel's header, its inputs only while it's open
    (docs/graph/nodes/menus-and-panels.md#panels). `into` counts the links into each of its
    inputs."""
    spec = reg.nodes.get(n.type)
    width = n.ui.get("width")
    w = float(width) if isinstance(width, int | float) else WIDTH
    if spec is None:
        return w, HEADER + ROW * max(1, len(n.values))
    if spec.kind == "reroute":
        return REROUTE, REROUTE
    if spec.kind == "frame":
        height = n.ui.get("height")
        h = float(height) if isinstance(height, int | float) and height else FRAME[1]
        return (w if isinstance(width, int | float) and width else FRAME[0]), h
    if n.ui.get("collapsed"):
        return w, HEADER
    has = sockets.of(gid, n) or (set(), set())
    h = HEADER + ROW * (len(has[1]) + len(spec.properties))
    fields = {i.id: i for i in spec.inputs}
    toggles = {p.toggle for p in spec.panels}
    opened = n.ui.get("panels")
    opened = opened if isinstance(opened, dict) else {}
    # An item list's items are in its panel (docs/graph/nodes/menus-and-panels.md#panels).
    listed = {it.id: lst.panel for lst in spec.items for it in n.items.get(lst.id, [])}
    headed: set[str] = set()
    for sid in has[0]:
        field = fields.get(sid)
        panel = field.panel if field is not None else listed.get(sid)
        if panel is not None:
            if panel not in headed:
                headed.add(panel)
                h += ROW
            if sid in toggles or not opened.get(panel):
                continue  # drawn in the header
        if field is not None and field.multi:
            h += max(ROW, into.get(sid, 0) * SLOT + 4)
        elif field is not None and field.multiline and not into.get(sid):
            h += TALL
        else:
            h += ROW
    # A panel holding a list is drawn for its Add row even with nothing else in it.
    h += ROW * len({lst.panel for lst in spec.items if lst.panel} - headed)
    if spec.kind in ("group_input", "group_output") and not fixed_sockets(spec):
        h += ROW  # the empty socket a link makes a new one from
    if spec.kind == "preview":
        h += FOLD
    return w, h


def _place_group(gid: str, g: Group, ids: set[str], reg: Registry, sockets: NodeSockets) -> Group:
    nodes = {n.id: n for n in g.nodes}
    links = [(lk.from_[0], lk.to[0]) for lk in g.links]
    links = [(a, b) for a, b in links if a in nodes and b in nodes and a != b]
    into: dict[str, dict[str, int]] = {nid: {} for nid in nodes}
    for lk in g.links:
        if lk.to[0] in into:
            counts = into[lk.to[0]]
            counts[lk.to[1]] = counts.get(lk.to[1], 0) + 1
    boxes: dict[str, _Box] = {}
    for nid, n in nodes.items():
        w, h = _size(gid, n, reg, sockets, into[nid])
        boxes[nid] = _Box(n.position[0], n.position[1], w, h)
    f = _Frames(nodes, ids, reg)
    # Each block laid out on its own, inner ones first, and sized as its frame will be.
    level: dict[str | None, list[tuple[str, str]]] = {None: []}
    for a, b in links:
        block = next((x for x in f.chains[a] if x in f.blocks and x in f.chains[b]), None)
        if block is None:
            level[None].append((f.top(a), f.top(b)))
        else:
            level.setdefault(block, []).append((f.child(a, block), f.child(b, block)))
    for block in f.inside_out:
        kids = f.kids[block]
        _columns(kids, kids, level.get(block, []), boxes, [], f)
        x, y = min(boxes[k].x for k in kids), min(boxes[k].y for k in kids)
        w = max(boxes[k].x + boxes[k].w for k in kids) - x
        h = max(boxes[k].y + boxes[k].h for k in kids) - y
        boxes[block] = _Box(x - EDGE[0], y - EDGE[1], w + 2 * EDGE[0], h + EDGE[0] + EDGE[1])
    # Then the group's, a block as one box. A frame placed already with nodes in it fits around
    # them wherever it's put, so it's no obstacle; nor is one with nodes of both kinds.
    units = list(dict.fromkeys(f.top(nid) for nid in nodes))
    held = {nid for nid in units if nid in f.kids and nid not in f.blocks}
    todo = [u for u in units if (u in ids or u in f.blocks) and u not in held]
    kept = [boxes[u] for u in units if u not in ids and u not in held]
    _columns(units, todo, level[None], boxes, kept, f)
    moved = set(todo)
    for block in todo:
        if block in f.blocks:
            moved |= f.within(block)
    out = [
        n.model_copy(update={"position": (boxes[n.id].x, boxes[n.id].y)}) if n.id in moved else n
        for n in g.nodes
    ]
    return g.model_copy(update={"nodes": out})


class _Frames:
    """A group's frames: which node each is in (`chains`, its frames from the nearest out), and
    the blocks, frames whose nodes all need a place, inner frames' too, placed together."""

    def __init__(self, nodes: dict[str, NodeInstance], ids: set[str], reg: Registry) -> None:
        frames = {nid for nid, n in nodes.items() if _kind(reg, n) == "frame"}
        parent = {nid: n.parent for nid, n in nodes.items() if n.parent in frames}
        self.kids: dict[str, list[str]] = {}
        for nid, p in parent.items():
            self.kids.setdefault(p, []).append(nid)
        self.chains: dict[str, list[str]] = {}
        for nid in nodes:
            chain, seen, p = [], {nid}, parent.get(nid)
            while p is not None and p not in seen:  # a loop of frames ends where it's met
                chain.append(p)
                seen.add(p)
                p = parent.get(p)
            self.chains[nid] = chain
        self.blocks: set[str] = set()
        self.inside_out: list[str] = []
        for fid in sorted(self.kids, key=lambda x: -len(self.chains[x])):
            if all(k in self.blocks if k in self.kids else k in ids for k in self.kids[fid]):
                self.blocks.add(fid)
                self.inside_out.append(fid)

    def top(self, nid: str) -> str:
        """What `nid` is placed as in the group: its outermost block, else itself."""
        return next((x for x in reversed(self.chains[nid]) if x in self.blocks), nid)

    def child(self, nid: str, block: str) -> str:
        """What `nid` is placed as in `block`: itself or its frame among the block's nodes."""
        chain = [nid, *self.chains[nid]]
        return chain[chain.index(block) - 1]

    def within(self, block: str) -> set[str]:
        out: set[str] = set()
        stack = [block]
        while stack:
            for k in self.kids.get(stack.pop(), []):
                out.add(k)
                stack.append(k)
        return out


def _kind(reg: Registry, n: NodeInstance) -> str | None:
    spec = reg.nodes.get(n.type)
    return spec.kind if spec else None


def _columns(
    units: list[str],
    todo: list[str],
    links: list[tuple[str, str]],
    boxes: dict[str, _Box],
    kept: list[_Box],
    f: _Frames,
) -> None:
    """Places `todo`, of `units`, in columns by `links` between them, clear of `kept`; a block
    moves with the nodes in it."""
    feeders: dict[str, list[str]] = {u: [] for u in units}
    users: dict[str, list[str]] = {u: [] for u in units}
    for a, b in links:
        if a != b:
            feeders[b].append(a)
            users[a].append(b)
    wanted = set(todo)
    order = [u for u in _order(dict.fromkeys(units), feeders, users) if u in wanted]
    was = {u: (boxes[u].x, boxes[u].y) for u in order if u in f.blocks}
    left = min((b.x for b in kept), default=0.0)
    taken = _Taken(kept)
    for u in order:
        fed = [boxes[x] for x in feeders[u]]
        boxes[u].x = max((x.x + x.w + GAP_X for x in fed), default=left)
    # A node nothing feeds sits just before what it feeds, not at the far left.
    for u in reversed(order):
        if not feeders[u] and users[u]:
            right = min(boxes[x].x for x in users[u]) - GAP_X - boxes[u].w
            boxes[u].x = max(boxes[u].x, right)
    for u in order:
        b = boxes[u]
        b.x = _snap(b.x)
        fed = [boxes[x] for x in feeders[u] if x not in wanted or x in taken.ids]
        b.y = taken.free(b, _snap(sum(x.y for x in fed) / len(fed)) if fed else None)
        taken.add(u, b)
    for block, (x, y) in was.items():
        dx, dy = boxes[block].x - x, boxes[block].y - y
        for k in f.within(block):
            boxes[k].x += dx
            boxes[k].y += dy


def _order(nodes: dict, feeders: dict[str, list[str]], users: dict[str, list[str]]) -> list[str]:
    """Node ids with each after what feeds it, in the document's order otherwise; a node in a
    cycle (refused when run, but written) comes where its cycle is first met."""
    waiting = {nid: len(set(feeders[nid])) for nid in nodes}
    out: list[str] = []
    done: set[str] = set()
    for start in nodes:
        stack = [start] if start not in done and waiting[start] == 0 else []
        while stack:
            nid = stack.pop()
            if nid in done:
                continue
            done.add(nid)
            out.append(nid)
            for u in reversed(dict.fromkeys(users[nid])):
                waiting[u] -= 1
                if waiting[u] == 0:
                    stack.append(u)
    out += [nid for nid in nodes if nid not in done]
    return out


def _snap(v: float) -> float:
    return float(round(v / GRID) * GRID)


class _Taken:
    """Where nodes already are, by their tops, to find the first free place in a column."""

    def __init__(self, boxes: list[_Box]) -> None:
        self.boxes = sorted(boxes, key=lambda b: b.y)
        self.tops = [b.y for b in self.boxes]
        self.ids: set[str] = set()

    def add(self, nid: str, b: _Box) -> None:
        k = bisect.bisect(self.tops, b.y)
        self.tops.insert(k, b.y)
        self.boxes.insert(k, b)
        self.ids.add(nid)

    def free(self, b: _Box, want: float | None) -> float:
        """The highest place from `want` down where `b` is clear of every node beside it; with
        no `want`, below the lowest of them."""
        m = GAP_X / 2
        beside = [o for o in self.boxes if o.x < b.x + b.w + m and b.x < o.x + o.w + m]
        if want is None:
            low = max((o.y + o.h + GAP_Y for o in beside), default=0.0)
            return float(math.ceil(low / GRID) * GRID)
        y = want
        for o in beside:  # by their tops: once one is below, the rest are
            if o.y >= y + b.h + GAP_Y:
                break
            if o.y + o.h + GAP_Y > y:
                y = math.ceil((o.y + o.h + GAP_Y) / GRID) * GRID
        return y
