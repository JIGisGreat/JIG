"""Packages as zips (docs/library/sharing/packages.md): the zip itself. What its entries are,
each document and file at its data-folder path, is `entries.py`'s.

**Writing** goes entry by entry to a temporary file renamed into place, a file entry copied from
its own file, so a package is never held in memory whole. The manifest comes first and the
entries in path order, each dated 1980-01-01 with the same permissions and compression, so the
same contents give the same bytes and the same fingerprint.

**Reading** is by the manifest, which lists every entry with its size and SHA-256. A zip is refused
before anything is read if a path is strange (absolute, `..`, a backslash, a hidden or duplicated
name, a folder or a link), if an entry isn't in the manifest or the manifest lists one that isn't
there, if there are too many entries or they'd unpack to too much, or if one would unpack to far
more than it takes in the zip (writing refuses the same counts and sizes first, and stores such an
entry as it is); each entry's size and hash are checked again as it's read, so a zip that lies
about its sizes stops there. A document is read whole, so it has a limit of its own; a file is
copied to disk a piece at a time (`save`).

**Signed**, a package carries `SIGNATURE` too, beside the manifest and not listed in it: the list
of every entry's SHA-256, the manifest's too, and its SSH signature (`signing.py`), written after
the manifest and checked only by `signing.checked_zip`. Its manifest says `SIGNED_PACKAGE_VERSION`;
an earlier version's has no signature, so unlisted `signature/` entries beside one are refused."""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import zipfile
import zlib
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from .. import files
from .kinds import PACKAGE, SIGNED_PACKAGE_VERSION, PackageError

MANIFEST = "manifest.json"
# A signed package's hashes and signature, alone in a folder
# (docs/library/sharing/signing.md#signing).
SUMS = "signature/SHA256SUMS"
SIGNATURE = (SUMS, SUMS + ".sig")
SIGNED = "signature/"
# Reading's limits: entries (the manifest and `SIGNATURE` aside), all unpacked, the manifest.
MAX_ENTRIES = 100_000
MAX_SIZE = 64 * 2**30
MAX_MANIFEST = 64 * 2**20
# What reading a signature takes at most: the list, whose line for each entry is shorter than its
# listing in the manifest, so at most the manifest and the manifest's line; and the signature.
SUMS_MOST = MAX_MANIFEST + len(f"{'0' * 64}  {MANIFEST}\n")
SIGNATURE_MOST = 64 * 1024
# What an entry read whole may be (a document, or a file read rather than saved), and a backup's
# database, read whole too.
MAX_READ = 64 * 2**20
MAX_DATABASE = 2**30
# How many times its size in the zip an entry may unpack to. Deflate reaches about 1,000 on
# repeated bytes; JIG's documents and pictures stay far under this, and writing stores one past it.
MAX_RATIO = 200
CHUNK = 2**20
# The earliest date a zip holds, and a plain file's permissions: the same for every entry.
DATE = (1980, 1, 1, 0, 0, 0)
MODE = 0o100644 << 16
# Already compressed, so stored as they are rather than deflated again.
STORED = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".zip", ".gz", ".xz", ".mp3", ".mp4", ".webm")

# An entry's contents: bytes, or the file they're copied from.
Source = bytes | Path


def is_zip(head: bytes) -> bool:
    """Whether a file starting with `head` is a zip (a package is never an empty one)."""
    return head[:4] == b"PK\x03\x04"


def sound(path: str) -> bool:
    """Whether a path can be an entry's: relative, with forward slashes, and no empty, `.`,
    `..`, hidden or drive-like part, nor control characters or a part past 255 bytes."""
    if not path or len(path) > 1024 or "\\" in path or path.startswith("/"):
        return False
    return all(
        part
        and not part.startswith(".")
        and ":" not in part
        and part.isprintable()
        and len(part.encode()) <= 255
        for part in path.split("/")
    )


