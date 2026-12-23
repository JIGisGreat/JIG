"""Endpoints: JIG's own runtimes (docs/ai/models/runtime.md#installed-from-preferences) and the
engine machine's state (docs/editors/preferences/models.md#machine). Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

import asyncio

from fastapi import FastAPI
from pydantic import BaseModel

from .common import Engine, aop, op


class RuntimeBuild(BaseModel):
    # The build to install; empty for the one that suits this machine.
    build: str = ""


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    # Reading the GPU runs nvidia-smi, so status is read in a thread; starting and stopping an
    # install are on the event loop, where its task runs, and read it in a thread first.

    @app.get("/api/runtimes")
    async def list_runtimes() -> dict:
        return {"runtimes": await asyncio.to_thread(op, ops.runtimes)}

    @app.post("/api/runtimes/{runtime}/install")
    async def install_runtime(runtime: str, body: RuntimeBuild) -> dict:
        return await aop(ops.start_runtime_install, runtime, body.build)

    @app.post("/api/runtimes/{runtime}/cancel")
    async def cancel_runtime_install(runtime: str) -> dict:
        return await aop(ops.cancel_runtime_install, runtime)

    @app.delete("/api/runtimes/{runtime}")
    async def remove_runtime(runtime: str) -> dict:
        return await aop(ops.remove_runtime, runtime)

    # The machine's state, asked every two seconds while Preferences shows it: cheap, but a
    # first reading of the CPU waits a moment and the GPUs' can run nvidia-smi, so in a thread.

    @app.get("/api/system/state")
    async def system_state() -> dict:
        return await asyncio.to_thread(op, ops.machine_state)
