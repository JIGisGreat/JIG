"""SurrealDB's releases JIG runs (docs/architecture/database/server.md#jigs-own-server), each pinned
with its SHA-256s: `CURRENT`, JIG's own server, and `MOVING`, the last 2.x, run only to move data a
2.x wrote (`moving.py`).

The engine installs a release the first time it needs it, each file checked against its SHA-256,
into `<data>/runtimes/<its folder>` (`JIG_SURREALDB_DIR` names another for `CURRENT`: the image's,
and the one tests and scratch engines share), with SurrealDB's licence beside it."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import platform
import shutil
import sys
import tarfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .. import archives
from ..file_lock import FileLock
from ..messages import msg
from ..runtimes.builds import where
from ..runtimes.install import InstallError, download, replace, workspace

log = logging.getLogger("jig")

RELEASES = "https://github.com/surrealdb/surrealdb/releases/download"
INFO = "surrealdb.json"
LICENCE = "LICENSE"


@dataclass(frozen=True)
class Asset:
    name: str
    size: int
    sha256: str
    version: str

    @property
    def url(self) -> str:
        return f"{RELEASES}/v{self.version}/{self.name}"


@dataclass(frozen=True)
class Release:
    """A release: by system and processor, a .tgz holding `surreal`, or Windows' program
    itself; and its licence."""

    version: str
    assets: dict[tuple[str, str], Asset]
    licence: Asset
    # Its folder's name in `<data>/runtimes`.
    folder: str

    def asset(self) -> Asset | None:
        """This machine's, None where SurrealDB makes none."""
        return self.assets.get(where())


def _release(
    version: str, folder: str, licence: tuple[int, str], assets: dict[str, tuple[int, str]]
) -> Release:
    systems = {
        "linux-amd64.tgz": ("linux", "x64"),
        "linux-arm64.tgz": ("linux", "arm64"),
        "darwin-amd64.tgz": ("macos", "x64"),
        "darwin-arm64.tgz": ("macos", "arm64"),
        "windows-amd64.exe": ("windows", "x64"),
    }
    return Release(
        version,
        {
            systems[end]: Asset(f"surreal-v{version}.{end}", size, sha, version)
            for end, (size, sha) in assets.items()
        },
        Asset(LICENCE, *licence, version),
        folder,
    )


CURRENT = _release(
    "3.3.5",
    "surrealdb",
    (4633, "98a94ac615f88370865016487b436fa404560910bd329794ed7502277a94b805"),
    {
        "linux-amd64.tgz": (
            105509109,
            "8f3bc163405085343fc6db9746a8e0cd55503c939802ad2b35a466675a9c09cf",
        ),
        "linux-arm64.tgz": (
            98212017,
            "de945afaf48660a0d7370d7f631dc964a4cceb46b9cfe0c92ede9061df4cc5e6",
        ),
        "darwin-amd64.tgz": (
            104981054,
            "a274451b30cf639df3b180b0e82ab8f7c52bc5244fa66aa65155a085f3eb6d31",
        ),
        "darwin-arm64.tgz": (
            91945266,
            "534140236e7246d86969015ba9ae8dd2f7f8f277ed1412cb17f3d397f95a1090",
        ),
        "windows-amd64.exe": (
            322004480,
            "fb859638bd875d658d483897d8d0c3eca6215e94a2946ff75693456b45e3bbbc",
        ),
    },
)
# The last 2.x, which reads what any 2.x wrote and writes it out as 3.x reads it (`export` with
# `v3`): the one SurrealDB's own `surreal v2` fetches, unpinned, from its site.
MOVING = _release(
    "2.7.0",
    "surrealdb-2",
    (4565, "dd98c688e54be8b85ad79e603f5112449b9789dfc031db94eb5c7dc843702aef"),
    {
        "linux-amd64.tgz": (
            26178516,
            "c5f53be46e287d15302d3467c629ad8df016c96fcf15451077633949dadb2028",
        ),
        "linux-arm64.tgz": (
            24279041,
            "cebf189d06baed895bce02db64f42a136edfa440ad38a56725db4d410cbf317e",
        ),
        "darwin-amd64.tgz": (
            25167015,
            "d2d8955ff5ce3c5cd24eeffb51dd3ff0a1006224f1b0c0f597f522dee87fb829",
        ),
        "darwin-arm64.tgz": (
            22265576,
            "0594367f1e5fd5054441e4b18f9ef857dc5775383ff19533c0ec4fbb8d2d9cb3",
        ),
        "windows-amd64.exe": (
            62921216,
            "55c7e05ee2b68ec0d8b86c4b588e9b9807f257af8c15c05d17074514c64d8c91",
        ),
    },
)
VERSION = CURRENT.version


def program(folder: Path) -> Path:
    return folder / ("surreal.exe" if sys.platform == "win32" else "surreal")


def installed(folder: Path, release: Release = CURRENT) -> Path | None:
    """The release's program in `folder`, None when it isn't installed there."""
    with contextlib.suppress(OSError, ValueError, AttributeError):
        info = json.loads((folder / INFO).read_text())
        if info.get("version") == release.version and program(folder).is_file():
            return program(folder)
    return None


async def install(folder: Path, release: Release = CURRENT) -> Path:
    """The program, installed into `folder` first if it isn't (replacing an older release),
    under a lock beside it so engines sharing the folder install it once."""
    lock = FileLock(folder.parent / f"{folder.name}.lock")
    folder.parent.mkdir(parents=True, exist_ok=True)
    if not await asyncio.to_thread(lock.acquire, True):
        raise InstallError("Couldn't lock {folder} to install SurrealDB", folder=folder)
    try:
        if found := installed(folder, release):
            return found
        mine = release.asset()
        if mine is None:
            raise InstallError(
                "SurrealDB makes no server for {platform} on {machine}: point JIG_DATABASE_URL at "
                "one running elsewhere",
                platform=sys.platform,
                machine=platform.machine(),
            )
        log.info(f"Installing SurrealDB {release.version} ({mine.size >> 20} MB)")
        work = workspace(folder, mine.size * 4)
        unpacked = work / folder.name
        unpacked.mkdir()
        try:
            for a in (mine, release.licence):
                await download(
                    a.url,
                    a.sha256,
                    a.size,
                    work / a.name,
                    lambda _: None,
                    msg(
                        "{name} isn't what SurrealDB released (its checksum doesn't match), so "
                        "it wasn't installed. Try again; if it happens again, the download is "
                        "being changed on the way."
                    ),
                )
            shutil.move(work / LICENCE, unpacked / LICENCE)
            if mine.name.endswith(".exe"):
                shutil.move(work / mine.name, program(unpacked))
            else:
                _unpack(work / mine.name, unpacked)
            program(unpacked).chmod(0o755)
            info = {
                "version": release.version,
                "installed": datetime.now(UTC).isoformat(timespec="seconds"),
            }
            (unpacked / INFO).write_text(json.dumps(info, indent=2))
            await replace(folder, unpacked)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        return program(folder)
    finally:
        lock.release()


def _unpack(archive: Path, into: Path) -> None:
    """The archive's `surreal` (`archives.unpack`), and nothing else."""
    out = into.parent / f".{archive.name}.unpacking"
    try:
        archives.unpack(archive, out)
        os.replace(out / "surreal", into / "surreal")
    except (tarfile.TarError, EOFError, ValueError, FileNotFoundError) as e:
        raise InstallError("Couldn't unpack {name}: {error}", name=archive.name, error=e) from e
    finally:
        shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    # The image installs it as it's built: `python -m jig.database.releases /opt/surrealdb`.
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    asyncio.run(install(Path(sys.argv[1])))
