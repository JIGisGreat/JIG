"""Containers (docs/editors/containers/README.md): Docker's or Podman's, on the machine JIG runs on,
reached through the socket and kept to this machine by the loopback rule. Here, reading: the
status, each kind listed a page at a time, and one of each inspected; `container_actions.py`
and `container_images.py` manage them."""

from __future__ import annotations

import functools
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from .. import containers
from ..messages import Message, said_of
from .base import Invalid, NotFound, OperationsBase, Unavailable


class ContainerOps(OperationsBase):
    @functools.cached_property
    def _containers_rule(self) -> tuple[bool, Message | None]:
        """Whether containers may be reached, from what the engine started with: where it
        listens, and `JIG_CONTAINERS`, both read only at start
        (docs/editors/containers/access.md#access)."""
        return containers.containers_allowed(self.environment.started)

    @functools.cached_property
    def _container_shells(self) -> containers.execs.Shells:
        """Which running containers have a shell
        (docs/editors/containers/logs-and-console.md#no-shell)."""
        return containers.execs.Shells()

    @functools.cached_property
    def _container_runs(self) -> dict[str, Any]:
        """The Run tab's runs going, by id (`container_runs.py`), stopped at shutdown."""
        return {}

    @asynccontextmanager
    async def _docker(self) -> AsyncIterator[tuple[containers.Api, containers.Daemon]]:
        """The API over the socket found, refused as the rule and the socket say."""
        allowed, why = self._containers_rule
        if not allowed:
            raise Unavailable(why or "Containers are off")
        try:
            async with containers.session(self.environ()) as found:
                yield found
        except containers.Unreachable as e:
            raise Unavailable(Message(e.key, **e.values)) from e
        except containers.Missing as e:
            raise NotFound(Message(e.key, **e.values)) from e
        except containers.Refused as e:
            raise Invalid(Message(e.key, **e.values)) from e

    async def container_status(self) -> dict[str, Any]:
        """Whether containers can be reached and why not: the socket used and where it came
        from, every place tried, Docker or Podman and its version, and JIG's own container."""
        allowed, why = self._containers_rule
        out: dict[str, Any] = {
            "available": False,
            "enabled": allowed,
            "why": str(why) if why else None,
            "why_said": said_of(why),
            "socket": None,
            "source": None,
            "tried": [],
            "kind": None,
            "name": None,
            "version": None,
            "api_version": None,
            "own": None,
        }
        if not allowed:
            return out
        out["tried"] = containers.tried(self.environ())
        try:
            async with self._docker() as (api, daemon):
                _, mine = await containers.containers(api)
        except (Unavailable, NotFound, Invalid) as e:
            return {**out, "why": str(e), "why_said": said_of(e)}
        return {
            **out,
            "available": True,
            "socket": daemon.socket.path,
            "source": daemon.socket.source,
            "tried": daemon.socket.tried,
            "kind": daemon.kind,
            "name": daemon.name,
            "version": daemon.version,
            "api_version": daemon.api_version,
            "own": mine,
        }

    async def list_containers(
        self,
        offset: int = 0,
        limit: int = containers.PAGE,
        query: str = "",
        sort: str = "",
        descending: bool = False,
        show: str = "",
        grouped: bool = False,
    ) -> dict[str, Any]:
        """A page of every container, running or not, by name: id, name, state and status,
        image, created, IPs, published ports, Compose project and service, and `own`. Searched,
        narrowed to a state (`show`: running, paused, stopped), sorted by a column and grouped by
        project first, as the editor asks (docs/editors/containers/managing.md#whats-listed), with
        how many each state has (`counts`) and, grouped, each project's (`stacks`). Each running
        one on the page says whether it has a `shell`."""
        async with self._docker() as (api, _):
            items, _ = await containers.containers(api)
            out = self._containers_page(
                "containers", items, offset, limit, query, sort, descending, show, grouped
            )
            self._container_shells.keep(str(i["id"]) for i in items)
            await self._container_shells.fill(api, out["items"])
        return out

    @staticmethod
    def _containers_page(
        kind: str,
        items: list[dict[str, Any]],
        offset: int,
        limit: int,
        query: str,
        sort: str,
        descending: bool,
        show: str,
        grouped: bool = False,
    ) -> dict[str, Any]:
        order = containers.ordering
        shown = order.narrowed(kind, items, query, sort, descending, show, grouped)
        out = {**containers.page(shown, offset, limit), "counts": order.counts(kind, items)}
        if grouped:
            out["stacks"] = order.stacks(items)
        return out

    async def _containers_listed(
        self,
        kind: str,
        offset: int,
        limit: int,
        query: str = "",
        sort: str = "",
        descending: bool = False,
        show: str = "",
    ) -> dict[str, Any]:
        async with self._docker() as (api, _):
            items = await containers.listed(api, kind)
        return self._containers_page(kind, items, offset, limit, query, sort, descending, show)

    async def list_container_images(
        self, offset: int = 0, limit: int = containers.PAGE, *narrowing: Any
    ) -> dict[str, Any]:
        """A page of the images, by first tag: id, tags, size, created and the containers using
        each; searched, narrowed (used, unused, dangling) and sorted as `list_containers`."""
        return await self._containers_listed("images", offset, limit, *narrowing)

    async def list_container_networks(
        self, offset: int = 0, limit: int = containers.PAGE, *narrowing: Any
    ) -> dict[str, Any]:
        """A page of the networks, by name: id, name, driver, scope, internal and created."""
        return await self._containers_listed("networks", offset, limit, *narrowing)

    async def list_container_volumes(
        self, offset: int = 0, limit: int = containers.PAGE, *narrowing: Any
    ) -> dict[str, Any]:
        """A page of the volumes, by name: name, driver, mountpoint, created, Compose project and
        the containers using each."""
        return await self._containers_listed("volumes", offset, limit, *narrowing)

    async def _containers_inspected(self, kind: str, name: str) -> dict[str, Any]:
        async with self._docker() as (api, _):
            return await containers.inspected(api, kind, name)

    async def inspect_container(self, id: str) -> dict[str, Any]:
        """One container by id (or its start) or name: its fields as listed, and `inspect`,
        Docker's whole document, and whether it has a `shell` while it runs."""
        async with self._docker() as (api, _):
            got = await containers.inspected(api, "containers", id)
            await self._container_shells.fill(api, [got])
            return got

    async def inspect_container_image(self, id: str) -> dict[str, Any]:
        return await self._containers_inspected("images", id)

    async def inspect_container_network(self, id: str) -> dict[str, Any]:
        return await self._containers_inspected("networks", id)

    async def inspect_container_volume(self, name: str) -> dict[str, Any]:
        return await self._containers_inspected("volumes", name)
