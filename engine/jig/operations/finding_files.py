"""Find Anything's files and folders, by name
(docs/architecture/operations/window.md#find-anything): in the folders a project points to, and the
files it points to, or outside one in the files folder and every project's. Each folder's names are
kept as `files/names.py` walks them, so a search reads no disk, and scored on a thread, as there can
be tens of thousands."""

from __future__ import annotations

import asyncio
import mimetypes
import os
from collections.abc import Iterable
from functools import cached_property
from pathlib import Path
from typing import Any

from .. import files, matching
from ..files.names import Named, Names
from .base import OperationsBase

FILE_KINDS = frozenset({"folder", "file"})

# A thing as Find Anything searches it: its kind, key, name, the other fields searched (a
# description, tags), the description it's shown with, and what else a result carries.
type Thing = tuple[str, str, str, tuple[str, ...], str, dict[str, Any]]


class FindFileOps(OperationsBase):
    @cached_property
    def _file_names(self) -> Names:
        """Folders' names as walked, walked again as files change in them (`_names_heard`)."""
        self.listeners.add(self._names_heard)
        return Names()

    def _names_heard(self, event: dict[str, Any]) -> None:
        """A listener: files changed, JIG's own or heard outside it, or Delete Everything."""
        if event.get("what") == "files":
            self._file_names.changed(str(p) for p in event.get("paths") or ())
        elif event.get("what") == "reset":
            self._file_names.forget()

    def _named_roots(self, paths: Iterable[str] | None) -> tuple[list[str], list[str]]:
        """The folders searched and the files pointed to: a project's `paths`, or when None the
        files folder and every project's. A folder inside another is walked too, for what's
        deeper than a walk goes; what's found twice is given once."""
        if paths is None:
            every = {x for r in self.projects.all().values() for x in r.paths}
            paths = [str(self.paths.files), *sorted(every)]
        folders: list[str] = []
        pointed: list[str] = []
        for p in dict.fromkeys(os.path.normpath(x) for x in paths):
            if os.path.isdir(p):
                folders.append(p)
            elif os.path.isfile(p):
                pointed.append(p)
        return folders, pointed

    async def _find_named(
        self, kind: str, query: str, paths: Iterable[str] | None
    ) -> list[tuple[float, Thing]]:
        """The files, or folders, whose names `query` finds, scored, as Find Anything's things."""
        folders, pointed = self._named_roots(paths)
        want = kind == "folder"
        found: list[Named] = []
        for root in folders:
            found += (await self._file_names.under(root)).names
        self._file_names.trim(folders)
        for p in folders if want else pointed:
            found.append(Named(os.path.basename(p), os.path.dirname(p), want))

        def scored() -> list[tuple[float, Thing]]:
            home = str(Path.home())
            seen: set[str] = set()
            out: list[tuple[float, Thing]] = []
            for n in found:
                if n.is_folder != want:
                    continue
                s = matching.score(query, n.name)
                if s > 0 and (path := n.path) not in seen:
                    seen.add(path)
                    out.append((s, (kind, path, n.name, (), _shown(n.folder, home), {"id": path})))
            return out

        return await asyncio.to_thread(scored)


def file_extras(kind: str, path: str) -> dict[str, Any]:
    """What a file or folder found carries besides: its path and folder, and a file's
    extension and type, so the palette opens it where the File Browser would."""
    out: dict[str, Any] = {"path": path, "folder": os.path.dirname(path)}
    if kind == "file":
        name = os.path.basename(path)
        out["extension"] = files.extension(name)
        out["mime"] = mimetypes.guess_type(name)[0] or ""
    return out


def _shown(folder: str, home: str) -> str:
    """The folder a result is in, the home folder shown as ~."""
    if folder == home or folder.startswith(home + os.sep):
        return "~" + folder[len(home) :]
    return folder
