"""A container's actions and a stack's (docs/editors/containers/managing.md#operations-and-nodes),
through the same operations as the API. Each changes what runs on the machine, so each is a side
effect: it runs only when linked toward the Group Output, a Live run never starts it, and an agent
asks first. Each outputs the container it acted on, for the next step to link from."""

from typing import Any

from ...node import Input, Node, Output, node

CONTAINER = "A container's name, or its id or the start of it, from List Containers"
OWN = "Refused for JIG's own container."
PROJECT = "A Compose project's name, a container's project in List Containers"


def _container() -> Input:
    return Input(str, suggest="containers", description=CONTAINER)


def _timeout() -> Input:
    return Input(
        int,
        default=10,
        min=0,
        max=600,
        description="Seconds to wait for it to stop before it's killed",
    )


def _named() -> Output:
    return Output(str, id="container", name="Container", description="Its name")


def _id() -> Output:
    return Output(str, id="id", name="ID", description="Its id")


def _changed() -> Output:
    return Output(bool, description="False when it was that way already")


def _out(got: dict[str, Any]) -> dict[str, Any]:
    """What every container action outputs, for the next step to link from."""
    return {"container": got["name"], "id": got["id"], "changed": got.get("changed", True)}


@node(
    "system.start_container",
    label="Start Container",
    category="System",
    side_effects="Starts a container",
    search=("docker start", "podman start", "run"),
)
class StartContainer(Node):
    """Start a stopped container. One running already is left as it is, Changed false."""

    container = _container()
    container_name = _named()
    container_id = _id()
    changed = _changed()

    async def run(self, container: str) -> dict:
        return _out(await self.ctx.ops.start_container(container, self.ctx.cause))


@node(
    "system.stop_container",
    label="Stop Container",
    category="System",
    slow=True,
    side_effects="Stops a container",
    search=("docker stop", "podman stop"),
)
class StopContainer(Node):
    """Stop a running container, killing it if it hasn't stopped after Timeout. One stopped
    already is left as it is, Changed false. Refused for JIG's own container."""

    container = _container()
    timeout = _timeout()
    container_name = _named()
    container_id = _id()
    changed = _changed()

    async def run(self, container: str, timeout: int) -> dict:
        got = await self.ctx.ops.stop_container(container, timeout, self.ctx.cause)
        return _out(got)


@node(
    "system.restart_container",
    label="Restart Container",
    category="System",
    slow=True,
    side_effects="Restarts a container",
    search=("docker restart",),
)
class RestartContainer(Node):
    """Stop a container and start it again, killing it if it hasn't stopped after Timeout.
    Refused for JIG's own container."""

    container = _container()
    timeout = _timeout()
    container_name = _named()
    container_id = _id()
    changed = _changed()

    async def run(self, container: str, timeout: int) -> dict:
        got = await self.ctx.ops.restart_container(container, timeout, self.ctx.cause)
        return _out(got)


@node(
    "system.pause_container",
    label="Pause Container",
    category="System",
    side_effects="Pauses a container",
    search=("docker pause", "freeze"),
)
class PauseContainer(Node):
    """Freeze a running container's processes, until Resume Container. Refused for JIG's own
    container."""

    container = _container()
    container_name = _named()
    container_id = _id()
    changed = _changed()

    async def run(self, container: str) -> dict:
        return _out(await self.ctx.ops.pause_container(container, self.ctx.cause))


@node(
    "system.resume_container",
    label="Resume Container",
    category="System",
    side_effects="Resumes a paused container",
    search=("docker unpause", "unpause"),
)
class ResumeContainer(Node):
    """Let a paused container's processes go on."""

    container = _container()
    container_name = _named()
    container_id = _id()
    changed = _changed()

    async def run(self, container: str) -> dict:
        return _out(await self.ctx.ops.resume_container(container, self.ctx.cause))


@node(
    "system.kill_container",
    label="Kill Container",
    category="System",
    side_effects="Kills a container's process",
    search=("docker kill", "signal"),
)
class KillContainer(Node):
    """Send a running container's main process a signal: SIGKILL stops it at once, others
    (SIGHUP, SIGTERM) are for it to answer. Refused for JIG's own container."""

    container = _container()
    signal = Input(
        str,
        default="SIGKILL",
        description="The signal's name, such as SIGKILL, SIGTERM or SIGHUP, or its number",
    )
    container_name = _named()
    container_id = _id()
    changed = _changed()

    async def run(self, container: str, signal: str) -> dict:
        got = await self.ctx.ops.kill_container(container, signal, self.ctx.cause)
        return _out(got)


@node(
    "system.rename_container",
    label="Rename Container",
    category="System",
    side_effects="Renames a container",
    search=("docker rename",),
)
class RenameContainer(Node):
    """Give a container a new name: letters, digits, _ . and -. Outputs the new name. Refused
    for JIG's own container."""

    container = _container()
    name = Input(str, description="Its new name")
    container_name = _named()
    container_id = _id()
    changed = _changed()

    async def run(self, container: str, name: str) -> dict:
        got = await self.ctx.ops.rename_container(container, name, self.ctx.cause)
        return _out(got)


@node(
    "system.remove_container",
    label="Remove Container",
    category="System",
    side_effects="Removes a container",
    search=("docker rm", "delete"),
)
class RemoveContainer(Node):
    """Remove a container. A running one only with Force, which stops it first; With Volumes
    deletes its anonymous volumes and their data too. Refused for JIG's own container."""

    container = _container()
    force = Input(bool, default=False, description="Stop it first if it's running")
    volumes = Input(
        bool,
        name="With Volumes",
        default=False,
        description="Delete its anonymous volumes and their data too",
    )
    container_name = _named()
    container_id = _id()
    changed = _changed()

    async def run(self, container: str, force: bool, volumes: bool) -> dict:
        # Placing the node is the confirmation the editor asks for (an agent is asked first).
        got = await self.ctx.ops.remove_container(container, force, volumes, True, self.ctx.cause)
        return _out(got)


def _project() -> Output:
    return Output(str, id="project", name="Project")


def _done() -> Output:
    return Output("json", description="The names of the containers started or stopped")


@node(
    "system.start_stack",
    label="Start Stack",
    category="System",
    slow=True,
    side_effects="Starts a stack's containers",
    search=("docker compose", "compose up", "project"),
)
class StartStack(Node):
    """Start every container of a Docker Compose project that isn't running, resuming a paused
    one, found by their project label; no Compose file is read. Fails, after trying the rest,
    when one can't be started."""

    project = Input(str, description=PROJECT)
    project_name = _project()
    containers = _done()

    async def run(self, project: str) -> dict:
        got = await self.ctx.ops.start_container_stack(project, self.ctx.cause)
        return {"project": got["project"], "containers": got["done"]}


@node(
    "system.stop_stack",
    label="Stop Stack",
    category="System",
    slow=True,
    side_effects="Stops a stack's containers",
    search=("docker compose", "compose stop", "project"),
)
class StopStack(Node):
    """Stop every running container of a Docker Compose project, found by their project label.
    JIG's own container is skipped and named in Skipped. Fails, after trying the rest, when one
    can't be stopped."""

    project = Input(str, description=PROJECT)
    project_name = _project()
    containers = _done()
    skipped = Output("json", description="JIG's own container's name, when it's in the stack")

    async def run(self, project: str) -> dict:
        got = await self.ctx.ops.stop_container_stack(project, self.ctx.cause)
        return {"project": got["project"], "containers": got["done"], "skipped": got["skipped"]}
