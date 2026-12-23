"""Networks and volumes made and removed, a container connected to a network, and volumes pruned
(docs/editors/containers/managing.md#operations-and-nodes), through the same operations as the API.
Each is a side effect: it runs only when linked toward the Group Output, a Live run never starts it,
and an agent asks first."""

from typing import Any

from ...node import Input, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions

CONTAINER = "A container's name, or its id or the start of it, from List Containers"
NETWORK = "A network's name or id, from List Container Networks"
VOLUME = "A volume's name, from List Container Volumes"


@suggestions("container_networks")
async def network_names(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    found = await ops.list_container_networks(0, 500)
    return [{"value": n["name"], "label": n["name"], "detail": n["driver"]} for n in found["items"]]


@suggestions("container_volumes")
async def volume_names(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    found = await ops.list_container_volumes(0, 500)
    return [
        {"value": v["name"], "label": v["name"], "detail": v["project"] or v["driver"]}
        for v in found["items"]
    ]


def _network() -> Input:
    return Input(str, suggest="container_networks", description=NETWORK)


@node(
    "system.create_container_network",
    label="Create Container Network",
    category="System",
    side_effects="Creates a network",
    search=("docker network create",),
)
class CreateContainerNetwork(Node):
    """Make a network for containers to reach each other by name."""

    name = Input(str, description="Its name: letters, digits, _ . and -")
    driver = Input(str, description="Its driver, such as bridge or macvlan; bridge when empty")
    network = Output(str, description="Its name")
    network_id = Output(str, id="id", name="ID", description="Its id")

    async def run(self, name: str, driver: str) -> dict:
        got = await self.ctx.ops.create_container_network(name, driver, self.ctx.cause)
        return {"network": got["name"], "id": got["id"]}


@node(
    "system.remove_container_network",
    label="Remove Container Network",
    category="System",
    side_effects="Removes a network",
    search=("docker network rm",),
)
class RemoveContainerNetwork(Node):
    """Remove a network no container is on. Refused for JIG's own container's."""

    network = _network()
    out = Output(str, id="network", name="Network")

    async def run(self, network: str) -> dict:
        got = await self.ctx.ops.remove_container_network(network, self.ctx.cause)
        return {"network": got["name"]}


def _joined(got: dict[str, Any]) -> dict[str, Any]:
    return {"container": got["container"], "network": got["network"]}


@node(
    "system.connect_container_network",
    label="Connect Container to Network",
    category="System",
    side_effects="Connects a container to a network",
    search=("docker network connect",),
)
class ConnectContainerNetwork(Node):
    """Connect a container to a network, so it reaches the others on it by name."""

    container = Input(str, suggest="containers", description=CONTAINER)
    network = _network()
    container_name = Output(str, id="container", name="Container")
    network_name = Output(str, id="network", name="Network")

    async def run(self, container: str, network: str) -> dict:
        got = await self.ctx.ops.connect_container_network(network, container, self.ctx.cause)
        return _joined(got)


@node(
    "system.disconnect_container_network",
    label="Disconnect Container from Network",
    category="System",
    side_effects="Disconnects a container from a network",
    search=("docker network disconnect",),
)
class DisconnectContainerNetwork(Node):
    """Disconnect a container from a network. Refused for JIG's own container."""

    container = Input(str, suggest="containers", description=CONTAINER)
    network = _network()
    container_name = Output(str, id="container", name="Container")
    network_name = Output(str, id="network", name="Network")

    async def run(self, container: str, network: str) -> dict:
        got = await self.ctx.ops.disconnect_container_network(network, container, self.ctx.cause)
        return _joined(got)


@node(
    "system.create_container_volume",
    label="Create Container Volume",
    category="System",
    side_effects="Creates a volume",
    search=("docker volume create",),
)
class CreateContainerVolume(Node):
    """Make a volume, for a container's data to outlive it."""

    name = Input(str, description="Its name: letters, digits, _ . and -; Docker names it if empty")
    driver = Input(str, description="Its driver; local when empty")
    volume = Output(str, description="Its name")

    async def run(self, name: str, driver: str) -> dict:
        got = await self.ctx.ops.create_container_volume(name, driver, self.ctx.cause)
        return {"volume": got["name"]}


@node(
    "system.remove_container_volume",
    label="Remove Container Volume",
    category="System",
    side_effects="Deletes a volume and its data",
    search=("docker volume rm", "delete volume"),
)
class RemoveContainerVolume(Node):
    """Remove a volume no container uses, deleting its data. Refused for one JIG's own container
    uses."""

    volume = Input(str, suggest="container_volumes", description=VOLUME)
    out = Output(str, id="volume", name="Volume")

    async def run(self, volume: str) -> dict:
        # Placing the node is the confirmation the editor asks for (an agent is asked first).
        got = await self.ctx.ops.remove_container_volume(volume, True, self.ctx.cause)
        return {"volume": got["name"]}


@node(
    "system.prune_container_volumes",
    label="Prune Container Volumes",
    category="System",
    side_effects="Deletes unused volumes and their data",
    search=("docker volume prune", "clean up"),
)
class PruneContainerVolumes(Node):
    """Delete every volume no container uses, and its data: on Docker 23 and newer only
    anonymous ones, unless Named Too."""

    every = Input(
        bool,
        name="Named Too",
        default=False,
        description="Delete unused named volumes too, not only anonymous ones",
    )
    deleted = Output("json", description="The names of the volumes deleted")
    reclaimed = Output(int, description="The bytes freed")

    async def run(self, every: bool) -> dict:
        got = await self.ctx.ops.prune_container_volumes(every, True, self.ctx.cause)
        return {"deleted": got["deleted"], "reclaimed": got["reclaimed"]}
