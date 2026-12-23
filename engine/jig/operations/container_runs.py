"""The Containers sidebar's Run tab (docs/editors/containers/logs-and-console.md#the-run-tab): Run
in Container, the same operation the node runs, started in the background as a pull is, so the
editor can show its output as it comes and stop it. What it writes is announced as `containers`
changing with `container_run` (`id`, `out` as [stream, text] pieces), in batches at most five times
a second, and how it ended once it has (`step`: done, failed, timeout or stopped, with `exit_code`,
`duration_ms`, `cut`, `error`, and `ending`, how what still ran was ended). Nothing is kept
once it's announced: the editor holds a container's runs until the page reloads."""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field
from typing import Any

from ..messages import said_of
from .base import Cause, Invalid, Unavailable
from .container_exec import ContainerExecOps

# Seconds between a run's announcements of what it wrote.
FLUSH = 0.2
# A run's id, which the editor makes, so what's announced before its request is answered is
# known as its own.
_ID = re.compile(r"^[A-Za-z0-9_-]{6,64}$")


@dataclass
class Running:
    id: str
    container: str
    task: asyncio.Task | None = None
    out: list[list[str]] = field(default_factory=list)
    due: asyncio.TimerHandle | None = None
    ending: str = ""


class ContainerRunOps(ContainerExecOps):
    def start_container_run(
        self,
        container: str,
        command: str,
        run_id: str,
        shell: bool = False,
        folder: str = "",
        user: str = "",
        timeout: float = 0,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Start Run in Container in the background, as the Run tab does: `run_id` (made by the
        caller) names its announcements, and stops it (`stop_container_run`); `timeout` refused
        past `Settings.container_run_most`, unless that's 0. Call it on the engine's event loop."""
        allowed, why = self._containers_rule
        if not allowed:
            raise Unavailable(why or "Containers are off")
        if not _ID.match(run_id):
            raise Invalid("“{id}” isn't a run's id", id=run_id)
        if run_id in self._container_runs:
            raise Invalid("A run {id} is going already", id=run_id)
        if not command.strip():
            raise Invalid("Give a command to run")
        most = self.settings().container_run_most
        if most and timeout > most:
            raise Invalid(
                "A run's timeout is at most {most} seconds, as Preferences › System › Containers' "
                "Longest Run Timeout (JIG_CONTAINER_RUN_MOST) sets it: 0 there for no cap",
                most=f"{most:g}",
            )
        r = self._container_runs[run_id] = Running(run_id, container)
        r.task = asyncio.create_task(
            self._container_run(r, command, shell, folder, user, max(0.0, timeout), cause)
        )
        return {"id": run_id, "container": container}

    def stop_container_run(self, run_id: str) -> dict[str, Any]:
        """Stop a run: what it runs is ended, its children too, as a timeout ends it."""
        r = self._container_runs.get(run_id)
        if r is None or r.task is None or r.task.done():
            raise Invalid("{id} isn't running", id=run_id)
        r.task.cancel()
        return {"id": run_id}

    def _run_heard(self, r: Running, text: str, stream: str) -> None:
        if r.out and r.out[-1][0] == stream:
            r.out[-1][1] += text
        else:
            r.out.append([stream, text])
        if r.due is None:
            r.due = asyncio.get_running_loop().call_later(FLUSH, self._run_flush, r)

    def _run_flush(self, r: Running) -> None:
        if r.due is not None:
            r.due.cancel()
            r.due = None
        if r.out:
            out, r.out = r.out, []
            self._changed("containers", container_run={"id": r.id, "out": out})

    def _run_ended(self, r: Running, step: str, started: float, **fields: Any) -> None:
        self._run_flush(r)
        self._container_runs.pop(r.id, None)
        took = round((time.monotonic() - started) * 1000)
        ended = {"id": r.id, "step": step, "duration_ms": took, "ending": r.ending, **fields}
        self._changed("containers", container_run=ended)

    async def _container_run(
        self,
        r: Running,
        command: str,
        shell: bool,
        folder: str,
        user: str,
        timeout: float,
        cause: Cause | None,
    ) -> None:
        started = time.monotonic()

        def ended(how: str) -> None:
            r.ending = how

        try:
            got = await self.run_in_container(
                r.container,
                command,
                shell=shell,
                folder=folder,
                user=user,
                timeout=timeout,
                on_output=lambda text, stream: self._run_heard(r, text, stream),
                on_ended=ended,
                cause=cause,
            )
        except asyncio.CancelledError:
            self._run_ended(r, "stopped", started)
            raise
        except TimeoutError as e:
            self._run_ended(r, "timeout", started, error=str(e))
        except Exception as e:  # what refused it, said as the node would say it
            self._run_ended(r, "failed", started, error=str(e), error_said=said_of(e))
        else:
            self._run_ended(r, "done", started, exit_code=got.exit_code, cut=got.cut)