def _digest(path: str, src: Source) -> tuple[int, str, bool]:
    """Its size and SHA-256, and whether it's stored as it is: one of `STORED`, or one over `CHUNK`
    that deflate, as zipfile runs it, shrinks past half `MAX_RATIO`, which reading would refuse."""
    plain = path.lower().endswith(STORED)
    big = (len(src) if isinstance(src, bytes) else src.stat().st_size) > CHUNK
    squeeze = zlib.compressobj(-1, zlib.DEFLATED, -15) if big and not plain else None
    h, n, packed = hashlib.sha256(), 0, 0
    with src.open("rb") if isinstance(src, Path) else io.BytesIO(src) as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
            n += len(chunk)
            packed += len(squeeze.compress(chunk)) if squeeze else 0
    packed += len(squeeze.flush()) if squeeze else 0
    return n, h.hexdigest(), plain or (squeeze is not None and n > MAX_RATIO // 2 * packed)


def _info(path: str, size: int, as_is: bool = False) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(path, DATE)
    info.create_system = 3  # Unix, wherever it's written
    info.external_attr = MODE
    info.compress_type = zipfile.ZIP_STORED if as_is else zipfile.ZIP_DEFLATED
    info.file_size = size
    return info


class _Hashing:
    """A writer that hashes what goes through it, to catch a file changed while it's copied."""

    def __init__(self, out: Any) -> None:
        self.out, self.hash = out, hashlib.sha256()

    def write(self, data: bytes) -> int:
        self.hash.update(data)
        return self.out.write(data)


def sums(hashes: Mapping[str, str]) -> bytes:
    """A list of hashes as `sha256sum` writes it: each one, two spaces and its path, in path
    order."""
    return "".join(f"{hashes[p]}  {p}\n" for p in sorted(hashes)).encode()


def write(
    target: Path,
    manifest: dict[str, Any],
    entries: Mapping[str, Source],
    sign: Callable[[bytes], bytes] | None = None,
) -> str:
    """Write a package's zip to `target`: `manifest` with each entry's size and hash added
    (`entries`), then, with `sign`, every entry's hash and their signature (`sign` given the
    list), its version `SIGNED_PACKAGE_VERSION`, then the entries. Returns the file's SHA-256."""
    paths = sorted(entries)
    for p in paths:
        if not sound(p) or p == MANIFEST or p.startswith(SIGNED):
            raise PackageError("a package can't hold {path}", path=repr(p))
    if len(paths) > MAX_ENTRIES:  # what reading refuses, before anything is written
        raise PackageError("a package can't hold more than {most} entries", most=f"{MAX_ENTRIES:,}")
    digests = {p: _digest(p, entries[p]) for p in paths}
    listed: dict[str, dict[str, Any]] = {
        p: {"size": n, "sha256": h} for p, (n, h, _) in digests.items()
    }
    if sum(e["size"] for e in listed.values()) > MAX_SIZE:
        raise PackageError("a package can't hold more than {most} GB", most=MAX_SIZE // 2**30)
    if sign is not None:
        manifest = {**manifest, "version": SIGNED_PACKAGE_VERSION}
    head = json.dumps({**manifest, "entries": listed}, indent=2, ensure_ascii=False).encode()
    if len(head) > MAX_MANIFEST:
        raise PackageError("its manifest would be too big: its paths are too many or too long")
    signed: dict[str, bytes] = {}
    if sign is not None:
        hashes = {p: e["sha256"] for p, e in listed.items()}
        listing = sums({**hashes, MANIFEST: hashlib.sha256(head).hexdigest()})
        if len(listing) > SUMS_MOST:
            raise PackageError("its list of hashes would be too big: its paths are too long")
        signed = dict(zip(SIGNATURE, (listing, sign(listing)), strict=True))
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = files.temporary(target)
    try:
        with os.fdopen(fd, "w+b") as f:
            with zipfile.ZipFile(f, "w") as z:
                z.writestr(_info(MANIFEST, len(head)), head)
                for p, data in signed.items():
                    z.writestr(_info(p, len(data)), data)
                for p in paths:
                    src = entries[p]
                    with z.open(_info(p, listed[p]["size"], digests[p][2]), "w") as out:
                        hashing = _Hashing(out)
                        if isinstance(src, bytes):
                            hashing.write(src)
                        else:
                            with src.open("rb") as each:
                                shutil.copyfileobj(each, hashing, CHUNK)
                    if hashing.hash.hexdigest() != listed[p]["sha256"]:
                        raise PackageError(
                            "{path} changed while it was exported: try again", path=p
                        )
            f.seek(0)
            fingerprint = hashlib.file_digest(f, "sha256").hexdigest()
        files.publish(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return fingerprint


class Zip:
    """A package's zip, open for reading and checked against its manifest (`manifest`, without
    `entries`). Close it when done."""

    def __init__(self, path: Path) -> None:
        try:
            self._zip = zipfile.ZipFile(path)
        except (zipfile.BadZipFile, OSError, ValueError) as e:
            raise PackageError("the zip can't be read") from e
        try:
            self.manifest, self._entries = self._check()
        except BaseException:
            self._zip.close()
            raise

    def _check(self) -> tuple[dict[str, Any], dict[str, tuple[zipfile.ZipInfo, str]]]:
        infos = self._zip.infolist()
        if len(infos) > MAX_ENTRIES + 1 + len(SIGNATURE):
            raise PackageError("it has more than {most} entries", most=f"{MAX_ENTRIES:,}")
        seen: set[str] = set()
        by: dict[str, zipfile.ZipInfo] = {}
        for info in infos:
            name = info.filename
            kind = (info.external_attr >> 16) & 0o170000
            if not sound(name) or info.is_dir() or kind not in (0, 0o100000):
                raise PackageError("it has an entry with a strange path, {name}", name=repr(name))
            if name.casefold() in seen:
                raise PackageError("it has {name} twice", name=repr(name))
            if info.flag_bits & 0x1:
                raise PackageError("{name} is encrypted", name=repr(name))
            if info.file_size > max(CHUNK, MAX_RATIO * info.compress_size):
                raise PackageError(
                    "{name} would unpack to far more than it takes in the zip", name=repr(name)
                )
            seen.add(name.casefold())
            by[name] = info
        head = by.pop(MANIFEST, None)
        if head is None:
            raise PackageError("it has no manifest.json, so it isn't a JIG package")
        if head.file_size > MAX_MANIFEST:
            raise PackageError("its manifest is too big")
        raw = self._read(head)  # its own errors first: a PackageError is a ValueError too
        self._head = hashlib.sha256(raw).hexdigest()
        try:
            manifest = json.loads(raw)
        except ValueError as e:
            raise PackageError("its manifest isn't readable") from e
        if not isinstance(manifest, dict) or manifest.get("format") != PACKAGE:
            raise PackageError("its manifest isn't a JIG package's")
        version = manifest.get("version")
        if not isinstance(version, int) or version > SIGNED_PACKAGE_VERSION:
            raise PackageError("this package was made by a newer version of JIG")
        # A signature's entries aren't in the manifest, which they cover (`signing.py`). Only a
        # signed package's version has them: beside an earlier one, unlisted ones are refused.
        self.signed = version == SIGNED_PACKAGE_VERSION
        self._signed = {p: by.pop(p) for p in SIGNATURE if p in by} if self.signed else {}
        if len(by) > MAX_ENTRIES:  # counted again, as the manifest says whether it's signed
            raise PackageError("it has more than {most} entries", most=f"{MAX_ENTRIES:,}")
        listed = manifest.pop("entries", None)
        if not isinstance(listed, dict):
            raise PackageError("its manifest doesn't list its entries")
        entries = {}
        for name, info in by.items():
            e = listed.get(name)
            if not isinstance(e, dict) or e.get("size") != info.file_size:
                raise PackageError(
                    "{name} isn't in its manifest, or doesn't match it", name=repr(name)
                )
            entries[name] = (info, str(e.get("sha256") or ""))
        if missing := sorted(set(listed) - set(by)):
            raise PackageError(
                "its manifest lists {name}, which isn't in it", name=repr(missing[0])
            )
        if sum(info.file_size for info in by.values()) > MAX_SIZE:
            raise PackageError("it would unpack to more than {most} GB", most=MAX_SIZE // 2**30)
        return manifest, entries

    def _read(self, info: zipfile.ZipInfo, limit: int | None = None) -> bytes:
        if info.file_size > (MAX_READ if limit is None else limit):
            raise PackageError("{filename} is too big to read", filename=repr(info.filename))
        try:
            with self._zip.open(info) as f:
                data = f.read(info.file_size + 1)
        except (zipfile.BadZipFile, OSError, EOFError, zlib.error) as e:
            raise PackageError("{filename} can't be read", filename=repr(info.filename)) from e
        if len(data) != info.file_size:
            raise PackageError(
                "{filename} doesn't match its manifest", filename=repr(info.filename)
            )
        return data

    def names(self) -> list[str]:
        """Its entries' paths, in order, the manifest aside."""
        return sorted(self._entries)

    def size(self, name: str) -> int:
        return self._entries[name][0].file_size

    def read(self, name: str, limit: int | None = None) -> bytes:
        """An entry's bytes, checked against the manifest's hash: at most `limit` of them
        (`MAX_READ` without)."""
        info, sha = self._entries[name]
        data = self._read(info, limit)
        if hashlib.sha256(data).hexdigest() != sha:
            raise PackageError("{name} doesn't match its manifest", name=repr(name))
        return data

    def sha256(self, name: str) -> str:
        """An entry's SHA-256, as the manifest gives it."""
        return self._entries[name][1]

    def signature_part(self, name: str) -> bytes | None:
        """One of a signed package's `SIGNATURE` entries, or None when it has none."""
        info = self._signed.get(name)
        if info is None:
            return None
        return self._read(info, SUMS_MOST if name == SUMS else SIGNATURE_MOST)

    def hashed(self, name: str) -> str:
        """An entry's SHA-256 as its bytes give it, read a piece at a time (the manifest's
        too), whatever the manifest says: to check a signature."""
        if name == MANIFEST:
            return self._head
        info, h, n = self._entries[name][0], hashlib.sha256(), 0
        try:
            with self._zip.open(info) as f:
                while (chunk := f.read(CHUNK)) and n <= info.file_size:
                    n += len(chunk)
                    h.update(chunk)
        except (zipfile.BadZipFile, OSError, EOFError, zlib.error) as e:
            raise PackageError("{name} can't be read", name=repr(name)) from e
        return h.hexdigest() if n == info.file_size else ""

    def save(self, name: str, target: Path) -> None:
        """Copy an entry to `target` a piece at a time, through a temporary file renamed into
        place once its size and hash are checked."""
        info, sha = self._entries[name]
        fd, tmp = files.temporary(target)
        try:
            h, n = hashlib.sha256(), 0
            with os.fdopen(fd, "wb") as out:
                try:
                    with self._zip.open(info) as f:
                        while (chunk := f.read(CHUNK)) and n <= info.file_size:
                            n += len(chunk)
                            h.update(chunk)
                            out.write(chunk)
                except (zipfile.BadZipFile, OSError, EOFError, zlib.error) as e:
                    raise PackageError("{name} can't be read", name=repr(name)) from e
            if n != info.file_size or h.hexdigest() != sha:
                raise PackageError("{name} doesn't match its manifest", name=repr(name))
            files.publish(tmp, target)
        finally:
            tmp.unlink(missing_ok=True)

    def close(self) -> None:
        self._zip.close()
