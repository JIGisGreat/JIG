"""The PyTorch runtime's worker (docs/ai/models/image-runtime.md): one process, the runtime's
Python running `serve.py`, holding the parts loaded. It's started when a part is first loaded
and stopped when the last is unloaded, which gives all its memory back.

As llama.cpp's workers are (`runtimes/workers.py`), it listens on a free port on this machine
only, answers only JIG, with a key given in its environment, and is stopped with the engine even
when the engine is killed (`process/helpers.py`)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import secrets
import time
from collections import deque
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx2 as httpx

from ...process import helpers
from ..workers import TAIL, WorkerError, free_port

SERVE = Path(__file__).with_name("serve.py")
# How long it has to start: importing PyTorch from a slow disk takes a while.
START_TIMEOUT = 120.0
# How long a request may take: loading a part of 20 GB from a slow disk takes minutes.
REQUEST_TIMEOUT = 900.0
# The status it answers with when the GPU ran out of memory.
OUT_OF_MEMORY = 507


class OutOfMemory(WorkerError):
    """The GPU ran out of memory for a step, or moving a part onto it."""


def _error(status: int, said: str | None) -> WorkerError:
    kind = OutOfMemory if status == OUT_OF_MEMORY else WorkerError
    return kind(said or f"PyTorch's worker said {status}")


@dataclass
class Worker:
    process: asyncio.subprocess.Process
    port: int
    key: str
    started: float = field(default_factory=time.time)
    # What `/health` said: PyTorch's version, CUDA's, and the GPU it uses (None for none).
    health: dict[str, Any] = field(default_factory=dict)
    # The parts it holds, by name, as it last described them: path, size and device.
    parts: dict[str, dict[str, Any]] = field(default_factory=dict)
    tail: deque[str] = field(default_factory=lambda: deque(maxlen=TAIL))
    # The task reading its output, held here as asyncio holds a task only weakly.
    reading: asyncio.Task[None] | None = field(default=None, repr=False)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def alive(self) -> bool:
        return self.process.returncode is None

    def said(self) -> str:
        return "\n".join(self.tail)

    async def ask(self, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        """Its answer to a request, a WorkerError with what it said when it fails."""
        headers = {"Authorization": f"Bearer {self.key}"}
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                if body is None:
                    res = await client.get(self.url + path, headers=headers)
                else:
                    res = await client.post(self.url + path, headers=headers, json=body)
        except httpx.TransportError as e:
            if not self.alive:
                raise WorkerError(self.stopped()) from e
            raise WorkerError("PyTorch's worker didn't answer: {error}", error=e) from e
        try:
            answer = res.json()
        except ValueError:
            answer = {}
        if res.status_code != 200:
            raise _error(res.status_code, answer.get("error"))
        return answer

    async def stream(self, path: str, body: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        """Its answer to a request it answers a line at a time (Sample's steps), each line as
        it comes; a line with an `error` is a WorkerError. Leaving early closes the request,
        which stops the worker at its next line."""
        headers = {"Authorization": f"Bearer {self.key}"}
        try:
            async with (
                httpx.AsyncClient(timeout=httpx.Timeout(REQUEST_TIMEOUT)) as client,
                client.stream("POST", self.url + path, headers=headers, json=body) as res,
            ):
                if res.status_code != 200:
                    await res.aread()
                    try:
                        said = res.json().get("error")
                    except ValueError:
                        said = None
                    raise _error(res.status_code, said)
                async for line in res.aiter_lines():
                    if not line.strip():
                        continue
                    value = json.loads(line)
                    if "error" in value:
                        raise _error(value.get("status", 500), value["error"])
                    yield value
        except httpx.TransportError as e:
            if not self.alive:
                raise WorkerError(self.stopped()) from e
            raise WorkerError("PyTorch's worker didn't answer: {error}", error=e) from e

    def stopped(self) -> str:
        return f"PyTorch's worker stopped (exit code {self.process.returncode}):\n{self.said()}"


async def start(python: Path, environ: Mapping[str, str]) -> Worker:
    """The worker, started with the runtime's `python`, once it answers."""
    port, key = free_port(), secrets.token_urlsafe(24)
    # Offline: the worker never asks a hub for anything, each family's configuration shipped.
    # PyTorch's memory grown in place rather than in blocks of fixed sizes, so parts moved on and
    # off the GPU don't leave it in pieces too small for a step (unless the user's said otherwise).
    env = {
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        **environ,
        "JIG_WORKER_KEY": key,
        "JIG_WORKER_PORT": str(port),
        "HF_HUB_OFFLINE": "1",
    }
    process = await helpers.start(
        str(python),
        "-I",
        str(SERVE),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=env,
        cwd=str(python.parent.parent),
    )
    w = Worker(process, port, key)
    w.reading = asyncio.create_task(_read(w))
    try:
        await _ready(w)
    except BaseException:
        await helpers.end(w.process)
        w.reading.cancel()
        raise
    return w


async def _read(w: Worker) -> None:
    assert w.process.stdout is not None
    async for line in w.process.stdout:
        w.tail.append(line.decode(errors="replace").rstrip())


async def _ready(w: Worker) -> None:
    deadline = time.monotonic() + START_TIMEOUT
    while True:
        if not w.alive:
            await asyncio.sleep(0.1)  # its last words
            raise WorkerError(w.stopped().rstrip())
        with contextlib.suppress(WorkerError):
            w.health = await w.ask("/health")
            return
        if time.monotonic() > deadline:
            raise WorkerError(
                "PyTorch's worker didn't start in {seconds} seconds", seconds=f"{START_TIMEOUT:.0f}"
            )
        await asyncio.sleep(0.25)
