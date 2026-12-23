"""Authors' versions (docs/library/sharing/versions.md): the version an author sets on a
package they export, and the id that says a later one is the same package, kept in its manifest
as `package`, so a newer one imported can update what the earlier import brought.

A version is numbers and dots as semantic versioning writes them, `1.2.0`, with a pre-release
after a hyphen, `1.2.0-beta.1`, and build details after a plus, which don't count. They're
compared as semantic versioning compares them, part by part as numbers, missing parts zero
(`1.2` is `1.2.0`), and a pre-release before the release it leads to. The id is the author's, or
else the package's name made plain (`Starter Kit` is `starter-kit`)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from .kinds import PackageError
from .zip_files import Files

# The manifest's field: {"id": …, "version": …}.
RELEASE = "package"
VERSION = re.compile(
    r"(?P<core>\d{1,9}(?:\.\d{1,9}){0,3})"
    r"(?:-(?P<pre>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)
MOST = 64
_PLAIN = re.compile(r"[^a-z0-9._]+")


def package_id(text: str) -> str:
    """An id for a package, plain: lower case, letters, digits, dots and underscores, with
    hyphens for the rest (`Ada's Kit` is `ada-s-kit`, `ada.tools` stays)."""
    return _PLAIN.sub("-", text.strip().lower()).strip("-.")[:MOST]


def checked_version(text: str) -> str:
    """A version as an author typed it, checked: PackageError when it isn't one."""
    version = text.strip().removeprefix("v")
    if len(version) > MOST or not VERSION.fullmatch(version):
        raise PackageError(
            "{version} isn't a version: give numbers with dots, like 1.2.0, and a pre-release "
            "after a hyphen if it's one, like 1.2.0-beta.1",
            version=repr(text.strip()),
        )
    return version


def release(name: str, given_id: str, version: str) -> dict[str, str] | None:
    """A package's `package` field, from its export's Version and Package Id (its name's when
    empty); None without a version, so a package without one is the same bytes as before."""
    if not version.strip():
        if given_id.strip():
            raise PackageError("a package id needs a version beside it")
        return None
    pid = package_id(given_id or name)
    if not pid:
        raise PackageError("give the package an id or a name, to know a later version by")
    return {"id": pid, "version": checked_version(version)}


def release_of(meta: Mapping[str, Any]) -> dict[str, str] | None:
    """A manifest's `package`, when it has a readable one."""
    got = meta.get(RELEASE)
    if not isinstance(got, Mapping):
        return None
    pid, version = got.get("id"), got.get("version")
    if not isinstance(pid, str) or not isinstance(version, str) or not pid:
        return None
    if pid != package_id(pid) or not VERSION.fullmatch(version) or len(version) > MOST:
        return None
    return {"id": pid, "version": version}


def _parts(version: str) -> tuple[list[int], list[str]]:
    m = VERSION.fullmatch(version)
    if m is None:
        raise PackageError("{version} isn't a version", version=repr(version))
    pre = m.group("pre")
    return [int(p) for p in m.group("core").split(".")], pre.split(".") if pre else []


def _pre_key(ident: str) -> tuple[int, int, str]:
    # Numbers before words, numbers as numbers (semantic versioning's rule 11).
    return (0, int(ident), "") if ident.isdigit() else (1, 0, ident)


def compare_versions(a: str, b: str) -> int:
    """-1, 0 or 1 as `a` is older than `b`, the same, or newer."""
    (ca, pa), (cb, pb) = _parts(a), _parts(b)
    width = max(len(ca), len(cb))
    ca, cb = ca + [0] * (width - len(ca)), cb + [0] * (width - len(cb))
    if ca != cb:
        return -1 if ca < cb else 1
    if not pa or not pb:  # a release is newer than its pre-releases
        return (not pa) - (not pb)
    ka, kb = [_pre_key(i) for i in pa], [_pre_key(i) for i in pb]
    return (ka > kb) - (ka < kb)


def version_compared(version: str, installed: str) -> str:
    """How a version compares with the one installed: "newer", "same" or "older"."""
    return {1: "newer", 0: "same", -1: "older"}[compare_versions(version, installed)]


def moved(found: Mapping[str, Any], folders: Mapping[str, str]) -> Mapping[str, Any]:
    """A package's files with those under each of `folders` (`agents/<id>/`) under its new one,
    unread when they're a zip's (`Files.moved`): an update's, into the ids an earlier import
    gave its things."""
    if not folders or isinstance(found, Files):
        return found.moved(folders) if folders and isinstance(found, Files) else found
    out = {}
    for n, v in found.items():
        old = next((f for f in folders if n.startswith(f)), "")
        out[folders[old] + n[len(old) :] if old else n] = v
    return out
