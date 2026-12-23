"""JIG's own runtimes, llama.cpp and PyTorch, and Chromium, which draws layouts
(docs/ai/models/runtime.md#installed-from-preferences), through the same operations as
Preferences › System › Runtimes."""

from ...messages import Message
from ...node import Input, Node, Output, node
from ..common import progress

BUILD = (
    "The build: cuda-13, cuda-12 or cpu; Chromium's is headless-shell. Empty for the one that "
    "suits this machine, which List Runtimes names"
)
RUNTIMES = [("llama.cpp", "llama.cpp"), ("pytorch", "PyTorch"), ("chromium", "Chromium")]
RUNTIME = (
    "llama.cpp for language models, PyTorch for image models, Chromium for Render Layout's PDFs "
    "and pictures"
)


@node(
    "ai.runtimes",
    label="List Runtimes",
    category="AI",
    cache=False,
    search=("llama.cpp", "pytorch", "chromium"),
)
class ListRuntimes(Node):
    """JIG's runtimes, llama.cpp, PyTorch and Chromium, as Preferences › System shows them: for
    each, the build installed (null for none) and whether an update is offered, the build that
    suits this machine and why, the builds it could have, its GPUs and NVIDIA's driver, an
    install under way, and how many models it has loaded."""

    runtimes = Output("json")
    installed = Output(bool, description="Whether llama.cpp is installed")
    pytorch = Output(bool, name="PyTorch", description="Whether PyTorch is installed")
    chromium = Output(bool, description="Whether Chromium is installed")

    def run(self) -> dict:
        found = {r["id"]: r for r in self.ctx.ops.runtimes()}
        return {
            "runtimes": list(found.values()),
            "installed": found["llama.cpp"]["installed"] is not None,
            "pytorch": found["pytorch"]["installed"] is not None,
            "chromium": found["chromium"]["installed"] is not None,
        }


@node(
    "ai.install_runtime",
    label="Install Runtime",
    category="AI",
    slow=True,
    side_effects="Downloads and installs llama.cpp, PyTorch or Chromium",
    search=("llama.cpp", "pytorch", "cuda", "chromium"),
)
class InstallRuntime(Node):
    """Download and install a runtime's build for this machine, replacing the one installed, or
    wait for the install under way: llama.cpp's is hundreds of megabytes with the CUDA runtime,
    PyTorch's gigabytes, Chromium's about 125 MB. Its workers stop first. Outputs what's
    installed: its build, variant, label and size."""

    runtime = Input("enum", options=RUNTIMES, description=RUNTIME)
    build = Input(str, description=BUILD)
    installed = Output("json")

    async def run(self, runtime: str, build: str) -> dict:
        show = progress(self)

        def going(p: dict) -> None:
            if p["step"] == "unpack":
                show(None, Message("Unpacking"))
            elif p["total"]:
                done, total = f"{p['done'] / 1e6:.0f}", f"{p['total'] / 1e6:.0f}"
                show(
                    p["done"] / p["total"], Message("{done} of {total} MB", done=done, total=total)
                )

        got = await self.ctx.ops.install_runtime(runtime, build, going, self.ctx.cause)
        return {"installed": got}


@node(
    "ai.remove_runtime",
    label="Remove Runtime",
    category="AI",
    side_effects="Removes llama.cpp, PyTorch or Chromium",
    search=("llama.cpp", "pytorch", "chromium", "uninstall"),
)
class RemoveRuntime(Node):
    """Remove a runtime, stopping its workers. The models it ran stay. Outputs what was
    installed."""

    runtime = Input("enum", options=RUNTIMES, description=RUNTIME)
    removed = Output("json")

    async def run(self, runtime: str) -> dict:
        return {"removed": await self.ctx.ops.remove_runtime(runtime, self.ctx.cause)}
