"""Python Script."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...operations.errors import Invalid
from ...scripts import CODE
from ...types import coerce
from ..common import RELATIVE, timeout
from .command import FOLDER, FOLDER_OUT

TYPES = ["string", "float", "int", "bool", "json", "vector2", "vector3", "vector4", "media", "any"]


@node(
    "system.python_script",
    label="Python Script",
    category="System",
    side_effects="Runs Python code",
    icon="lucide:file-code",
    slow=True,
    search=("python", "code", "script", "exec"),
)
class PythonScript(Node):
    """Run Python code on the engine's computer, in a Python process of its own
    (docs/nodes/python-script.md). Script is a .py file, a text from the Text Editor or any file
    on disk; with Mode Code, the code is Code. Each of Inputs is a variable named after it,
    Value.001 as Value_001, and the script sets a variable named after each of Outputs, which
    give their values. What it prints streams onto the node and is
    Standard Output; an error in it stops the run, saying where. Folder is the folder it ran in,
    to link to the next step's. It can do anything Python can, as the user running JIG. Python is
    the engine's own unless another is given, such as a virtual environment with packages the
    engine doesn't have."""

    mode = Input(
        "enum",
        options=[("file", "File"), ("code", "Code")],
        default="file",
        description="Where the code is: File, a .py file (Script), or Code, written here",
    )
    script = Input(
        str,
        subtype="file_path",
        usage_by_menu=("mode", "file"),
        description=f"The .py file to run. {RELATIVE}",
    )
    code = Input(
        str,
        default=CODE,
        multiline=True,
        usage_by_menu=("mode", "code"),
        description="The Python code to run, with Mode Code",
    )
    inputs = Items(
        types=TYPES,
        item_name="Value",
        description="Values the script gets, each a variable named after it",
    )
    python = Input(
        str,
        description="The Python to run it with: a program's path, a virtual environment's "
        "folder or a name on the PATH, such as python3. Empty is the engine's own Python",
    )
    folder = Input(str, subtype="dir_path", description=FOLDER)
    timeout = timeout("it", 60.0, soft_max=600.0, step=1.0)
    stdout = Output(str, name="Standard Output", description="What the script printed")
    folder_out = Output(str, id="folder", name="Folder", description=FOLDER_OUT)
    outputs = Items(
        types=TYPES,
        item_name="Result",
        output=True,
        description="Values the script gives, each read from a variable named after it",
    )

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        # What a script prints may be what it fetched (untrusted-content.md).
        return [{"kind": "program", "program": "Python Script"}]

    async def run(
        self,
        mode: str,
        script: str,
        code: str,
        inputs: dict[str, Any],
        python: str,
        folder: str,
        timeout: float,
        outputs: dict[str, str],
    ) -> dict:
        if mode == "file" and not script.strip():
            raise Invalid("give Script a .py file to run, or set Mode to Code")
        values, printed = await self.ctx.ops.run_script(
            script if mode == "file" else "",
            code if mode == "code" else "",
            inputs,
            list(outputs),
            python=python,
            folder=folder,
            timeout=timeout,
            on_output=lambda text, _stream: self.ctx.stream(text),
            cause=self.ctx.cause,
        )
        given = {name: coerce(values[name], t) for name, t in outputs.items()}
        return {"stdout": printed, "folder": str(self.ctx.path(folder)), "outputs": given}
