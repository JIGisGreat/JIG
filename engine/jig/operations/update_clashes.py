"""What an update would meet here (docs/library/sharing/versions.md#updating), as Inspect says it:
which of the earlier import's things it replaces unasked, because nobody changed them since they
arrived, and which clashes it asks about, each saying whether it's the earlier import's (changed
since) or the user's own. So the Import dialog's Already Here, on Update, lists only what the rule
decides."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import sharing
from .base import OperationsBase


class UpdateClashOps(OperationsBase):
    def _update_plan(
        self, folder: Path, record: dict[str, Any], pkg: sharing.Package
    ) -> tuple[dict[tuple[str, str], bool], sharing.Renames]:
        """The earlier import's things here, by (kind, id), each with whether it's unchanged
        since it arrived (one removed since isn't its any more); and the ids that import gave
        the package's things (Keep Both's copies), to put this version's under."""
        own: dict[tuple[str, str], bool] = {}
        ids = sharing.Renames()
        states = self._states(folder, record, self._here_index())
        for t, s in zip(record.get("things") or [], states, strict=True):
            kind, pid, was = str(t["kind"]), str(t["id"]), str(t.get("was") or t["id"])
            if s["state"] != "removed":
                own[(kind, pid)] = s["state"] == "unchanged"
            if was != pid and was in pkg.contents[kind] and pid not in pkg.contents[kind]:
                ids.ids[kind][was] = pid
        return own, ids

    async def _update_inspected(
        self, pkg: sharing.Package, clashes: list[dict[str, Any]] | None = None
    ) -> dict[str, Any] | None:
        """Inspect's `update` (`_update_check`), and when it can update, what it would meet:
        `replaces`, the earlier import's things it replaces unasked, and `conflicts`, the
        clashes the rule settles, each with `earlier` (the earlier import's, so `changed`
        since it arrived) or not (the user's own). `clashes`, Inspect's own, are what it meets
        when the earlier import kept the package's ids, so they aren't looked for again."""
        offer, _, found = self._update_check(pkg)
        if offer is None or found is None or not offer["allowed"]:
            return offer
        own, ids = self._update_plan(found[0], found[1], pkg)
        met = clashes
        if ids or met is None:
            moved = self._moved_into(pkg, ids)
            c, _ = self._placed_scripts(moved.contents, moved.files)
            met, _ = await self._clashes(c, moved.files)
        plural = {v: k for k, v in sharing.SINGULAR.items()}
        replaces, asked = [], []
        for x in met:
            key = (plural.get(x["kind"], ""), x["id"])
            if own.get(key):
                replaces.append(x)
            else:
                earlier = key in own
                asked.append({**x, "earlier": earlier, "changed": earlier})
        return {**offer, "replaces": replaces, "conflicts": asked}
