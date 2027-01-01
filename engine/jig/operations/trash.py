"""JIG's trash (docs/editors/file-browser/trash.md): Delete File or Folder and the File Browser's
Delete move what they delete into it (`files/trash.py`), where it's listed with where it came from,
restored there, or deleted for good, by hand, by Empty Trash or by the sweep 30 days on."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .. import archives, files, projects
from ..files import trash
from ..messages import msg, said_of
from .base import Cause, Invalid, NotFound, OperationsBase, by_run_or_agent, describe, user
from .errors import Unconfirmed

# Why something can only be deleted for good, by `trash.OnlyForGood.reason`.
FOR_GOOD = {
    "in": msg("“{name}” is in JIG's trash already, so it can only be deleted for good"),
    "holds": msg("“{name}” holds JIG's trash, so it can only be deleted for good"),
    "big": msg(
        "“{name}” is on another disk than JIG's trash and over 1 GB, too big to copy into it, "
        "so it can only be deleted for good"
    ),
}
# The same for a run or an agent, which asks with the node's input. (What's in a bin, it can't
# delete at all.)
FOR_GOOD_RUN = {
    "in": FOR_GOOD["in"],
    "holds": msg(
        "“{name}” holds JIG's trash, so it can only be deleted for good: turn on Delete File "
        "or Folder's Permanently input"
    ),
    "big": msg(
        "“{name}” is on another disk than JIG's trash and over 1 GB, too big to copy into it, "
        "so it can only be deleted for good: turn on Delete File or Folder's Permanently input"
    ),
}


class TrashOps(OperationsBase):
    def _bins(self) -> list[Path]:
        """The data folder's trash, then the files folder's own (`trash.py`)."""
        return [self.paths.trash, self.paths.files_trash]

    def _trash_changed(self, cause: Cause | None) -> None:
        self._changed("trash", by=describe(cause or user()))

    def _trash_pointers(self) -> dict[str, list[str]]:
        """Each project's and collection's pointers, read once for a batch."""
        return {r.id: list(r.paths) for r in self.projects.all().values() if r.paths}

    def _trash_one(
        self, target: Path, contents: bool, pointers: dict[str, list[str]], cause: Cause | None
    ) -> dict[str, Any]:
        """Move `target` into the trash, unannounced; its record, keeping the `pointers` into it
        to put back on restoring."""
        self._keep_out(cause, target, holding=True)
        where = os.path.normpath(target)
        into = {
            id: found
            for id, paths in pointers.items()
            if (found := [x for x in paths if projects.inside(x, where)])
        }
        try:
            with self._fs():
                record = trash.put(target, self._bins(), contents, into)
        except trash.OnlyForGood as e:
            why = FOR_GOOD_RUN if by_run_or_agent(cause) else FOR_GOOD
            raise Unconfirmed(why[e.reason], name=e.path.name) from e
        # Told now, not with the rest of a batch: heard from the watcher before that, a move
        # would be taken for one from outside, which projects' pointers follow.
        self._wrote_files(cause, target, Path(record["bin"]) / record["id"])
        return record

    def trash_file(
        self, path: str | Path, contents: bool = False, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Move a file, or a folder (with `contents`, one that isn't empty), into the trash; its
        record. Refused (`Unconfirmed`) for what can only be deleted for good."""
        target = self.path(path)
        record = self._trash_one(target, contents, self._trash_pointers(), cause)
        bin = Path(record["bin"])
        self._files_changed(f"Moved {target} to the trash", cause, target, bin / record["id"])
        self._files_gone(target, cause=cause)
        self._trash_changed(cause)
        return _shown(record)

    def delete_files(
        self,
        paths: Iterable[str | Path],
        contents: bool = False,
        cause: Cause | None = None,
        permanently: bool = False,
    ) -> dict[str, Any]:
        """Delete several at once, as `delete_file` does one, leaving out any inside another:
        announced and logged once for them all. Those that can be are, and the rest said: the
        paths `deleted` (and into the trash, their `items`), `for_good` those that can only be
        deleted for good, and why, and those that `failed`, and why."""
        gone: list[Path] = []
        records: list[dict[str, Any]] = []
        for_good: list[dict[str, Any]] = []
        failed: list[dict[str, Any]] = []
        sources: list[Path] = []
        for p in paths:
            try:
                sources.append(self.path(p))
            except Invalid as e:
                failed.append(_why(p, e))
        pointers = {} if permanently else self._trash_pointers()
        for target in archives.outermost(sources):
            try:
                if permanently:
                    self._keep_out(cause, target, holding=True)
                    with self._fs():
                        files.delete(target, contents)
                    self._wrote_files(cause, target)
                else:
                    records.append(self._trash_one(target, contents, pointers, cause))
                gone.append(target)
            except Unconfirmed as e:
                for_good.append(_why(target, e))
            except (Invalid, NotFound) as e:
                failed.append(_why(target, e))
        if gone:
            self._deleted(gone, records, cause)
        return {
            "deleted": [str(p) for p in gone],
            "items": [_shown(r) for r in records],
            "for_good": for_good,
            "failed": failed,
        }

    def _deleted(
        self, gone: list[Path], records: list[dict[str, Any]], cause: Cause | None
    ) -> None:
        """A batch's one log line and announcement."""
        what = str(gone[0]) if len(gone) == 1 else f"{len(gone):,} items"
        message = f"Moved {what} to the trash" if records else f"Deleted {what}"
        bins = {Path(r["bin"]) for r in records}
        self._files_changed(message, cause, *gone, *bins)
        self._files_gone(*gone, cause=cause)
        if records:
            self._trash_changed(cause)

    def list_trash(self) -> list[dict[str, Any]]:
        """What's in the trash, the latest deleted first: each item's id, name, where it came
        from, when it was deleted, its kind and size."""
        return [_shown(r) for r in trash.listing(self._bins())]

    def _in_trash(self, id: str) -> dict[str, Any]:
        try:
            return trash.find(self._bins(), str(id))
        except FileNotFoundError as e:
            raise NotFound("Nothing in the trash has the id {id}", id=str(id)) from e

    def restore_from_trash(
        self, ids: str | Iterable[str], cause: Cause | None = None
    ) -> list[Path]:
        """Put items back where they came from, making the folders they were in; one whose place
        is taken now is numbered beside what's there. Their projects' pointers come back too.
        Where each went. Of several, those that can be are restored, and the rest said."""
        given = [ids] if isinstance(ids, str) else list(ids)
        out: list[Path] = []
        failed: list[tuple[str, Invalid | NotFound]] = []
        for id in given:
            name = str(id)
            try:
                record = self._in_trash(id)
                name = record["name"]
                out.append(self._restore(record, cause))
            except (Invalid, NotFound) as e:
                if len(given) == 1:
                    raise
                failed.append((name, e))
        if out:
            self._trash_changed(cause)
        if failed:
            raise Invalid(
                "Restored {done} of {count}. Couldn't restore {names}: {reason}",
                done=len(out),
                count=len(given),
                names=", ".join(n for n, _ in failed),
                reason=str(failed[0][1]),
            )
        return out

    def _restore(self, record: dict[str, Any], cause: Cause | None) -> Path:
        source = Path(record["from"])
        self._keep_out(cause, source, holding=True)
        # The data folder's trash is among JIG's own files as a whole; the files folder's is
        # where runs write, so what's taken from it is checked too.
        if Path(record["bin"]) != self.paths.trash:
            item = Path(record["bin"]) / record["id"] / record["name"]
            self._keep_out(cause, item, holding=True, reading=True)
        with self._fs():
            target = trash.restore(record)
        self._files_changed(f"Restored {target} from the trash", cause, target)
        self._point_again(record.get("pointers") or {}, source, target, cause)
        return target

    def _point_again(
        self, pointers: dict[str, Any], source: Path, target: Path, cause: Cause | None
    ) -> None:
        """The pointers a trashed item had, into where it's restored, in the records still here."""
        src, dest = os.path.normpath(source), os.path.normpath(target)
        if not isinstance(pointers, dict):
            return
        for key, paths in pointers.items():
            r = self.projects.get(str(key))
            if r is None or not isinstance(paths, list):
                continue
            moved = [dest + str(x)[len(src) :] for x in paths if projects.inside(str(x), src)]
            fresh = [x for x in moved if x not in r.paths]
            if fresh:
                self._join(r, [], fresh, cause)

    def delete_from_trash(self, ids: str | Iterable[str], cause: Cause | None = None) -> int:
        """Delete items in the trash for good; how many."""
        records = [self._in_trash(id) for id in ([ids] if isinstance(ids, str) else list(ids))]
        with self._fs():
            for r in records:
                trash.erase(r)
        if records:
            names = ", ".join(r["name"] for r in records[:3]) + ("…" if len(records) > 3 else "")
            self._done(f"Deleted {names} from the trash for good", cause)
            self._trash_changed(cause)
        return len(records)

    def empty_trash(self, cause: Cause | None = None) -> int:
        """Delete everything in the trash for good; how many items went."""
        with self._fs():
            gone = trash.sweep(self._bins(), 0)
        self._done(f"Emptied the trash of {gone} items", cause)
        self._trash_changed(cause)
        return gone

    async def sweep_trash(self, kept: float = trash.KEPT_FOR) -> int:
        """Delete for good what's been in the trash past its 30 days (at start-up and every ten
        minutes, as the cache's sweeps), in a thread."""
        gone = await asyncio.to_thread(trash.sweep, self._bins(), kept)
        if gone:
            self._done(f"Emptied {gone} items kept in the trash past {trash.KEPT_DAYS} days", None)
            self._trash_changed(None)
        return gone


def _why(path: str | Path, e: Invalid | NotFound) -> dict[str, Any]:
    """A path of a batch that wasn't deleted, and why, as the API sends a kept error."""
    return {"path": str(path), "error": str(e), "error_said": said_of(e)}


def _shown(record: dict[str, Any]) -> dict[str, Any]:
    """An item as the API and the nodes give it: what it is, without the pointers and the bin."""
    item = Path(record["bin"]) / record["id"] / record["name"]
    shown = {k: record.get(k) for k in ("id", "name", "from", "deleted", "kind", "size")}
    shown["folder"] = str(Path(record["from"]).parent)
    shown["path"] = str(item)
    return shown
