"""Run in Container (docs/editors/containers/logs-and-console.md#run-in-container): a command run to
its end in a running container through Docker's exec API, as Run Command runs one on the engine's
computer, through the same operation a workflow and an agent use."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...operations.errors import Failed
from ..common import timeout
from .container_actions import CONTAINER


@node(
    "system.run_in_container",
    label="Run in Container",
    category="System",
    side_effects="Runs a program in a container",
    icon="lucide:square-terminal",
    slow=True,
    search=("docker exec", "podman exec", "command", "shell"),
)
class RunInContainer(Node):
    """Run a program in a running container, as docker exec would, and output what it wrote and
    its exit code. Its output streams onto the node as it arrives.

    Without Shell, Command is a program and its arguments (quotes work), and Arguments, a list
    from a link, are added as they are. With Shell, Command is a line for the container's sh
    (pipes, `&&`, wildcards) and Arguments are `$1`, `$2`…

    When the timeout passes or the run is cancelled, what it runs is ended, its children too:
    asked to end, then killed. In a container with no shell to end it with, it may go on until
    it ends or the container stops, and the error says so."""

    container = Input(str, suggest="containers", description=CONTAINER)
    command = Input(
        str,
        default="echo Hello",
        description="A program and its arguments, or with Shell on, a line for the container's sh",
    )
    arguments = Input(
        "json",
        default=[],
        hide_value=True,
        description="More arguments, as a list. Each is passed as it is",
    )
    shell = Input(
        bool,
        description="Run Command as a line for the container's sh; a container without one "
        "refuses it",
    )
    folder = Input(
        str,
        name="Working Folder",
        description="Where it runs in the container, a path from its root such as /app; empty "
        "is the image's own",
    )
    user = Input(
        str,
        description="Who it runs as: a name or an id, as user or user:group; empty is the "
        "image's own",
    )
    variables = Items(
        types=["string"],
        name="Environment",
        item_name="NAME",
        secret=True,
        hint="Link to add a variable",
        description="Environment variables to add or change for it, by name. Their values stay "
        "out of the log",
    )
    timeout = timeout(
        "it",
        60.0,
        soft_max=600.0,
        step=1.0,
        description="Seconds before JIG ends it, which fails the node. 0 waits as long as it takes",
    )
    fail = Input(
        bool,
        id="fail_on_error",
        name="Fail on Error",
        default=True,
        description="Stop the run when the exit code isn't 0, as a shell's set -e does; off, "
        "it's output as any other",
    )
    stdout = Output(str, name="Standard Output")
    stderr = Output(str, name="Standard Error")
    exit_code = Output(int)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        # A container's output is its image's (untrusted-content.md).
        return [{"kind": "container", "container": str(values.get("container") or "").strip()}]

    async def run(
        self,
        container: str,
        command: str,
        arguments: Any,
        shell: bool,
        folder: str,
        user: str,
        variables: dict[str, Any],
        timeout: float,
        fail_on_error: bool,
    ) -> dict:
        if arguments is None:
            arguments = []
        elif not isinstance(arguments, list):
            arguments = [arguments]
        result = await self.ctx.ops.run_in_container(
            container,
            command,
            arguments,
            shell=shell,
            folder=folder,
            user=user,
            variables=variables,
            timeout=timeout,
            on_output=lambda text, _stream: self.ctx.stream(text),
            cause=self.ctx.cause,
        )
        for name in result.cut:
            self.ctx.log(f"{name} was longer than 10 MB; the rest was left out", "warning")
        if fail_on_error and result.exit_code != 0:
            last = (result.stderr.strip() or result.stdout.strip()).splitlines()[-1:]
            raise Failed(
                f"the command exited with {result.exit_code}" + (f": {last[0]}" if last else "")
            )
        return {"stdout": result.stdout, "stderr": result.stderr, "exit_code": result.exit_code}
