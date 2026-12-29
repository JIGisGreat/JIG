"""Workflow forms' last results kept past the session
(docs/editors/dashboard/placements.md#results): a form with Keep Results on
(`Placement.keep_results`) has its last run's results kept in its dashboard's own folder,
`data/dashboards/<id>/results.json`, by placement id, so they come back after a reload or a
restart. They're this install's view state: an export or a backup doesn't carry them, and Delete
Everything empties the data folder they're in.

The references they name (`image:<id>`, `media:<id>`…) are kept while they're kept: the cache's
sweep reads these files with the dashboards' (`Operations._in_use`). `Operations` lets go of a
form's when its switch goes off, its workflow is changed, it's removed, its dashboard is deleted
or its next run fails
(`operations/board_runs.py`).
"""

from __future__ import annotations

import threading
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .dashboards import DashboardStore
from .storage import read_json, write_json

FILE = "results.json"

# A run's end and a dashboard's save may change one file at once.
_held = threading.Lock()

# When the newest of each form's runs to end was queued, by (file, placement). Runs don't outlive
# the engine, so neither need this.
_newest: dict[tuple[Path, str], float] = {}


class KeptResults:
    """Each dashboard's kept results, `{placement id: {"outputs", "at", "source"}}`, a file beside
    its pictures. `source` is the workflow that gave them."""

    def __init__(self, store: DashboardStore) -> None:
        self.store = store

    def _path(self, did: str) -> Path:
        return self.store.files(did) / FILE

    def read(self, did: str) -> dict[str, dict[str, Any]]:
        found = read_json(self._path(did))
        return {k: v for k, v in found.items() if isinstance(v, dict) and "outputs" in v}

    def keep(self, did: str, pid: str, outputs: dict[str, Any], at: float, source: str) -> None:
        """Keep a form's results over the last it kept."""
        with _held:
            kept = self.read(did)
            kept[pid] = {"outputs": outputs, "at": at, "source": source}
            self._write(did, kept)

    def newest(self, did: str, pid: str, queued_at: float) -> bool:
        """Whether a run of the form that has ended was queued no earlier than every one that
        ended before it, so what it gave is the latest."""
        with _held:
            key = (self._path(did), pid)
            if queued_at < _newest.get(key, 0):
                return False
            _newest[key] = queued_at
            return True

    def only(self, did: str, pids: Iterable[str]) -> None:
        """Let go of every form's but those of `pids`; none left, the file goes."""
        wanted = set(pids)
        with _held:
            kept = self.read(did)
            left = {k: v for k, v in kept.items() if k in wanted}
            if left != kept:
                self._write(did, left)

    def _write(self, did: str, kept: dict[str, dict[str, Any]]) -> None:
        path = self._path(did)
        if not kept:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, kept)

    def files(self) -> list[Path]:
        """Every dashboard's file, for the cache's sweep."""
        folder = self.store.folder
        return sorted(folder.glob(f"*/{FILE}")) if folder.is_dir() else []
