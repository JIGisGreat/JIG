"""Result cache (docs/graph/execution/caching-and-live-runs.md#caching).

A node's outputs are kept under a key made from its type, version and the values it ran
with (properties, inputs and items, after links are resolved and converted). Keying on the
values rather than on the graph means a node that isn't cached (it reads a file, say) still
lets everything downstream reuse its results when the value it produced hasn't changed.

Entries are stored as JSON, so every hit hands out a fresh copy that a node can't change
for later runs. Results that aren't JSON aren't cached. The cache is in memory, shared by
every workflow the engine runs, and drops the least recently used entries past its size: their
JSON and each file their references name, counted once however many entries name it, so a
Repeat zone's passes can't keep every pass's geometry (`file_size`, stat'ed when it's first named).

Only runs from the node editor use it: a run's `cache` mode is `reuse` (read and store),
`refresh` (run everything, store the new results) or `off` (neither), the default for runs
started anywhere else. Each entry remembers the workflows and node paths that stored or reused
it, so one workflow's results, or one node's, can be cleared, and the references its outputs
name (images, Media), whose files are kept while it is
(docs/graph/images/image-values.md#kept-while-used).
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, OrderedDict
from collections.abc import Callable
from typing import Any, Literal

from . import references
from .node import NodeSpec

DEFAULT_MAX_BYTES = 256 * 2**20

CacheMode = Literal["reuse", "refresh", "off"]
CACHE_MODES: tuple[CacheMode, ...] = ("reuse", "refresh", "off")


class ResultCache:
    def __init__(
        self,
        max_bytes: int = DEFAULT_MAX_BYTES,
        file_size: Callable[[str], int] | None = None,
    ) -> None:
        self.max_bytes = max_bytes
        # The size of the file a reference (`<kind>:<id>`) names, 0 for one the cache doesn't keep.
        self.file_size = file_size
        # The entries' JSON and streams, plus the files they name, each once.
        self.size = 0
        # key -> (outputs as JSON, streamed text by channel)
        self._entries: OrderedDict[str, tuple[str, dict[str, str]]] = OrderedDict()
        # key -> (workflow id, node path) pairs that stored or reused it
        self._tags: dict[str, set[tuple[str, str]]] = {}
        # key -> the references its outputs name, `<kind>:<id>`
        self._named: dict[str, set[str]] = {}
        # How many entries name each reference's id, for `naming`.
        self._ids: Counter[str] = Counter()
        # Each named reference's file size, while an entry names it, and how many do.
        self._files: dict[str, int] = {}
        self._refs: Counter[str] = Counter()

    def __len__(self) -> int:
        return len(self._entries)

    @staticmethod
    def key(spec: NodeSpec, values: dict[str, Any]) -> str | None:
        """The cache key for running `spec` with these keyword arguments, or None if a value
        isn't JSON (so the node can't be cached)."""
        try:
            data = json.dumps([spec.id, spec.version, values], ensure_ascii=False)
        except (TypeError, ValueError):
            return None
        return hashlib.sha256(data.encode()).hexdigest()

    def get(self, key: str) -> tuple[dict[str, Any], dict[str, str]] | None:
        entry = self._entries.get(key)
        if entry is None:
            return None
        self._entries.move_to_end(key)
        return json.loads(entry[0]), dict(entry[1])

    def put(self, key: str, outputs: dict[str, Any], streams: dict[str, str]) -> bool:
        try:
            data = json.dumps(outputs, ensure_ascii=False)
        except (TypeError, ValueError):
            return False
        self.discard(key)
        cost = len(data) + sum(len(t) for t in streams.values())
        if cost > self.max_bytes:
            return False
        self._entries[key] = (data, dict(streams))
        self.size += cost
        if found := references.refs_in(data):
            self._named[key] = found
            self._ids.update(r.split(":", 1)[1] for r in found)
            self._refs.update(found)
            for r in found:
                if r not in self._files:
                    self._files[r] = self.file_size(r) if self.file_size else 0
                    self.size += self._files[r]
        while self.size > self.max_bytes and self._entries:
            self.discard(next(iter(self._entries)))
        return key in self._entries

    def tag(self, key: str, workflow: str, path: str) -> None:
        """Remember that the node at `path` in `workflow` stored or reused this entry."""
        if key in self._entries:
            self._tags.setdefault(key, set()).add((workflow, path))

    def named(self, prefix: str) -> set[str]:
        """The ids of the references with `prefix` (`image:`) the entries' outputs name."""
        found = set().union(*self._named.values())
        return {r[len(prefix) :] for r in found if r.startswith(prefix)}

    def naming(self, ids: set[str]) -> set[str]:
        """Those of `ids` an entry's outputs name, of any kind."""
        return {i for i in ids if self._ids[i] > 0}

    def discard(self, key: str) -> None:
        entry = self._entries.pop(key, None)
        self._tags.pop(key, None)
        if (found := self._named.pop(key, None)) is not None:
            for r in found:
                i = r.split(":", 1)[1]
                self._ids[i] -= 1
                if not self._ids[i]:
                    del self._ids[i]
                self._refs[r] -= 1
                if not self._refs[r]:
                    del self._refs[r]
                    self.size -= self._files.pop(r)
        if entry is not None:
            self.size -= len(entry[0]) + sum(len(t) for t in entry[1].values())

    def _matching(self, workflow: str, node: str | None) -> list[str]:
        """Keys a workflow's nodes stored or reused: all of them, or those of the node at the
        engine path `node` and, for a group instance, the nodes inside it."""

        def hit(path: str) -> bool:
            return node is None or path == node or path.startswith(f"{node}/")

        return [
            k for k, tags in self._tags.items() if any(w == workflow and hit(p) for w, p in tags)
        ]

    def count(self, workflow: str) -> int:
        return len(self._matching(workflow, None))

    def clear(self, workflow: str | None = None, node: str | None = None) -> int:
        """Drop every entry, or those a workflow (or one of its nodes) stored or reused. Returns
        how many were dropped."""
        if workflow is None:
            n = len(self._entries)
            self._entries.clear()
            self._tags.clear()
            self._named.clear()
            self._ids.clear()
            self._files.clear()
            self._refs.clear()
            self.size = 0
            return n
        keys = self._matching(workflow, node)
        for k in keys:
            self.discard(k)
        return len(keys)
