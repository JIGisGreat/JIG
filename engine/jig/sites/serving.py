"""Starting the public server (docs/library/sites/public-server.md): `public.py` as a helper of
the engine's, when `JIG_PUBLIC_PORT` turns it on, stopped with it."""

from __future__ import annotations

import asyncio
import contextlib
import errno
import ipaddress
import os
import socket
import sys
import time
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from ..messages import Wrong
from ..process import helpers

# How long it has to start listening, in seconds.
START_TIMEOUT = 15.0
# What of the engine's environment it's given: enough for Python to run, none of the user's
# variables or secrets.
KEPT = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL", "PYTHONPATH")


@dataclass
class Where:
    host: str
    port: int

    @property
    def url(self) -> str:
        """Its address from this machine."""
        host = self.host
        if host in ("0.0.0.0", "::", "127.0.0.1", "::1", ""):
            host = "localhost"
        elif ":" in host:
            host = f"[{host}]"
        return f"http://{host}:{self.port}"


def where(environ: Mapping[str, str]) -> Where | None:
    """Where the public server listens: on `JIG_PUBLIC_PORT`, at `JIG_PUBLIC_HOST` or else where
    the engine does. None when it's off; `Wrong` for a port that can't be."""
    text = (environ.get("JIG_PUBLIC_PORT") or "").strip()
    if not text:
        return None
    try:
        port = int(text)
    except ValueError:
        port = 0
    if not 0 < port < 65536:
        raise Wrong("JIG_PUBLIC_PORT is {port}, not a port", port=text)
    if str(port) == (environ.get("JIG_PORT") or "8730").strip():
        raise Wrong("JIG_PUBLIC_PORT is {port}, JIG's own port", port=text)
    host = (environ.get("JIG_PUBLIC_HOST") or environ.get("JIG_HOST") or "127.0.0.1").strip()
    return Where(host, port)


@dataclass
class Serving:
    where: Where
    process: asyncio.subprocess.Process
    tail: deque[str] = field(default_factory=lambda: deque(maxlen=20))
    reading: asyncio.Task | None = None
    stopping: bool = False


async def start(
    at: Where,
    sites: Path,
    public: Path,
    said: Callable[[str], None],
    forms: Path | None = None,
    trusted: list[str] | None = None,
) -> Serving:
    """Start it and wait until it listens; `Wrong`, with its last words, if it stops instead.
    What it says after (it says only what's wrong) goes to `said`. `forms` is where it leaves
    what visitors send, `trusted` the proxies whose `X-Forwarded-For` it believes."""
    _free(at)
    env = {k: v for k in KEPT if (v := os.environ.get(k))}
    process = await helpers.start(
        sys.executable,
        "-m",
        "jig.sites.public",
        "--host",
        at.host,
        "--port",
        str(at.port),
        "--sites",
        str(sites),
        "--public",
        str(public),
        *(["--forms", str(forms)] if forms is not None else []),
        "--trusted",
        ",".join(trusted or ["127.0.0.1", "::1"]),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=env,
    )
    serving = Serving(at, process)
    serving.reading = asyncio.create_task(_read(serving, said))
    try:
        await _ready(serving)
    except BaseException:
        await stop(serving)
        raise
    return serving


def _free(at: Where) -> None:
    """Refuse a port something else listens on, which waiting for it to listen would take
    for the server's."""
    family = socket.AF_INET6 if ":" in at.host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as s:
        if sys.platform != "win32":  # elsewhere it means sharing it
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((at.host, at.port))
        except OSError as e:
            raise _cant(at, e) from None


def _is_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return True


def _cant(at: Where, e: OSError) -> Wrong:
    """What it couldn't listen on and the likely reason: a name rather than an address
    (`JIG_PUBLIC_HOST` is where it listens, not the site's name, H91), or a port in use."""
    error = e.strerror or str(e)
    if e.errno == errno.EADDRINUSE:
        return Wrong(
            "The public server can't listen on {host}:{port}: {error}. Something else is using "
            "that port: change JIG_PUBLIC_PORT.",
            host=at.host,
            port=at.port,
            error=error,
        )
    if not _is_address(at.host) or e.errno == errno.EADDRNOTAVAIL:
        return Wrong(
            "The public server couldn't listen on {host}: {error}. JIG_PUBLIC_HOST is the "
            "address it listens on, such as 0.0.0.0, not the site's name, which is set as the "
            "site's Address.",
            host=at.host,
            error=error,
        )
    return Wrong(
        "The public server can't listen on {host}:{port}: {error}",
        host=at.host,
        port=at.port,
        error=error,
    )


async def _read(serving: Serving, said: Callable[[str], None]) -> None:
    assert serving.process.stdout is not None
    async for line in serving.process.stdout:
        text = line.decode(errors="replace").rstrip()
        serving.tail.append(text)
        if text and not serving.stopping:
            said(text)
    code = await serving.process.wait()
    if not serving.stopping:
        said(f"The public server stopped (exit code {code})")


async def _ready(serving: Serving) -> None:
    host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(serving.where.host, serving.where.host)
    deadline = time.monotonic() + START_TIMEOUT
    while True:
        if serving.process.returncode is not None:
            await asyncio.sleep(0.1)  # its last words
            raise Wrong(
                "The public server stopped as it started: {error}",
                error=" ".join(serving.tail) or f"exit code {serving.process.returncode}",
            )
        try:
            _, writer = await asyncio.open_connection(host, serving.where.port)
        except OSError:
            if time.monotonic() > deadline:
                raise Wrong("The public server didn't start in time") from None
            await asyncio.sleep(0.1)
            continue
        writer.close()
        with contextlib.suppress(OSError):
            await writer.wait_closed()
        return


async def stop(serving: Serving) -> None:
    serving.stopping = True
    await helpers.end(serving.process)
    if serving.reading is not None:
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await serving.reading
