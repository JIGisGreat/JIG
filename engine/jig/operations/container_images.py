"""Images, networks and volumes managed (docs/editors/containers/managing.md#actions): an image
pulled in the background as a model is downloaded, its progress announced as `containers` changes
with `pull`, and stopped; images, networks and volumes removed, made and pruned, with what can't be
undone asked first. Each change is logged, saying who asked."""

from __future__ import annotations

import asyncio
import contextlib
import functools
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .. import containers
from .base import Cause, Invalid, NotFound, Unavailable
from .containers import ContainerOps
from .errors import Unconfirmed

# How often a pull's progress is announced, in seconds, as a download's is.
PROGRESS_EVERY = 0.25


@dataclass
class Pull:
    image: str
    task: asyncio.Task | None = None
    progress: dict[str, Any] = field(default_factory=dict)


class ContainerImageOps(ContainerOps):
    @functools.cached_property
    def _pulls(self) -> dict[str, Pull]:
        return {}

    # ── Pulling ─────────────────────────────────────────────────────────────

    def _pull_changed(self, image: str, **progress: Any) -> None:
        self._changed("containers", pull={"image": image, **progress})

    def start_container_image_pull(
        self, image: str, tag: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Start pulling an image (`nginx`, `nginx:1.27`, `ghcr.io/o/app`) at `tag`, `latest`
        when neither gives one; one going already is that one. Its progress is announced as
        `containers` changes with `pull`: `image`, `step` (download, extract, then done,
        failed or stopped), bytes `done` of `total` known, `layers`, and `error`."""
        allowed, why = self._containers_rule
        if not allowed:
            raise Unavailable(why or "Containers are off")
        try:
            _, _, shown = containers.pulling.reference(image, tag)
        except containers.Missing as e:
            raise Invalid(str(e)) from e
        p = self._pulls.get(shown)
        if p and p.task and not p.task.done():
            return self._pull_status(p)
        p = self._pulls[shown] = Pull(shown, progress={"step": "download", "done": 0, "total": 0})
        p.task = asyncio.create_task(self._pull(p, cause))
        # Its failure is said through the event and the log, not raised here.
        p.task.add_done_callback(lambda t: t.cancelled() or t.exception())
        self._pull_changed(shown, **p.progress)
        return self._pull_status(p)

    @staticmethod
    def _pull_status(p: Pull) -> dict[str, Any]:
        return {"image": p.image, **p.progress}

    async def _pull(self, p: Pull, cause: Cause | None) -> dict[str, Any]:
        said = [0.0]

        def progress(got: dict[str, Any]) -> None:
            p.progress = got
            now = time.monotonic()
            if now - said[0] >= PROGRESS_EVERY:
                said[0] = now
                self._pull_changed(p.image, **got)

        try:
            async with self._docker() as (api, _):
                got = await containers.pulling.pull(api, p.image, "", progress)
        except asyncio.CancelledError:
            self._pulls.pop(p.image, None)
            self._pull_changed(p.image, **{**p.progress, "step": "stopped"})
            raise
        except (Unavailable, NotFound, Invalid) as e:
            self._pulls.pop(p.image, None)
            self.log.error(f"Couldn't pull {p.image}: {e}", source="jig")
            self._pull_changed(p.image, **{**p.progress, "step": "failed", "error": str(e)})
            raise
        self._pulls.pop(p.image, None)
        self._done(f"Pulled image {p.image}", cause)
        self._pull_changed(p.image, **{**p.progress, "step": "done"})
        return got

    async def pull_container_image(
        self,
        image: str,
        tag: str = "",
        on_progress: Callable[[dict[str, Any]], None] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Pull an image and wait for it: its `image` (name:tag) and `id`. Stopped waiting,
        the pull goes on."""
        status = self.start_container_image_pull(image, tag, cause)
        p = self._pulls[status["image"]]
        task = p.task
        assert task is not None
        while not task.done():
            await asyncio.wait({task}, timeout=0.1)
            if on_progress:
                on_progress(p.progress)
        if task.cancelled():
            raise Unavailable("Pulling {image} was stopped", image=p.image)
        return task.result()

    def container_image_pulls(self) -> dict[str, Any]:
        """The pulls going, each as its progress is announced."""
        return {"pulls": [self._pull_status(p) for p in self._pulls.values()]}

    def stop_container_image_pull(self, image: str) -> dict[str, Any]:
        """Stop a pull: Docker stops with it, keeping the layers it has."""
        p = self._pulls.get(image.strip())
        if p is None or p.task is None or p.task.done():
            raise Invalid("{image} isn't being pulled", image=image)
        p.task.cancel()
        return {"image": p.image}

    async def stop_container_pulls(self) -> None:
        """At shutdown: every pull stopped."""
        for p in list(self._pulls.values()):
            if p.task and not p.task.done():
                p.task.cancel()
                with contextlib.suppress(BaseException):
                    await p.task

    # ── Images ──────────────────────────────────────────────────────────────

    async def remove_container_image(
        self, image: str, force: bool = False, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Remove an image's tag, and the image when it was its last (`untagged`, `deleted`);
        `force` removes one a stopped container uses. Refused for JIG's own container's."""
        async with self._docker() as (api, _):
            got = await containers.managing.remove_image(api, image, force)
        self._done(f"Removed image {got['image']}", cause)
        return got

    async def prune_container_images(
        self, confirm: bool = False, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Delete every dangling image, untagged and used by no container, which only `confirm`
        allows: the ids `deleted` and the bytes `reclaimed`."""
        if not confirm:
            raise Unconfirmed("Pruning deletes every dangling image: confirm it first")
        async with self._docker() as (api, _):
            got = await containers.managing.prune_images(api)
        self._done(f"Pruned images: {len(got['deleted'])} deleted", cause)
        return got

    # ── Networks ────────────────────────────────────────────────────────────

    async def create_container_network(
        self, name: str, driver: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Make a network, with `driver` (bridge when empty): its `id` and `name`."""
        async with self._docker() as (api, _):
            got = await containers.managing.create_network(api, name, driver)
        self._done(f"Created network {got['name']}", cause)
        return got

    async def remove_container_network(
        self, network: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Remove a network no container is on; refused for JIG's own container's."""
        async with self._docker() as (api, _):
            got = await containers.managing.remove_network(api, network)
        self._done(f"Removed network {got['name']}", cause)
        return got

    async def connect_container_network(
        self, network: str, container: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Connect a container to a network: the `network`, the container's `container` name and
        `id`."""
        async with self._docker() as (api, _):
            got = await containers.managing.connect(api, network, container, True)
        self._done(f"Connected container {got['container']} to network {got['network']}", cause)
        return got

    async def disconnect_container_network(
        self, network: str, container: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Disconnect a container from a network; refused for JIG's own."""
        async with self._docker() as (api, _):
            got = await containers.managing.connect(api, network, container, False)
        self._done(
            f"Disconnected container {got['container']} from network {got['network']}", cause
        )
        return got

    # ── Volumes ─────────────────────────────────────────────────────────────

    async def create_container_volume(
        self, name: str = "", driver: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Make a volume, with `driver` (local when empty), named by Docker when `name` is
        empty: its `name`."""
        async with self._docker() as (api, _):
            got = await containers.managing.create_volume(api, name, driver)
        self._done(f"Created volume {got['name']}", cause)
        return got

    async def remove_container_volume(
        self, name: str, confirm: bool = False, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Remove a volume no container uses, and its data, which only `confirm` allows; refused
        for one JIG's own container uses."""
        if not confirm:
            raise Unconfirmed(
                "Removing volume {name} deletes its data: confirm it first", name=name
            )
        async with self._docker() as (api, _):
            got = await containers.managing.remove_volume(api, name)
        self._done(f"Removed volume {got['name']}", cause)
        return got

    async def prune_container_volumes(
        self, every: bool = False, confirm: bool = False, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Delete every volume no container uses, and its data, which only `confirm` allows: on
        Docker 23 and newer only anonymous ones unless `every`. The names `deleted` and the
        bytes `reclaimed`."""
        if not confirm:
            raise Unconfirmed("Pruning deletes every unused volume's data: confirm it first")
        async with self._docker() as (api, _):
            got = await containers.managing.prune_volumes(api, every)
        self._done(f"Pruned volumes: {len(got['deleted'])} deleted", cause)
        return got
