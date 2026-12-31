"""A deleted local address book's contacts, or a local calendar's events, kept until the deletion
is undone, so undoing it brings back every one as it was, its history and links too, however many
they are (docs/communication/contacts.md#operations-and-nodes,
docs/communication/calendar/operations.md). They're kept in memory, and written to the cache
(`Paths.deleted_records`) as they go, in the background, so an undo after the engine has
restarted brings them back too; that copy is removed when they're back, and swept after a week.
Only what JIG itself deleted comes back this way, so the limits an import has
(`vcard.MOST_CARDS`, `ical.MOST_EVENTS` and the rest) aren't passed round."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, Protocol

from .base import OperationsBase

# How long a deletion's copy in the cache is kept, in seconds: past it, it can't be undone after
# a restart.
KEPT_FOR = 7 * 24 * 3600


class Records(Protocol):
    """A store of records by `ref`: the contacts', the events'."""

    async def existing(self, refs: list[str]) -> set[str]: ...

    async def restore(self, rows: list[dict[str, Any]]) -> Any: ...


def _write(path: Path, rows: list[dict[str, Any]]) -> None:
    """The rows as JSON, whole or not at all."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    part.replace(path)


def _read(path: Path) -> list[dict[str, Any]]:
    """The rows a deletion's copy holds, or none if it's gone or isn't one."""
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(rows, list):
        return []
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get("ref"), str) and r["ref"]]


def _sweep(folder: Path, kept: float) -> None:
    if not folder.is_dir():
        return
    now = time.time()
    for f in folder.iterdir():
        with contextlib.suppress(OSError):
            if f.is_file() and now - f.stat().st_mtime >= kept:
                f.unlink()


class DeletedKeptOps(OperationsBase):
    def _deleted_kept(self) -> dict[str, list[dict[str, Any]]]:
        """The records kept, by the key of what held them (`addressbook:<id>`, `calendar:<id>`)."""
        return self.__dict__.setdefault("_deleted_records", {})

    def _kept_writing(self) -> dict[str, asyncio.Task]:
        """Each copy still being written to the cache, by key."""
        return self.__dict__.setdefault("_deleted_writing", {})

    def _kept_file(self, key: str) -> Path:
        return self.paths.deleted_records / (re.sub(r"[^\w-]", "_", key) + ".json")

    def _keep_deleted(self, key: str, rows: list[dict[str, Any]]) -> None:
        """What held `rows` has been deleted with them: keep them, and write them to the cache
        without holding the deletion's answer."""
        self._deleted_kept()[key] = rows
        path = self._kept_file(key)
        earlier = self._kept_writing().get(key)

        async def write() -> None:
            if earlier is not None:
                with contextlib.suppress(Exception):
                    await earlier
            try:
                if rows:
                    await asyncio.to_thread(_write, path, rows)
                else:
                    path.unlink(missing_ok=True)
            except (OSError, TypeError, ValueError) as e:
                self.log.warning(
                    f"Couldn't keep a copy of what was deleted, so it can't be undone after a "
                    f"restart: {e}",
                    source="jig",
                )

        writing = self._kept_writing()
        task = writing[key] = asyncio.ensure_future(write())

        def done(t: asyncio.Task) -> None:
            if writing.get(key) is t:
                del writing[key]

        task.add_done_callback(done)

    async def _kept_written(self, key: str) -> None:
        """Wait for its copy to be written, if it's being written."""
        task = self._kept_writing().get(key)
        if task is not None:
            with contextlib.suppress(Exception):
                await task

    async def deleted_kept_written(self) -> None:
        """Wait for every copy being written (the engine stopping)."""
        for key in list(self._kept_writing()):
            await self._kept_written(key)

    async def _kept_rows(self, key: str) -> list[dict[str, Any]]:
        """The records kept of a deletion, from memory, or from the cache after a restart;
        none if the copy is gone."""
        await self._kept_written(key)
        rows = self._deleted_kept().get(key)
        if rows is None:
            rows = await asyncio.to_thread(_read, self._kept_file(key))
            if rows:
                self._deleted_kept()[key] = rows
        return rows

    async def _bring_back(self, key: str, store: Records) -> int:
        """Put back the records kept of a deletion, what held them made again with its id; how
        many (`_kept_rows`)."""
        rows = await self._kept_rows(key)
        path = self._kept_file(key)
        if rows:
            with self._db():
                # One whose id another has taken since is given one of its own.
                taken = await store.existing([r["ref"] for r in rows])
                back = [
                    {
                        **{k: v for k, v in r.items() if k != "id"},
                        "ref": uuid.uuid4().hex if r["ref"] in taken else r["ref"],
                    }
                    for r in rows
                ]
                await store.restore(back)
        # Only once they're back.
        self._deleted_kept().pop(key, None)
        path.unlink(missing_ok=True)
        return len(rows)

    async def sweep_deleted_kept(self, kept: float = KEPT_FOR) -> None:
        """Remove deletions' copies older than `kept` seconds; with 0, every one, and what's in
        memory too (Delete Everything)."""
        if not kept:
            self._deleted_kept().clear()
            await self.deleted_kept_written()
        await asyncio.to_thread(_sweep, self.paths.deleted_records, kept)
