"""Containers (docs/editors/containers/managing.md#operations-and-nodes), Docker's or Podman's on
the machine JIG runs on, through the same operations as the API. Reading only: each fails, saying
why, when containers are off or the socket can't be reached; Container Status says so without
failing."""

from typing import Any

from ...node import Input, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions

OFFSET = "How many to skip from the start of the list, to read the next page"
LIMIT = "How many to give at most, up to 500"
TOTAL = "How many there are in all"


@suggestions("containers")
async def container_names(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    found = await ops.list_containers(0, 500)
    return [
        {"value": c["name"], "label": c["name"], "detail": f"{c['image']} · {c['state']}"}
        for c in found["items"]
    ]


def _offset() -> Input:
    return Input(int, default=0, min=0, description=OFFSET)


def _limit() -> Input:
    return Input(int, default=50, min=1, max=500, description=LIMIT)


@node(
    "system.container_status",
    label="Container Status",
    category="System",
    cache=False,
    search=("docker", "podman", "socket"),
)
class ContainerStatus(Node):
    """Whether Docker or Podman can be reached, and why not when it can't (containers off
    because JIG listens beyond this machine, no socket, one JIG may not open, an engine too
    old). Status has socket, source (DOCKER_HOST, docker, podman_rootless or podman), tried
    (each place looked at), kind (docker or podman), name, version, api_version and own, JIG's
    own container's id when it runs in one."""

    available = Output(bool)
    kind = Output(str)
    why = Output(str)
    status = Output("json")

    async def run(self) -> dict:
        got = await self.ctx.ops.container_status()
        return {
            "available": got["available"],
            "kind": got["kind"] or "",
            "why": got["why"] or "",
            "status": got,
        }


async def _page(ops: Any, kind: str, offset: int, limit: int) -> dict:
    lister = {
        "containers": ops.list_containers,
        "images": ops.list_container_images,
        "networks": ops.list_container_networks,
        "volumes": ops.list_container_volumes,
    }[kind]
    got = await lister(offset, limit)
    return {"items": got["items"], "total": got["total"]}


@node(
    "system.list_containers",
    label="List Containers",
    category="System",
    cache=False,
    search=("docker ps", "podman ps"),
)
class ListContainers(Node):
    """Docker's or Podman's containers, running or not, a page at a time by name: each one's
    id, short_id, name, state (running, exited, paused…), status (as docker ps says it), image,
    image_id, created, ips (network and ip), ports (published: ip, public, private, type),
    project and service (Docker Compose's), and own, true for JIG's own container."""

    offset = _offset()
    limit = _limit()
    items = Output("json")
    total = Output(int, description=TOTAL)

    async def run(self, offset: int, limit: int) -> dict:
        return await _page(self.ctx.ops, "containers", offset, limit)


@node("system.list_container_images", label="List Container Images", category="System", cache=False)
class ListContainerImages(Node):
    """Docker's or Podman's images, a page at a time by first tag: each one's id, short_id,
    tags (name:tag, empty for an untagged one), size in bytes, created, containers (how many
    use it) and in_use."""

    offset = _offset()
    limit = _limit()
    items = Output("json")
    total = Output(int, description=TOTAL)

    async def run(self, offset: int, limit: int) -> dict:
        return await _page(self.ctx.ops, "images", offset, limit)


@node(
    "system.list_container_networks",
    label="List Container Networks",
    category="System",
    cache=False,
)
class ListContainerNetworks(Node):
    """Docker's or Podman's networks, a page at a time by name: each one's id, short_id, name,
    driver (bridge, host…), scope, internal, created and containers (how many are on it)."""

    offset = _offset()
    limit = _limit()
    items = Output("json")
    total = Output(int, description=TOTAL)

    async def run(self, offset: int, limit: int) -> dict:
        return await _page(self.ctx.ops, "networks", offset, limit)


@node(
    "system.list_container_volumes", label="List Container Volumes", category="System", cache=False
)
class ListContainerVolumes(Node):
    """Docker's or Podman's volumes, a page at a time by name: each one's name, driver,
    mountpoint, scope, created, project (Docker Compose's), containers (how many use it) and
    in_use."""

    offset = _offset()
    limit = _limit()
    items = Output("json")
    total = Output(int, description=TOTAL)

    async def run(self, offset: int, limit: int) -> dict:
        return await _page(self.ctx.ops, "volumes", offset, limit)


@node("system.inspect_container", label="Inspect Container", category="System", cache=False)
class InspectContainer(Node):
    """One container's fields as List Containers gives them, and inspect, Docker's whole
    document for it (its configuration, environment included, mounts and state)."""

    container = Input(
        str,
        suggest="containers",
        description="A container's name, or its id or the start of it, from List Containers",
    )
    item = Output("json")

    async def run(self, container: str) -> dict:
        return {"item": await self.ctx.ops.inspect_container(container)}


@node(
    "system.inspect_container_image",
    label="Inspect Container Image",
    category="System",
    cache=False,
)
class InspectContainerImage(Node):
    """One image's fields as List Container Images gives them, and inspect, Docker's whole
    document for it (its configuration and layers)."""

    image = Input(str, description="An image's name:tag, such as nginx:latest, or its id")
    item = Output("json")

    async def run(self, image: str) -> dict:
        return {"item": await self.ctx.ops.inspect_container_image(image)}


@node(
    "system.inspect_container_network",
    label="Inspect Container Network",
    category="System",
    cache=False,
)
class InspectContainerNetwork(Node):
    """One network's fields as List Container Networks gives them, and inspect, Docker's whole
    document for it (its subnets and the containers on it)."""

    network = Input(str, description="A network's name or id, from List Container Networks")
    item = Output("json")

    async def run(self, network: str) -> dict:
        return {"item": await self.ctx.ops.inspect_container_network(network)}


@node(
    "system.inspect_container_volume",
    label="Inspect Container Volume",
    category="System",
    cache=False,
)
class InspectContainerVolume(Node):
    """One volume's fields as List Container Volumes gives them, and inspect, Docker's whole
    document for it."""

    volume = Input(str, description="A volume's name, from List Container Volumes")
    item = Output("json")

    async def run(self, volume: str) -> dict:
        return {"item": await self.ctx.ops.inspect_container_volume(volume)}


@node(
    "system.read_container_logs",
    label="Read Container Logs",
    category="System",
    cache=False,
    search=("docker logs", "podman logs", "output", "stdout", "stderr"),
)
class ReadContainerLogs(Node):
    """A container's output so far, as docker logs gives it: its last lines, stdout's, stderr's
    or both, at most about 512 KB of them, the oldest let go (Truncated). Text is the lines
    one after another; Lines has each one's stream (stdout or stderr), time (UTC, to the
    nanosecond) and text, the colour codes and other escapes it wrote dropped. A container
    with a TTY gives everything as stdout."""

    container = Input(
        str,
        suggest="containers",
        description="A container's name, or its id or the start of it, from List Containers",
    )
    tail = Input(
        int, default=100, min=0, max=10_000, description="How many of the last lines, 0 for all"
    )
    since = Input(
        str,
        default="",
        description="Only lines since then: a time (2026-11-27T10:00:00Z), or 30s, 10m, 2h or "
        "1d ago; empty for any",
    )
    stdout = Input(bool, default=True, description="Give what it wrote to standard output")
    stderr = Input(bool, default=True, description="Give what it wrote to standard error")
    text = Output(str)
    lines = Output("json")
    truncated = Output(bool, description="Whether older lines were let go to keep to 512 KB")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        # A container's output is its image's (untrusted-content.md).
        return [{"kind": "container", "container": str(values.get("container") or "").strip()}]

    async def run(self, container: str, tail: int, since: str, stdout: bool, stderr: bool) -> dict:
        got = await self.ctx.ops.read_container_logs(
            container, tail, since, stdout, stderr, plain=True
        )
        lines = [{"stream": s, "time": at, "text": text} for s, at, text in got["lines"]]
        return {
            "text": "\n".join(ln["text"] for ln in lines),
            "lines": lines,
            "truncated": got["truncated"],
        }
