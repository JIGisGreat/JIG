"""A package's files read from its zip only when asked for (docs/library/sharing/packages.md),
apart from the zip itself (`zips.py`)."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from .kinds import PackageError
from .zips import Zip


class Files(Mapping[str, bytes]):
    """Some of a zip's entries, a package's files, read only when asked for; `alias`, the entry
    a name is read from when it isn't its own (`moved`)."""

    def __init__(self, z: Zip, names: list[str], alias: Mapping[str, str] | None = None) -> None:
        self._zip, self._names = z, names
        self._set = set(names)
        self._alias = dict(alias or {})

    def _entry(self, name: str) -> str:
        if name not in self._set:
            raise KeyError(name)
        return self._alias.get(name, name)

    def __getitem__(self, name: str) -> bytes:
        return self._zip.read(self._entry(name))

    def __iter__(self) -> Iterator[str]:
        return iter(self._names)

    def __len__(self) -> int:
        return len(self._names)

    def __contains__(self, name: object) -> bool:
        return name in self._set

    def size(self, name: str) -> int:
        return self._zip.size(self._alias.get(name, name))

    def sha256(self, name: str) -> str:
        return self._zip.sha256(self._alias.get(name, name))

    def check(self) -> None:
        """Refuse the package unless every file's bytes are what its manifest says, read a piece
        at a time: before an import writes anything, so one that doesn't match leaves nothing
        half imported."""
        for name in self._names:
            entry = self._alias.get(name, name)
            if self._zip.hashed(entry) != self._zip.sha256(entry):
                raise PackageError("{name} doesn't match its manifest", name=repr(name))

    def save(self, name: str, target: Path) -> None:
        """Copy a file to `target` without reading it whole (`Zip.save`)."""
        self._zip.save(self._entry(name), target)

    def only(self, names: list[str]) -> Files:
        return Files(self._zip, [n for n in names if n in self._set], self._alias)

    def moved(self, folders: Mapping[str, str]) -> Files:
        """The same files, those under each of `folders` (`agents/<id>/`) under its new one."""
        names, alias = [], dict(self._alias)
        for n in self._names:
            old = next((f for f in folders if n.startswith(f)), "")
            new = folders[old] + n[len(old) :] if old else n
            names.append(new)
            if new != n:
                alias[new] = self._alias.get(n, n)
        return Files(self._zip, names, alias)


def only(found: Mapping[str, Any], names: list[str]) -> Mapping[str, Any]:
    """Those of a package's files named, unread when they're a zip's (`Files.only`)."""
    if isinstance(found, Files):
        return found.only(names)
    return {n: found[n] for n in names if n in found}


def check_files(found: Mapping[str, Any]) -> None:
    """Refuse a package whose files aren't what its manifest says (`Files.check`); a JSON
    package's are its own bytes, with nothing to check them against."""
    if isinstance(found, Files):
        found.check()
