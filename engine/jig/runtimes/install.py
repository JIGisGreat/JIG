"""Installing a build of llama.cpp (docs/ai/models/runtime.md#installed-from-preferences): its
archives downloaded with progress, each checked against its SHA-256 before anything is unpacked,
then unpacked into a folder beside the runtime's and moved into its place, so a failed or stopped
install leaves the one before it as it was. Linux's and macOS's archives are tars, Windows' zips,
each unpacked with tar's `data` rules (`archives.unpack`): nothing outside the folder, and from a
zip no links. The release's source comes too, its converter kept in `convert/` (`converter.py`);
one that can't be downloaded, or isn't what was released, leaves the build installed without
it."""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import sys
import tarfile
import zipfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from .. import archives, web
from ..messages import Said, msg
from . import builds, converter
from .builds import BUILD, Build, server

# What unpacking needs beside the archives, as a multiple of their size.
ROOM = 3
# On Windows a folder can't be renamed while a program has a file in it open: one just stopped,
# still closing, or an antivirus reading what was just unpacked. So a rename is tried again
# every quarter of a second, for five seconds.
RENAME_TRIES = 20
RENAME_WAIT = 0.25
# The system, read here so tests can stand in for another.
PLATFORM = sys.platform
INFO = "runtime.json"

# What's done, of how much, and the step: ("download", bytes, of bytes), ("unpack", archives
# done, of archives).
Progress = Callable[[str, int, int], None]


class InstallError(Said, Exception):
    pass


async def install(build: Build, folder: Path, on_progress: Progress) -> dict:
    """Install `build` as `folder` (replacing what's there), saying how far it's got. Returns
    what's saved in its `runtime.json`, with `converter_missing`, why, when it's installed
    without its converter."""
    work = workspace(folder, build.size * ROOM)
    unpacked = work / folder.name
    unpacked.mkdir(parents=True)
    try:
        done = 0
        # The source is the converter's alone: one that can't be had leaves the build installed
        # without it, offered Update (`converter.installed`).
        missing: InstallError | None = None
        for a in build.downloads:
            try:
                await download(
                    a.url,
                    a.sha256,
                    a.size,
                    work / a.name,
                    lambda n, d=done: on_progress("download", d + n, build.size),
                    msg(
                        "{name} isn't what llama.cpp released (its checksum doesn't match), so "
                        "it wasn't installed. Try again; if it happens again, the download is "
                        "being changed on the way."
                    ),
                )
            except InstallError as e:
                if a != builds.SOURCE:
                    raise
                missing = e
            done += a.size
        for i, a in enumerate(build.downloads):
            on_progress("unpack", i, len(build.downloads))
            source = a == builds.SOURCE
            if source and missing:
                continue
            try:
                _unpack(work / a.name, unpacked, source)
            except InstallError as e:
                if not source:
                    raise
                missing = e
                shutil.rmtree(unpacked / converter.FOLDER, ignore_errors=True)
            (work / a.name).unlink()
        if not (unpacked / server()).is_file():
            raise InstallError(
                "The build has no {server}: it isn't llama.cpp's own", server=server()
            )
        info = {
            "build": BUILD,
            "variant": build.id,
            "label": build.label,
            "installed": datetime.now(UTC).isoformat(timespec="seconds"),
            "size": sum(f.stat().st_size for f in unpacked.rglob("*") if f.is_file()),
        }
        (unpacked / INFO).write_text(json.dumps(info, indent=2))
        await replace(folder, unpacked)
        return {**info, "converter_missing": str(missing)} if missing else info
    finally:
        shutil.rmtree(work, ignore_errors=True)


def workspace(folder: Path, need: int) -> Path:
    """An empty folder beside `folder` to install into, once there's `need` bytes free there."""
    parent = folder.parent
    parent.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(parent).free
    if free < need:
        raise InstallError(
            "Installing needs about {need} GB free in {parent}, and it has {free} GB.",
            need=f"{need / 1e9:.1f}",
            parent=parent,
            free=f"{free / 1e9:.1f}",
        )
    work = parent / f".{folder.name}.installing"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    return work


async def replace(folder: Path, installed: Path) -> None:
    """Move what's been `installed` into `folder`'s place, and what was there out of it."""
    old = folder.parent / f".{folder.name}.old"
    shutil.rmtree(old, ignore_errors=True)
    if folder.exists():
        await _rename(folder, old)
    await _rename(installed, folder)
    shutil.rmtree(old, ignore_errors=True)


async def _rename(path: Path, to: Path) -> None:
    """Rename `path`, tried again for a few seconds on Windows while a program holds it."""
    for left in range(RENAME_TRIES - 1, -1, -1):
        try:
            path.rename(to)
            return
        except PermissionError:
            if PLATFORM != "win32" or not left:
                raise
            await asyncio.sleep(RENAME_WAIT)


async def download(
    url: str, sha256: str, size: int, to: Path, on_bytes: Callable[[int], None], changed: str
) -> None:
    """Download `url` to `to`, saying how many bytes have come, and check it's the `size` bytes
    with `sha256` its source says: an InstallError when it can't be downloaded, or `changed`, a
    message with the file's `{name}`, when it isn't."""
    name = to.name
    digest = hashlib.sha256()
    got = 0
    try:
        async with web.stream(url, web.headers(None), 60.0) as res:
            with to.open("wb") as f:
                async for chunk in res.aiter_bytes(web.PIECE):
                    await web.write(f, chunk, digest)
                    got += len(chunk)
                    on_bytes(got)
    except web.WebError as e:
        raise InstallError("Couldn't download {name}: {error}", name=name, error=e) from e
    if got != size or digest.hexdigest() != sha256:
        raise InstallError(changed, name=name)


def _unpack(archive: Path, into: Path, source: bool = False) -> None:
    """Every file of `archive` into `into`, without the folder they're in when they're all in one
    (Linux's and macOS's `llama-b12445/`; Windows' are at the top), by tar's `data` rules
    (`archives.unpack`): nothing outside the folder, and from a zip no links. The `source`'s
    converter goes into `convert/` (`converter.unpack`)."""
    out = into.parent / f".{archive.name}.unpacking"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    try:
        if source:
            converter.unpack(archive, into)
            return
        archives.unpack(archive, out, links=False)
        top = list(out.iterdir())
        one = len(top) == 1 and top[0].is_dir() and not top[0].is_symlink()
        archives.merge(top[0] if one else out, into)
    except (tarfile.TarError, zipfile.BadZipFile, EOFError, ValueError) as e:
        raise InstallError("Couldn't unpack {name}: {error}", name=archive.name, error=e) from e
    finally:
        shutil.rmtree(out, ignore_errors=True)
