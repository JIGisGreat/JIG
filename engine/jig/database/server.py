"""JIG's own database server (docs/architecture/database/server.md#jigs-own-server): SurrealDB's
`surreal`, one release pinned (`releases.py`), run as a child process over the data folder's
`database/`.

SurrealDB's core is under the Business Source License, which an AGPL program can't take into its
own process, so JIG runs SurrealDB's own program beside it rather than embedding it.

The server listens on a free port on this machine only. Its root user is made the first time
it starts and kept in the folder, so its password is made once too, kept in
`data/database.password` and readable only by the user (the engine connects before anyone signs
in, so it can't be one of the account's secrets); it's given in the server's environment, so it
isn't in the process list, and that environment is only what a program needs (`KEPT`), not the
engine's API keys. Its port is free when it's chosen; one another program takes before the server
binds it is tried once more on another. It never checks online for a newer version, and on
Linux it's stopped with the engine even when the engine is killed. A folder SurrealDB 2 wrote is
refused (`FROM_2`), and moved (`moving.py`)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import secrets
import time
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import httpx2 as httpx

from ..process import helpers
from ..runtimes.workers import free_port
from .names import Unavailable

log = logging.getLogger("jig")

# How long the server has to answer once started: it's ready in well under a second.
START_TIMEOUT = 30.0
# Lines of its output kept, to say why it stopped.
TAIL = 40
# What 3.x says of a folder 2.x wrote, which `moving.py` moves.
FROM_2 = "Unsupported manifest format version"
# What it says when its port was taken between choosing it and binding it: Linux and macOS's,
# then Windows'.
TAKEN = ("address already in use", "only one usage of each socket address")
# The engine's environment the server is given (and `LC_*`): what a program needs to run, its
# home, temporary folder and language, and on Windows its system folders. The rest, API keys
# and Preferences' variables, isn't the server's.
KEPT = frozenset(
    {
        "PATH",
        "HOME",
        "USERPROFILE",
        "TMPDIR",
        "TEMP",
        "TMP",
        "LANG",
        "LANGUAGE",
        "TZ",
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "WINDIR",
        "PATHEXT",
        "COMSPEC",
        "LOCALAPPDATA",
        "APPDATA",
    }
)


def environment(environ: Mapping[str, str]) -> dict[str, str]:
    """What of the engine's environment the server is given (`KEPT`): none of SurrealDB's own
    settings (`SURREAL_*`), which JIG gives, nor anything else of the engine's."""
    return {k: v for k, v in environ.items() if k.upper() in KEPT or k.startswith("LC_")}


@dataclass
class Server:
    """A running server over `folder`, signed in to as `root` with `password`."""

    folder: Path | None
    port: int
    password: str = field(repr=False)
    process: asyncio.subprocess.Process
    tail: deque[str] = field(default_factory=lambda: deque(maxlen=TAIL), repr=False)
    user: str = "root"
    # The task reading its output, held here as asyncio holds a task only weakly.
    reading: asyncio.Task[None] | None = field(default=None, repr=False)

    @property
    def url(self) -> str:
        return f"ws://127.0.0.1:{self.port}/rpc"

    def said(self) -> str:
        return "\n".join(self.tail)

    async def stop(self) -> None:
        """Stop it, and the task reading its output."""
        await helpers.end(self.process)
        if self.reading is not None:
            self.reading.cancel()
            # Waited for without taking its cancellation as this one's.
            await asyncio.wait({self.reading})


def password(path: Path) -> str:
    """The root password kept at `path`, made the first time."""
    with contextlib.suppress(FileNotFoundError):
        if kept := path.read_text().strip():
            return kept
    made = secrets.token_urlsafe(24)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(made + "\n")
    return made


class WrittenBy2(Unavailable):
    """The folder is one SurrealDB 2 wrote, which 3 can't read (`moving.py`)."""


async def start(binary: Path, folder: Path | None, root_password: str) -> Server:
    """The server over `folder` (in memory if None), once it answers; started once more on
    another port if another program took its port first."""
    try:
        return await _start(binary, folder, root_password)
    except Unavailable as e:
        if not any(t in str(e).lower() for t in TAKEN):
            raise
    log.info("SurrealDB's port was taken as it started: starting it on another")
    return await _start(binary, folder, root_password)


def _env(**more: str) -> dict[str, str]:
    return {
        **environment(os.environ),
        "SURREAL_ONLINE_VERSION_CHECK": "false",
        "SURREAL_NO_BANNER": "true",
        "SURREAL_LOG": "warn",
        **more,
    }


async def run(binary: Path, *args: str) -> None:
    """Run the program to its end (`fix`), raising what it said went wrong if it fails."""
    process = await _run(binary, *args, env=_env())
    out, _ = await process.communicate()
    if process.returncode != 0:
        raise Unavailable(
            "SurrealDB couldn't {action}: {error}",
            action=args[0],
            error=_last_error(out.decode(errors="replace")),
        )


async def _run(binary: Path, *args: str, env: dict[str, str]) -> asyncio.subprocess.Process:
    return await helpers.start(
        str(binary),
        *args,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=env,
        cwd=str(binary.parent),
    )


async def _start(binary: Path, folder: Path | None, password: str) -> Server:
    port = free_port()
    env = _env(SURREAL_USER="root", SURREAL_PASS=password, SURREAL_BIND=f"127.0.0.1:{port}")
    where = f"surrealkv://{folder}" if folder else "memory"
    process = await _run(binary, "start", where, env=env)
    server = Server(folder, port, password, process)
    server.reading = asyncio.create_task(_read(server))
    try:
        await _ready(server)
    except BaseException:
        await server.stop()
        raise
    return server


async def _read(server: Server) -> None:
    assert server.process.stdout is not None
    async for line in server.process.stdout:
        server.tail.append(line.decode(errors="replace").rstrip())


async def _ready(server: Server) -> None:
    deadline = time.monotonic() + START_TIMEOUT
    base = f"http://127.0.0.1:{server.port}"
    async with httpx.AsyncClient(base_url=base, timeout=2.0) as client:
        while True:
            if server.process.returncode is not None:
                await asyncio.sleep(0.1)  # its last words
                said = server.said()
                raise (WrittenBy2 if FROM_2 in said else Unavailable)(
                    "SurrealDB stopped as it started (exit code {returncode}): {error}",
                    returncode=server.process.returncode,
                    error=_last_error(said),
                )
            with contextlib.suppress(httpx.TransportError):
                if (await client.get("/health")).status_code == 200:
                    return
            if time.monotonic() > deadline:
                raise Unavailable(
                    "SurrealDB didn't start in {seconds} seconds", seconds=f"{START_TIMEOUT:.0f}"
                )
            await asyncio.sleep(0.02)


def _last_error(said: str) -> str:
    """What it said went wrong, without its log's time and target."""
    lines = [ln for ln in said.splitlines() if "ERROR" in ln] or said.splitlines()[-1:]
    last = lines[-1] if lines else "it said nothing"
    return last.rsplit(": ", 1)[-1].strip() if "ERROR" in last else last.strip()
