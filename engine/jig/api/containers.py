"""Endpoints: containers (docs/editors/containers/managing.md#operations-and-nodes), thin adapters
over `Operations`. Each refused with 503 when containers are off or can't be reached, and the
status says why; what can't be undone is refused with 409 `confirm` until it's confirmed."""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .common import Engine, aop, op

PAGE = 50


class Stopping(BaseModel):
    """Stop's and Restart's: seconds to wait before killing it, as the nodes bound it."""

    timeout: int = Field(default=10, ge=0, le=600)


class Killing(BaseModel):
    signal: str = "SIGKILL"


class Renaming(BaseModel):
    name: str


class NewContainer(BaseModel):
    """Add Container's short form (docs/editors/containers/managing.md#creating-one)."""

    image: str
    name: str = ""
    # As `docker run -p` takes them: 8080:80, 127.0.0.1:8080:80/tcp.
    ports: list[str] = []
    # As `docker run -v` takes them: data:/var/lib/data, /srv/site:/usr/share/nginx/html:ro.
    volumes: list[str] = []
    # Names and values, or NAME=value lines.
    environment: dict[str, str] | list[str] = {}
    restart: str = "no"
    start: bool = False


class NewPull(BaseModel):
    image: str
    tag: str = ""


class Confirmed(BaseModel):
    # What can't be undone goes ahead only when the editor has asked.
    confirm: bool = False
    # Volumes: named ones too, not only anonymous ones (Docker 23 and newer).
    every: bool = False


class NewNetwork(BaseModel):
    name: str
    driver: str = ""


class NewVolume(BaseModel):
    name: str = ""
    driver: str = ""


class NewConsole(BaseModel):
    """A console (docs/editors/containers/logs-and-console.md#the-console): empty `command` for a
    shell."""

    command: str = ""
    user: str = ""
    # In the container, from its root; empty for the image's own working folder.
    folder: str = ""
    cols: int = 80
    rows: int = 24


class NewRun(BaseModel):
    """A command for the Run tab (docs/editors/containers/logs-and-console.md#the-run-tab), `id`
    made by the editor so it knows what's announced of it before this is answered; `timeout` in
    seconds, 0 for none, at most what Preferences' Longest Run Timeout says
    (`start_container_run`)."""

    id: str
    command: str
    shell: bool = False
    user: str = ""
    folder: str = ""
    timeout: float = Field(default=0, ge=0, allow_inf_nan=False)


