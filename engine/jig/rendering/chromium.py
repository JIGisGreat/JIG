"""Chromium, as JIG's runtime for drawing layouts
(docs/editors/layout-editor/running-and-rendering.md#rendering): Chrome Headless Shell from Chrome
for Testing, one release pinned, installed from Preferences as llama.cpp is
(docs/ai/models/runtime.md#installed-from-preferences), each zip checked against its SHA-256, into
`<data>/runtimes/chromium`. It's the same build Playwright's browser suite runs.

`JIG_CHROMIUM` names a Chrome or Chromium of the machine's own to use instead (the image's
tests, a machine that has one), read when a render starts."""

from __future__ import annotations

import asyncio
import json
import shutil
import tarfile
import zipfile
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import archives, hardware
from ..messages import Message, Value, msg, reason, said_of
from ..runtimes.builds import Choice, where
from ..runtimes.install import INFO, InstallError, Progress, download, replace, workspace

NAME = "chromium"
LABEL = "Chromium"
VERSION = "156.0.8078.4"
RELEASES = "https://storage.googleapis.com/chrome-for-testing-public"
# A Chrome or Chromium to use instead of the one installed.
OWN = "JIG_CHROMIUM"
# What unpacking needs beside the zip, as a multiple of its size.
ROOM = 4


@dataclass(frozen=True)
class Build:
    """Chrome for Testing's headless shell for one system and processor (`platform`, as Chrome
    for Testing names it). `id` is what's saved and asked for: there's one per machine."""

    platform: str
    size: int
    sha256: str
    id: str = "headless-shell"
    label: str = "Headless Shell"

    @property
    def name(self) -> str:
        return f"chrome-headless-shell-{self.platform}.zip"

    @property
    def url(self) -> str:
        return f"{RELEASES}/{VERSION}/{self.platform}/{self.name}"

    def describe(self) -> dict[str, Any]:
        return {"build": self.id, "label": self.label, "size": self.size}


BUILDS: dict[tuple[str, str], Build] = {
    ("linux", "x64"): Build(
        "linux64", 125797539, "c3e50596aef52c58f8fda3c6b3411c33d34c88b177b3ed1c2243359fd3b8ba20"
    ),
    ("linux", "arm64"): Build(
        "linux-arm64", 125711061, "81ab9d4d3c301dc5fdfb6c541b9e6632b16fc819a6a854460f40a76fe2b2c476"
    ),
    ("macos", "x64"): Build(
        "mac-x64", 109130614, "8a9e4a32ba5b1a796f8b16d01896e355cf6662544d9743296394fd999d782331"
    ),
    ("macos", "arm64"): Build(
        "mac-arm64", 103778487, "94e4337b70cbc5638f0935fbc46b9f242bc7416f657e3fbe924baf348404b53d"
    ),
    ("windows", "x64"): Build(
        "win64", 123826519, "5af4c82cf4b351ec4bad4c71dcf938af14fccea8a0eb0d5c2a7b49ccc922698c"
    ),
}


def program() -> str:
    """The headless shell's program in the folder, on this system."""
    return "chrome-headless-shell.exe" if where()[0] == "windows" else "chrome-headless-shell"


