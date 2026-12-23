"""Run Command."""

from typing import Any

from ...node import Input, Items, Node, Output, Panel, node
from ...operations.errors import Failed
from ..common import RELATIVE, timeout

FOLDER = f"Where it runs. {RELATIVE}; empty is the files folder itself"
FOLDER_OUT = "The folder it ran in, to link to the next step's so that runs after it"


@node(
    "system.run_command",
    label="Run Command",
    category="System",
    side_effects="Runs a program",
    icon="lucide:square-terminal",
    slow=True,
    version=2,
    panels=(Panel("sudo", "Sudo", toggle="sudo"), Panel("advanced", "Advanced")),
)
class RunCommand(Node):
    """Run a program on the engine's computer, as the Terminal would, and output what it wrote and
    its exit code, and the folder it ran in, to link to the next step's. Its output streams onto
    the node as it arrives; cancelling the run stops it (docs/editors/terminal.md#nodes).

    Without Shell, Command is a program and its arguments (quotes work), and Arguments, a list
    from a link, are added as they are, so they need no quoting. With Shell, Command is a line for
    the system's shell (pipes, `&&`, wildcards) and Arguments are `$1`, `$2`…

    Sudo runs it as root. Password Variable names the environment variable holding your password
    (add it in Preferences › Environment); the command doesn't get that variable, and a wrong
    password is tried only once. Leave it empty where sudo needs no password."""

    command = Input(
        str,
        default="echo Hello",
        description="A program and its arguments, or with Shell on, a line for the shell",
    )
    arguments = Input(
        "json",
        default=[],
        hide_value=True,
        description="More arguments, as a list. Each is passed as it is",
    )
    shell = Input(
        bool,
        description="Run Command as a line for the system's shell: sh on Linux and macOS, cmd on "
        "Windows",
    )
    folder = Input(str, subtype="dir_path", description=FOLDER)
    variables = Items(
        types=["string"],
        name="Environment",
        panel="advanced",
        item_name="NAME",
        secret=True,
        hint="Link to add a variable",
        description="Environment variables to add or change for it, by name. Their values stay "
        "out of the log",
    )
    stdin = Input(
        str,
        multiline=True,
        name="Standard Input",
        description="Text sent to the program's input. Empty sends nothing",
    )
    timeout = timeout("it", 60.0, soft_max=600.0, step=1.0, panel="advanced")
    sudo = Input(
        bool, name="Sudo", description="Run it as root with sudo (Linux and macOS)", panel="sudo"
    )
    password = Input(
        str,
        id="password_variable",
        name="Password Variable",
        suggest="variables",
        description="With Sudo: the environment variable holding your sudo password, such as "
        "SUDO_PASSWORD. Empty if sudo needs no password here",
        panel="sudo",
    )
    fail = Input(
        bool,
        id="fail_on_error",
        name="Fail on Error",
        default=True,
        description="Stop the run when the exit code isn't 0, as a shell's set -e does; off, "
        "it's output as any other",
        panel="advanced",
    )
    stdout = Output(str, name="Standard Output")
    stderr = Output(str, name="Standard Error")
    exit_code = Output(int)
    folder_out = Output(str, id="folder", name="Folder", description=FOLDER_OUT)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        # What a program prints may be anyone's, a server's over SSH (untrusted-content.md).
        return [{"kind": "program", "program": str(values.get("command") or "").strip()}]

    async def run(
        self,
        command: str,
        arguments: Any,
        shell: bool,
        folder: str,
        variables: dict[str, Any],
        stdin: str,
        timeout: float,
        sudo: bool,
        password_variable: str,
        fail_on_error: bool,
    ) -> dict:
        if arguments is None:
            arguments = []
        elif not isinstance(arguments, list):
            arguments = [arguments]
        result = await self.ctx.ops.run_command(
            command,
            arguments,
            shell=shell,
            folder=folder,
            variables=variables,
            stdin=stdin,
            timeout=timeout,
            sudo=sudo,
            password_variable=password_variable if sudo else "",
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
        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "exit_code": result.exit_code,
            "folder": str(self.ctx.path(folder)),
        }
