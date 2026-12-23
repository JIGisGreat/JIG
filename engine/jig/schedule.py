"""What a run has demanded as it goes (docs/graph/execution/running.md#lazy-inputs), for the
executor: which nodes wait for which, which are ready, and which nothing left to run can pull.

A node is demanded when something running needs it: a root, an eager input of a demanded node,
or a lazy input its node's `needs()` asked for. A node may have `needs()` asked again as what it
pulled arrives, until it asks for nothing new; the node is then decided. A link is cut when its
node decided not to pull it, or when its node can no longer run; a node not demanded whose links
out are all cut can no longer run either. The executor runs what's ready; this keeps the books.
"""

from __future__ import annotations

import heapq
from collections.abc import Iterable

from .calls import lazy_inputs, observed_outputs
from .compiler import Plan


class Schedule:
    def __init__(self, plan: Plan):
        self.nodes = plan.nodes
        self.place = {p: k for k, p in enumerate(plan.order)}
        self.lazy = {p: lazy_inputs(n) for p, n in self.nodes.items()}
        # Each node's links out: (the node they go to, its input's key, this node's output).
        self.links: dict[str, list[tuple[str, str, str]]] = {}
        for p, n in self.nodes.items():
            for k, s in n.inputs.items():
                if s.kind == "ref":
                    self.links.setdefault(s.node, []).append((p, k, s.output))
        self.uncut = {p: len(self.links.get(p, ())) for p in self.nodes}
        self.cut: set[tuple[str, str]] = set()
        self.observed = observed_outputs(plan)
        self.done: set[str] = set()
        # Demanded nodes, each with what it waits for: its eager inputs' nodes, then once those
        # are done, the nodes of the lazy inputs it pulled.
        self.waiting: dict[str, set[str]] = {}
        self.pulled: dict[str, set[str]] = {}
        self.decided: set[str] = set()  # `needs()` asked for nothing new: it runs once ready
        self._unreported: list[str] = []  # can no longer run, and not yet taken by `newly_skipped`
        self._ready: list[tuple[int, str]] = []  # a heap, in run order

    def demand(self, paths: Iterable[str]) -> None:
        stack = list(paths)
        while stack:
            p = stack.pop()
            if p in self.waiting:
                continue
            refs = self.nodes[p].inputs.items()
            lazy = self.lazy[p]
            self.waiting[p] = {s.node for k, s in refs if s.kind == "ref" and k not in lazy}
            self.waiting[p] -= self.done
            stack.extend(self.waiting[p])
            if not self.waiting[p]:
                heapq.heappush(self._ready, (self.place[p], p))

    def pop(self) -> str | None:
        """The next demanded node whose inputs are done, in run order."""
        return heapq.heappop(self._ready)[1] if self._ready else None

    def decide(self, p: str, asked: set[str], again: bool = False) -> bool:
        """Note the lazy inputs `p`'s `needs()` asked for, once what it waits for is done, and
        demand those it hadn't pulled. True if it waits for them, and is ready again once they're
        done. It's decided, and the links it left cut, once it asks for nothing new, or at once
        unless `needs()` is asked `again` (`Node.needs_again`)."""
        had = self.pulled.setdefault(p, set())
        new = asked - had
        had |= new
        if not new or not again:
            self.decided.add(p)
            self._cut([(p, k) for k in self.lazy[p] if k not in had])
        refs = (self.nodes[p].inputs[k] for k in new)
        self.waiting[p] = {s.node for s in refs if s.kind == "ref"} - self.done
        self.demand(self.waiting[p])
        return bool(self.waiting[p])

    def finish(self, p: str) -> None:
        self.done.add(p)
        for q, _, _ in self.links.get(p, ()):
            if p in self.waiting.get(q, ()):
                self.waiting[q].discard(p)
                if not self.waiting[q]:
                    heapq.heappush(self._ready, (self.place[q], q))

    def required(self, p: str) -> frozenset[str]:
        """The outputs of `p` the run may still use: through a link not cut, or watched or
        returned (docs/graph/nodes/special-sockets.md#on-demand-outputs)."""
        linked = {o for q, k, o in self.links.get(p, ()) if (q, k) not in self.cut}
        return frozenset(linked | self.observed.get(p, set()))

    def newly_skipped(self) -> list[str]:
        """The nodes found since the last call that nothing left to run can pull."""
        found = sorted(self._unreported)
        self._unreported.clear()
        return found

    def _cut(self, links: list[tuple[str, str]]) -> None:
        """Cut links, and with them every node they leave with nothing to pull it."""
        stack = links
        while stack:
            q, k = stack.pop()
            src = self.nodes[q].inputs[k]
            # A node outside a zone's body has run before its passes (zone_runner.py).
            if src.kind != "ref" or (q, k) in self.cut or src.node not in self.nodes:
                continue
            self.cut.add((q, k))
            self.uncut[src.node] -= 1
            if not self.uncut[src.node] and src.node not in self.waiting:
                self._unreported.append(src.node)
                stack.extend((src.node, key) for key in self.nodes[src.node].inputs)