class Chromium:
    """Chrome Headless Shell in `folder` (`<data>/runtimes/chromium`), as a runtime: installed,
    removed and described as llama.cpp's is (`runtimes.Runtime`), so the runtimes' operations
    and Preferences take it as they take that one."""

    id = NAME
    label = LABEL
    current = VERSION

    def __init__(self, folder: Path, environ: Callable[[], Mapping[str, str]]):
        self.folder = folder
        self.environ = environ
        # The install under way, and the last one's error until another starts.
        self.task: asyncio.Task | None = None
        self.progress: dict[str, Any] | None = None
        self.error: Value | None = None
        # Called once it's removed or replaced: the browser running it is stopped.
        self.on_replace: Callable[[], Awaitable[None]] = _nothing

    def installed(self) -> dict[str, Any] | None:
        """What `runtime.json` says of what's installed, None when there's none."""
        try:
            info = json.loads((self.folder / INFO).read_text())
        except (OSError, ValueError):
            return None
        found = isinstance(info, dict) and (self.folder / program()).is_file()
        return info if found else None

    def own(self) -> Path | None:
        """The program `JIG_CHROMIUM` names, if it does."""
        named = (self.environ().get(OWN) or "").strip()
        return Path(named).expanduser() if named else None

    def executable(self) -> Path | None:
        """The program a render runs: `JIG_CHROMIUM`'s, else the one installed."""
        own = self.own()
        if own is not None:
            return own if own.is_file() else None
        return self.folder / program() if self.installed() else None

    def choice(self, hw: hardware.Reading | None = None) -> Choice[Build]:
        found = BUILDS.get(where())
        if found is None:
            system, cpu = where()
            return Choice(
                None,
                Message(
                    "Chrome for Testing has no build for {system} on {cpu}",
                    system=system,
                    cpu=cpu or "this processor",
                ),
            )
        own = self.own()
        if own is not None:
            return Choice(
                found,
                Message("JIG_CHROMIUM names {path}, which JIG draws layouts with", path=str(own)),
            )
        return Choice(found, Message("The one build for this machine."))

    def status(self, hw: hardware.Reading) -> dict[str, Any]:
        """As Preferences shows it, as llama.cpp's is (`Runtime.status`)."""
        choice = self.choice(hw)
        installed = self.installed()
        return {
            "id": self.id,
            "label": self.label,
            "description": msg(
                "Draws layouts to PDFs and pictures (Render Layout), as the editor shows them."
            ),
            "installed": installed,
            "current": VERSION,
            "update": bool(installed and installed.get("build") != VERSION),
            "recommended": choice.build.describe() if choice.build else None,
            "why": str(choice.why),
            "why_said": choice.why.said(),
            "builds": [choice.build.describe()] if choice.build else [],
            "gpus": [],
            "driver": None,
            "installing": self.progress,
            "error": str(self.error) if self.error else None,
            "error_said": said_of(self.error),
            "workers": 0,
        }

    def build(self, hw: hardware.Reading, id: str = "") -> Build:
        found = self.choice(hw).build
        if found is None:
            raise InstallError(self.choice(hw).why)
        if id and id != found.id:
            raise InstallError(
                "There's no build {id} for this machine: there's {there}",
                id=repr(id),
                there=found.id,
            )
        return found

    async def install(self, build: Build, on_progress: Progress) -> dict[str, Any]:
        """Install `build`, stopping the browser first, since its program is replaced."""
        self.error = None
        await self.on_replace()
        try:
            return await install(build, self.folder, on_progress)
        except InstallError as e:
            self.error = reason(e)
            raise
        except OSError as e:
            self.error = Message("Couldn't install: {error}", error=e.strerror or str(e))
            raise InstallError(self.error) from e
        finally:
            self.progress = None

    async def remove(self) -> dict[str, Any] | None:
        was = self.installed()
        await self.on_replace()
        shutil.rmtree(self.folder, ignore_errors=True)
        return was


async def install(build: Build, folder: Path, on_progress: Progress) -> dict[str, Any]:
    """Download `build`, check it, unpack it beside `folder` and move it into its place, as
    llama.cpp's builds are (`runtimes/install.py`). What's saved in its `runtime.json`."""
    work = workspace(folder, build.size * ROOM)
    unpacked = work / folder.name
    try:
        await download(
            build.url,
            build.sha256,
            build.size,
            work / build.name,
            lambda n: on_progress("download", n, build.size),
            msg(
                "{name} isn't what Chrome for Testing released (its checksum doesn't match), so "
                "it wasn't installed. Try again; if it happens again, the download is being "
                "changed on the way."
            ),
        )
        on_progress("unpack", 0, 1)
        await asyncio.to_thread(_unpack, work / build.name, unpacked)
        (work / build.name).unlink()
        if not (unpacked / program()).is_file():
            raise InstallError("The download has no {program}", program=program())
        info = {
            "build": VERSION,
            "variant": build.id,
            "label": build.label,
            "installed": datetime.now(UTC).isoformat(timespec="seconds"),
            "size": sum(f.stat().st_size for f in unpacked.rglob("*") if f.is_file()),
        }
        (unpacked / INFO).write_text(json.dumps(info, indent=2))
        await replace(folder, unpacked)
        return info
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _unpack(archive: Path, into: Path) -> None:
    """The zip's one folder's files into `into`, by tar's `data` rules (`archives.unpack`), its
    programs left runnable."""
    out = into.parent / f".{archive.name}.unpacking"
    shutil.rmtree(out, ignore_errors=True)
    try:
        archives.unpack(archive, out, links=False, modes=True)
        top = list(out.iterdir())
        one = len(top) == 1 and top[0].is_dir() and not top[0].is_symlink()
        (top[0] if one else out).rename(into)
    except (tarfile.TarError, zipfile.BadZipFile, EOFError, ValueError) as e:
        raise InstallError("Couldn't unpack {name}: {error}", name=archive.name, error=e) from e
    finally:
        shutil.rmtree(out, ignore_errors=True)


async def _nothing() -> None:
    pass