class Joining(BaseModel):
    container: str


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/containers/status")
    async def container_status() -> dict:
        return await ops.container_status()

    # Each list searched (`q`), narrowed (`show`), sorted (`sort`, `desc`) and, for containers,
    # grouped by Compose project (`group`) before its page is cut.

    @app.get("/api/containers/containers")
    async def list_containers(
        offset: int = 0,
        limit: int = PAGE,
        q: str = "",
        sort: str = "",
        desc: bool = False,
        show: str = "",
        group: bool = False,
    ) -> dict:
        return await aop(ops.list_containers, offset, limit, q, sort, desc, show, group)

    @app.get("/api/containers/images")
    async def list_container_images(
        offset: int = 0,
        limit: int = PAGE,
        q: str = "",
        sort: str = "",
        desc: bool = False,
        show: str = "",
    ) -> dict:
        return await aop(ops.list_container_images, offset, limit, q, sort, desc, show)

    @app.get("/api/containers/networks")
    async def list_container_networks(
        offset: int = 0,
        limit: int = PAGE,
        q: str = "",
        sort: str = "",
        desc: bool = False,
        show: str = "",
    ) -> dict:
        return await aop(ops.list_container_networks, offset, limit, q, sort, desc, show)

    @app.get("/api/containers/volumes")
    async def list_container_volumes(
        offset: int = 0,
        limit: int = PAGE,
        q: str = "",
        sort: str = "",
        desc: bool = False,
        show: str = "",
    ) -> dict:
        return await aop(ops.list_container_volumes, offset, limit, q, sort, desc, show)

    @app.get("/api/containers/containers/{container_id}")
    async def inspect_container(container_id: str) -> dict:
        return await aop(ops.inspect_container, container_id)

    @app.get("/api/containers/containers/{container_id}/logs")
    async def read_container_logs(
        container_id: str,
        tail: int = 100,
        since: str = "",
        stdout: bool = True,
        stderr: bool = True,
        plain: bool = False,
    ) -> dict:
        return await aop(ops.read_container_logs, container_id, tail, since, stdout, stderr, plain)

    @app.post("/api/containers/containers/{container_id}/console")
    async def open_container_console(container_id: str, body: NewConsole) -> dict:
        """A Terminal session whose process runs in the container, reached over
        `/api/terminals/<id>` as a shell is."""
        return await aop(
            ops.open_container_console,
            container_id,
            body.command,
            body.user,
            body.folder,
            body.cols,
            body.rows,
        )

    # Starting and stopping a run are on the event loop, where its task runs.
    @app.post("/api/containers/containers/{container_id}/runs")
    async def start_container_run(container_id: str, body: NewRun) -> dict:
        """Run in Container in the background, what it writes announced as it comes."""
        return op(
            ops.start_container_run,
            container_id,
            body.command,
            body.id,
            body.shell,
            body.folder,
            body.user,
            body.timeout,
        )

    @app.post("/api/containers/runs/{run_id}/stop")
    async def stop_container_run(run_id: str) -> dict:
        return op(ops.stop_container_run, run_id)

    @app.get("/api/containers/images/{image_id:path}")
    async def inspect_container_image(image_id: str) -> dict:
        return await aop(ops.inspect_container_image, image_id)

    @app.get("/api/containers/networks/{network_id}")
    async def inspect_container_network(network_id: str) -> dict:
        return await aop(ops.inspect_container_network, network_id)

    @app.get("/api/containers/volumes/{name}")
    async def inspect_container_volume(name: str) -> dict:
        return await aop(ops.inspect_container_volume, name)

    # ── Containers ──────────────────────────────────────────────────────────

    @app.post("/api/containers/containers")
    async def create_container(body: NewContainer) -> dict:
        return await aop(
            ops.create_container,
            body.image,
            body.name,
            body.ports,
            body.volumes,
            body.environment,
            body.restart,
            body.start,
        )

    @app.post("/api/containers/containers/{container_id}/start")
    async def start_container(container_id: str) -> dict:
        return await aop(ops.start_container, container_id)

    @app.post("/api/containers/containers/{container_id}/stop")
    async def stop_container(container_id: str, body: Stopping | None = None) -> dict:
        return await aop(ops.stop_container, container_id, (body or Stopping()).timeout)

    @app.post("/api/containers/containers/{container_id}/restart")
    async def restart_container(container_id: str, body: Stopping | None = None) -> dict:
        return await aop(ops.restart_container, container_id, (body or Stopping()).timeout)

    @app.post("/api/containers/containers/{container_id}/pause")
    async def pause_container(container_id: str) -> dict:
        return await aop(ops.pause_container, container_id)

    @app.post("/api/containers/containers/{container_id}/resume")
    async def resume_container(container_id: str) -> dict:
        return await aop(ops.resume_container, container_id)

    @app.post("/api/containers/containers/{container_id}/kill")
    async def kill_container(container_id: str, body: Killing | None = None) -> dict:
        return await aop(ops.kill_container, container_id, (body or Killing()).signal)

    @app.post("/api/containers/containers/{container_id}/rename")
    async def rename_container(container_id: str, body: Renaming) -> dict:
        return await aop(ops.rename_container, container_id, body.name)

    @app.delete("/api/containers/containers/{container_id}")
    async def remove_container(
        container_id: str, force: bool = False, volumes: bool = False, confirm: bool = False
    ) -> dict:
        return await aop(ops.remove_container, container_id, force, volumes, confirm)

    @app.post("/api/containers/stacks/{project}/start")
    async def start_container_stack(project: str) -> dict:
        return await aop(ops.start_container_stack, project)

    @app.post("/api/containers/stacks/{project}/stop")
    async def stop_container_stack(project: str) -> dict:
        return await aop(ops.stop_container_stack, project)

    # ── Images ──────────────────────────────────────────────────────────────
    # Starting and stopping a pull are on the event loop, where its task runs.

    @app.post("/api/containers/pulls")
    async def start_container_image_pull(body: NewPull) -> dict:
        return op(ops.start_container_image_pull, body.image, body.tag)

    @app.get("/api/containers/pulls")
    async def container_image_pulls() -> dict:
        return ops.container_image_pulls()

    @app.post("/api/containers/pulls/{image:path}/stop")
    async def stop_container_image_pull(image: str) -> dict:
        return op(ops.stop_container_image_pull, image)

    @app.delete("/api/containers/images/{image_id:path}")
    async def remove_container_image(image_id: str, force: bool = False) -> dict:
        return await aop(ops.remove_container_image, image_id, force)

    @app.post("/api/containers/images/prune")
    async def prune_container_images(body: Confirmed) -> dict:
        return await aop(ops.prune_container_images, body.confirm)

    # ── Networks and volumes ────────────────────────────────────────────────

    @app.post("/api/containers/networks")
    async def create_container_network(body: NewNetwork) -> dict:
        return await aop(ops.create_container_network, body.name, body.driver)

    @app.delete("/api/containers/networks/{network_id}")
    async def remove_container_network(network_id: str) -> dict:
        return await aop(ops.remove_container_network, network_id)

    @app.post("/api/containers/networks/{network_id}/connect")
    async def connect_container_network(network_id: str, body: Joining) -> dict:
        return await aop(ops.connect_container_network, network_id, body.container)

    @app.post("/api/containers/networks/{network_id}/disconnect")
    async def disconnect_container_network(network_id: str, body: Joining) -> dict:
        return await aop(ops.disconnect_container_network, network_id, body.container)

    @app.post("/api/containers/volumes")
    async def create_container_volume(body: NewVolume) -> dict:
        return await aop(ops.create_container_volume, body.name, body.driver)

    @app.delete("/api/containers/volumes/{name}")
    async def remove_container_volume(name: str, confirm: bool = False) -> dict:
        return await aop(ops.remove_container_volume, name, confirm)

    @app.post("/api/containers/volumes/prune")
    async def prune_container_volumes(body: Confirmed) -> dict:
        return await aop(ops.prune_container_volumes, body.every, body.confirm)
