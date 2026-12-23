"""A container's actions and a stack's (docs/editors/containers/managing.md#actions): started,
stopped, restarted, paused, resumed, killed, renamed, removed and made, and a Compose project's
containers started or stopped together. JIG's own container is refused what would stop it;
each change is logged, saying who asked."""

from __future__ import annotations

from typing import Any

from .. import containers
from ..messages import Message, msg
from .base import Cause, Invalid, describe, user
from .containers import ContainerOps
from .errors import Unconfirmed

# What Create says when it made the container but Docker refused to start it.
NOT_STARTED = msg("Created {name}, but it couldn't be started: {why}")

# The log's words for each action.
DONE = {
    "start": "Started",
    "stop": "Stopped",
    "restart": "Restarted",
    "pause": "Paused",
    "resume": "Resumed",
    "kill": "Killed",
}


class ContainerActionOps(ContainerOps):
    async def _act(self, id: str, action: str, cause: Cause | None, **given: Any) -> dict:
        async with self._docker() as (api, _):
            got = await containers.acting.act(api, id, action, **given)
        if got["changed"]:
            self._done(f"{DONE[action]} container {got['name']}", cause)
        return got

    async def start_container(self, id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Start a container: its `id`, `name`, and `changed`, false when it was running."""
        return await self._act(id, "start", cause)

    async def stop_container(
        self, id: str, timeout: int = 10, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Stop a container, killing it if it hasn't stopped after `timeout` seconds; refused for
        JIG's own. `changed` is false when it was stopped."""
        return await self._act(id, "stop", cause, timeout=timeout)

    async def restart_container(
        self, id: str, timeout: int = 10, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Stop a container and start it again; refused for JIG's own."""
        return await self._act(id, "restart", cause, timeout=timeout)

    async def pause_container(self, id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Freeze a running container's processes; refused for JIG's own."""
        return await self._act(id, "pause", cause)

    async def resume_container(self, id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Let a paused container's processes go on."""
        return await self._act(id, "resume", cause)

    async def kill_container(
        self, id: str, signal: str = "SIGKILL", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Send a running container's main process a signal, SIGKILL unless another is given;
        refused for JIG's own."""
        return await self._act(id, "kill", cause, signal=signal)

    async def rename_container(
        self, id: str, name: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Give a container a new name: its `id`, `name` and the name it `was`."""
        async with self._docker() as (api, _):
            got = await containers.acting.rename(api, id, name)
        self._done(f"Renamed container {got['was']} to {got['name']}", cause)
        return got

    async def remove_container(
        self,
        id: str,
        force: bool = False,
        volumes: bool = False,
        confirm: bool = False,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Remove a container, stopping it first when `force`; with `volumes`, its anonymous
        volumes and their data too, which only `confirm` allows
        (docs/editors/containers/managing.md#asked-first). Refused for JIG's own."""
        if volumes and not confirm:
            raise Unconfirmed(
                "Removing {name} with its volumes deletes their data: confirm it first", name=id
            )
        async with self._docker() as (api, _):
            got = await containers.acting.remove(api, id, force, volumes)
        with_volumes = " and its volumes" if volumes else ""
        self._done(f"Removed container {got['name']}{with_volumes}", cause)
        return got

    async def create_container(
        self,
        image: str,
        name: str = "",
        ports: Any = (),
        volumes: Any = (),
        environment: Any = None,
        restart: str = "no",
        start: bool = False,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Make a container from an image here, as Add Container's short form gives it
        (docs/editors/containers/managing.md#creating-one), and start it when `start`: its `id`,
        `name`, Docker's `warnings` and whether it `started`. Made but refused its start, it's
        left made, never removed, and `warning` says why (`warning_said` beside it)."""
        async with self._docker() as (api, _):
            got = await containers.creating.create(
                api, image, name, ports, volumes, environment, restart
            )
            self._done(f"Created container {got['name']} from {image.strip()}", cause)
            if not start:
                return {**got, "started": False}
            try:
                await containers.acting.act(api, got["id"], "start")
            except (containers.Refused, containers.Missing) as e:
                said = Message(NOT_STARTED, name=got["name"], why=e)
                self.log.warning(str(said), by=describe(cause or user()), operation=True)
                return {**got, "started": False, "warning": str(said), "warning_said": said.said()}
            self._done(f"Started container {got['name']}", cause)
        return {**got, "started": True}

    async def _stack(self, project: str, action: str, cause: Cause | None) -> dict[str, Any]:
        async with self._docker() as (api, _):
            got = await containers.acting.stack(api, project, action)
        if got["done"]:
            names = ", ".join(got["done"])
            self._done(f"{DONE[action]} stack {got['project']}: {names}", cause)
        if got["failed"]:
            first = got["failed"][0]
            raise Invalid(
                Message(
                    "{n} of stack {project}'s containers couldn't be changed: {name}, {error}",
                    n=len(got["failed"]),
                    project=got["project"],
                    name=first["name"],
                    error=first["error"],
                )
            )
        return got

    async def start_container_stack(
        self, project: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Start every container of a Compose project that isn't running, by its
        `com.docker.compose.project` label, resuming a paused one: the `project`, the names
        `done`, and those that `failed`, with why, after trying the rest."""
        return await self._stack(project, "start", cause)

    async def stop_container_stack(
        self, project: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Stop every running container of a Compose project, skipping JIG's own, named in
        `skipped`."""
        return await self._stack(project, "stop", cause)
