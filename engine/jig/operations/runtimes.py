"""JIG's own runtimes (docs/ai/models/runtime.md), llama.cpp and PyTorch, and Chromium,
which draws layouts (docs/editors/layout-editor/running-and-rendering.md#rendering): what's
installed and what suits this machine, installing one with progress, and removing it."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Callable
from typing import Any

from .. import hardware, machine, rendering, runtimes
from ..runtimes import pytorch
from .base import Cause, Invalid, NotFound, OperationsBase, Unavailable

Runtime = runtimes.Runtime | pytorch.PyTorch | rendering.Chromium
# How often an install's progress is announced, in seconds.
PROGRESS_EVERY = 0.25


class RuntimeOps(OperationsBase):
    # ── Runtimes (docs/ai/models/runtime.md#installed-from-preferences) ─────────────

    def _runtimes(self) -> dict[str, Runtime]:
        return {
            runtimes.NAME: self.runtime,
            pytorch.NAME: self.pytorch,
            rendering.NAME: self.chromium,
        }

    def _named_runtime(self, runtime: str) -> Runtime:
        """The runtime `runtime` names, llama.cpp when it's empty."""
        found = self._runtimes().get(runtime.strip() or runtimes.NAME)
        if found is None:
            raise NotFound(
                "There's no runtime {runtime}: there's {list}",
                runtime=repr(runtime),
                list=", ".join(self._runtimes()),
            )
        return found

    def runtimes(self) -> list[dict[str, Any]]:
        """Each runtime as Preferences shows it (`Runtime.status`). It reads the GPUs, so it's
        called in a thread (a node's `run`, the API's `to_thread`)."""
        hw = hardware.reading()
        return [r.status(hw) for r in self._runtimes().values()]

    def machine_state(self) -> dict[str, Any]:
        """The engine machine's state (`machine.state`): storage under the data, files, cache and
        models folders, CPU, memory and GPUs, and the builds of the runtimes that run models. It
        can run `nvidia-smi`, so it's called in a thread."""
        places = {
            "data": self.paths.data,
            "files": self.paths.files,
            "cache": self.paths.cache,
            "models": self.paths.models,
        }
        built = [
            machine.runtime_build(r.label, r.installed()) for r in (self.runtime, self.pytorch)
        ]
        return machine.state(places, built)

    async def start_runtime_install(
        self, runtime: str = "", build: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Start installing a runtime's `build` (the one that suits this machine when empty),
        unless an install is already under way, and say how it stands. Its progress is announced
        as `runtimes` changes with `progress` and the `runtime`'s id."""
        r = self._named_runtime(runtime)
        # Read before the check, so nothing is awaited between it and the task it starts.
        hw = await hardware.read()
        if r.task is None or r.task.done():
            try:
                chosen = r.build(hw, build.strip())
            except runtimes.InstallError as e:
                raise Invalid(str(e)) from e
            r.progress = {
                "build": chosen.id,
                "label": chosen.label,
                "step": "download",
                "done": 0,
                "total": chosen.size,
            }
            r.task = asyncio.create_task(self._install(r, chosen, cause))
            # Its failure is said through the runtime's status and the log, not raised here.
            r.task.add_done_callback(lambda t: t.cancelled() or t.exception())
            self._changed("runtimes", progress=r.progress, runtime=r.id)
        return r.status(hw)

    async def _install(
        self,
        r: Runtime,
        chosen: Any,
        cause: Cause | None,
    ) -> dict[str, Any]:
        said = [0.0]

        def progress(step: str, done: int, total: int) -> None:
            r.progress = {**(r.progress or {}), "step": step, "done": done, "total": total}
            now = time.monotonic()
            if now - said[0] >= PROGRESS_EVERY or step == "unpack":
                said[0] = now
                self._changed("runtimes", progress=r.progress, runtime=r.id)

        name = f"{r.label} {r.current} ({chosen.label})"
        try:
            info = await r.install(chosen, progress)  # type: ignore[arg-type]
        except runtimes.InstallError as e:
            self.log.error(f"Couldn't install {name}: {e}", source="jig")
            raise
        finally:
            self._changed("runtimes")
        if missing := info.pop("converter_missing", None):
            self.log.warning(
                f"Installed {name} without its converter, so it can't convert models until "
                f"it's updated: {missing}",
                source="jig",
            )
        self._done(f"Installed {name}", cause, runtime=r.id)
        return info

    async def install_runtime(
        self,
        runtime: str = "",
        build: str = "",
        on_progress: Callable[[dict[str, Any]], None] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Install a runtime and wait for it, or for the install already under way; what's
        installed. Stopped waiting, the install goes on."""
        r = self._named_runtime(runtime)
        await self.start_runtime_install(runtime, build, cause)
        task = r.task
        assert task is not None
        while not task.done():
            await asyncio.wait({task}, timeout=0.1)
            if on_progress and r.progress:
                on_progress(r.progress)
        if task.cancelled():
            raise Unavailable("Installing {label} was stopped", label=r.label)
        try:
            return task.result()
        except runtimes.InstallError as e:
            raise Unavailable(str(e)) from e

    async def cancel_runtime_install(self, runtime: str = "") -> dict[str, Any]:
        """Stop the install under way, leaving what was installed before as it was."""
        r = self._named_runtime(runtime)
        hw = await hardware.read()
        if r.task is None or r.task.done():
            raise Invalid("{label} isn't being installed", label=r.label)
        r.task.cancel()
        return r.status(hw)

    async def remove_runtime(self, runtime: str = "", cause: Cause | None = None) -> dict[str, Any]:
        """Remove a runtime, stopping its workers; its models stay. What was installed."""
        r = self._named_runtime(runtime)
        if r.task is not None and not r.task.done():
            raise Invalid("{label} is being installed: stop that first", label=r.label)
        was = await r.remove()
        if was is None:
            raise NotFound("{label} isn't installed", label=r.label)
        self._done(f"Removed {r.label} {was.get('build')}", cause, runtime=r.id)
        self._changed("runtimes")
        return was

    async def stop_runtimes(self) -> None:
        """At shutdown: the installs stopped and every worker with them."""
        for r in self._runtimes().values():
            if r.task is not None and not r.task.done():
                r.task.cancel()
                with contextlib.suppress(BaseException):
                    await r.task
        await self.runtime.workers.stop_all()
        await self.pytorch.stop()
        await self.renderer.stop()
