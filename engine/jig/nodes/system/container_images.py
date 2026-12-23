"""A container made, and images pulled, removed and pruned
(docs/editors/containers/managing.md#operations-and-nodes), through the same operations as the API.
Each is a side effect: it runs only when linked toward the Group Output, a Live run never starts it,
and an agent asks first."""

from typing import Any

from ...messages import Message
from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import progress

IMAGE = "An image's name:tag, such as nginx:latest, or its id, from List Container Images"


@suggestions("container_images")
async def image_names(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    found = await ops.list_container_images(0, 500)
    return [
        {"value": tag, "label": tag, "detail": f"{i['short_id']} · {i['containers']}"}
        for i in found["items"]
        for tag in i["tags"]
    ]


@node(
    "system.create_container",
    label="Create Container",
    category="System",
    side_effects="Creates a container",
    search=("docker run", "docker create", "add container", "podman run"),
)
class CreateContainer(Node):
    """Make a container from an image that's here (Pull Container Image first), as Add Container
    does, and start it when Start is on. Ports and Volumes as docker run takes them, and
    Environment's variables by name, kept out of the log. Outputs its name and id, whether it
    Started, and a Warning saying why when it was made but couldn't be started, which is left
    made."""

    image = Input(str, suggest="container_images", description=IMAGE)
    name = Input(str, description="Its name; Docker gives it one when empty")
    ports = Input(
        "json",
        default=[],
        description="Ports to publish, a list of host:container such as 8080:80, "
        "127.0.0.1:8080:80 or 53:53/udp; a container port alone takes any free one",
    )
    volumes = Input(
        "json",
        default=[],
        description="What to mount, a list of volume:/path or /host/folder:/path, with :ro "
        "for read-only, such as data:/var/lib/data",
    )
    environment = Items(
        types=["string"],
        item_name="NAME",
        secret=True,
        hint="Link to add a variable",
        description="Its environment variables, by name. Their values stay out of the log",
    )
    restart = Input(
        "enum",
        default="no",
        options=[
            ("no", "No"),
            ("always", "Always"),
            ("unless-stopped", "Unless Stopped"),
            ("on-failure", "On Failure"),
        ],
        description="When Docker starts it again: no, always, unless-stopped or on-failure",
    )
    start = Input(bool, default=True, description="Start it once it's made", context="action")
    container = Output(str, description="Its name")
    container_id = Output(str, id="id", name="ID", description="Its id")
    started = Output(bool, description="Whether it was started")
    warning = Output(
        str, description="Why it couldn't be started, when Start was on; empty otherwise"
    )

    async def run(
        self,
        image: str,
        name: str,
        ports: Any,
        volumes: Any,
        environment: dict[str, Any],
        restart: str,
        start: bool,
    ) -> dict:
        got = await self.ctx.ops.create_container(
            image, name, ports, volumes, environment, restart, start, self.ctx.cause
        )
        if warning := got.get("warning", ""):
            self.ctx.log(warning, "warning")
        return {
            "container": got["name"],
            "id": got["id"],
            "started": got["started"],
            "warning": warning,
        }


def _pulling(n: Node):
    """A pull's progress, shown on the node `n`."""
    show = progress(n)

    def going(p: dict) -> None:
        if p.get("total"):
            done, total = f"{p['done'] / 1e6:.0f}", f"{p['total'] / 1e6:.0f}"
            said = (
                Message("Extracting: {done} of {total} MB", done=done, total=total)
                if p.get("step") == "extract"
                else Message("Pulling: {done} of {total} MB", done=done, total=total)
            )
            show(p["done"] / p["total"], said)

    return going


@node(
    "system.pull_container_image",
    label="Pull Container Image",
    category="System",
    slow=True,
    side_effects="Downloads an image",
    search=("docker pull", "podman pull", "download"),
)
class PullContainerImage(Node):
    """Download an image from its registry (Docker Hub unless its name gives another, such as
    ghcr.io/owner/app), its progress shown, and output its name and id once it's here. Stopped
    waiting, the pull goes on. A private registry's images need docker login on the machine."""

    image = Input(str, description="The image's name, such as nginx, nginx:1.27 or ghcr.io/o/app")
    tag = Input(str, description="Its tag, when the name has none; latest when both are empty")
    out = Output(str, id="image", name="Image", description="Its name:tag")
    image_id = Output(str, id="id", name="ID", description="Its id")

    async def run(self, image: str, tag: str) -> dict:
        got = await self.ctx.ops.pull_container_image(image, tag, _pulling(self), self.ctx.cause)
        return {"image": got["image"], "id": got["id"]}


@node(
    "system.remove_container_image",
    label="Remove Container Image",
    category="System",
    side_effects="Removes an image",
    search=("docker rmi", "delete image"),
)
class RemoveContainerImage(Node):
    """Remove an image's tag, and the image when it was its last. One a container uses only with
    Force, and never one a running container uses or JIG's own container's."""

    image = Input(str, suggest="container_images", description=IMAGE)
    force = Input(bool, default=False, description="Remove it though a stopped container uses it")
    out = Output(str, id="image", name="Image")
    deleted = Output("json", description="The ids of the images deleted, empty if only untagged")

    async def run(self, image: str, force: bool) -> dict:
        got = await self.ctx.ops.remove_container_image(image, force, self.ctx.cause)
        return {"image": got["image"], "deleted": got["deleted"]}


@node(
    "system.prune_container_images",
    label="Prune Container Images",
    category="System",
    side_effects="Deletes unused images",
    search=("docker image prune", "dangling", "clean up"),
)
class PruneContainerImages(Node):
    """Delete every dangling image: untagged, and used by no container."""

    deleted = Output("json", description="The ids of the images deleted")
    reclaimed = Output(int, description="The bytes freed")

    async def run(self) -> dict:
        got = await self.ctx.ops.prune_container_images(True, self.ctx.cause)
        return {"deleted": got["deleted"], "reclaimed": got["reclaimed"]}
