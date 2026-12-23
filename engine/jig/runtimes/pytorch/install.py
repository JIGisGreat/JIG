"""Installing the PyTorch runtime (docs/ai/models/image-runtime.md): every wheel of the build's
lock downloaded with progress and checked against its SHA-256, then a Python environment made by
uv for the engine's Python and the wheels installed into it offline, beside the runtime's folder,
and moved into its place, so a failed or stopped install leaves the one before it as it was."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

from ...messages import msg
from ...scripts import environment_python as _python
from ..install import INFO, InstallError, Progress, download, replace, workspace
from . import builds
from .builds import Build

# What installing needs, as a multiple of what it downloads: the wheels, kept until they're
# installed, and what they unpack to (four times as much for the CPU's, less for CUDA's).
ROOM = 5
# How long the new environment has to import PyTorch, the check that it works.
CHECK_TIMEOUT = 300.0


def environment_python(folder: Path) -> Path:
    """The Python of the environment in `folder`, where uv puts it on this system."""
    return _python(folder, builds.machine()[0] == "windows")


async def install(build: Build, folder: Path, on_progress: Progress) -> dict:
    """Install `build` as `folder` (replacing what's there), saying how far it's got. Returns
    what's saved in its `runtime.json`."""
    uv = shutil.which("uv")
    if uv is None:
        raise InstallError(
            "Installing PyTorch needs uv, which isn't on the PATH: install it "
            "(docs.astral.sh/uv), as JIG's Docker image has it."
        )
    work = workspace(folder, int(build.size * ROOM))
    try:
        wheels = work / "wheels"
        wheels.mkdir()
        done = 0
        for w in build.wheels:
            await download(
                w.url,
                w.sha256,
                w.size,
                wheels / w.name,
                lambda n, d=done: on_progress("download", d + n, build.size),
                msg(
                    "{name} isn't what JIG's lock names (its checksum doesn't match), so it "
                    "wasn't installed. Try again; if it happens again, the download is being "
                    "changed on the way."
                ),
            )
            done += w.size
        on_progress("unpack", 0, 1)
        made = work / folder.name
        await _run(uv, "venv", "--quiet", "--relocatable", "--python", sys.executable, str(made))
        python = environment_python(made)
        await _run(
            uv, "pip", "install", "--quiet", "--offline", "--no-index", "--no-deps", "--no-cache",
            "--link-mode", "copy", "--python", str(python),
            *(str(wheels / w.name) for w in build.wheels),
        )  # fmt: skip
        shutil.rmtree(wheels)
        await _run(
            str(python),
            "-I",
            "-c",
            "import torch, safetensors, spandrel, cv2",
            timeout=CHECK_TIMEOUT,
        )
        info = {
            "build": builds.release(),
            "variant": build.id,
            "packages": build.packages,
            "label": build.label,
            "python": builds.python(),
            "installed": datetime.now(UTC).isoformat(timespec="seconds"),
            "size": sum(f.stat().st_size for f in made.rglob("*") if f.is_file()),
        }
        (made / INFO).write_text(json.dumps(info, indent=2))
        await replace(folder, made)
        return info
    finally:
        shutil.rmtree(work, ignore_errors=True)


async def _run(*args: str, timeout: float | None = None) -> None:
    """Run uv or the new environment's Python, an InstallError with its last words when it
    fails. Stopped, it's stopped too."""
    # uv's settings are JIG's here: none of the engine's project or environment, and never a
    # Python downloaded, since the environment is for the engine's own.
    env = {k: v for k, v in os.environ.items() if not k.startswith("UV_") and k != "VIRTUAL_ENV"}
    env |= {"UV_NO_CONFIG": "1", "UV_PYTHON_DOWNLOADS": "never"}
    process = await asyncio.create_subprocess_exec(
        *args,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=env,
    )
    try:
        out, _ = await asyncio.wait_for(process.communicate(), timeout)
    except TimeoutError:
        await _kill(process)
        raise InstallError("PyTorch didn't start in the new environment") from None
    except BaseException:
        await _kill(process)
        raise
    if process.returncode:
        said = "\n".join(out.decode(errors="replace").strip().splitlines()[-10:])
        raise InstallError(f"Couldn't install PyTorch:\n{said}".rstrip())


async def _kill(process: asyncio.subprocess.Process) -> None:
    with contextlib.suppress(ProcessLookupError):
        process.kill()
    await process.wait()
