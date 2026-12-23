"""Which JIG is running and on what, as About JIG shows it
(docs/architecture/deployment/running.md#version), and the state of the machine it runs on, as
Preferences › System shows it (docs/editors/preferences/models.md#machine)."""

from ... import version
from ...node import Node, Output, node


@node("system.about", label="About JIG", category="System", cache=False)
class AboutJIG(Node):
    """Which JIG this engine is and what it runs on: its version, such as 0.1.0, and the build
    it was made from, as `git describe` names it (v0.1-test.1, or v0.1-test.1-4-g622071a between
    tags; empty when that isn't known), where its source code is, then Python's version, the
    platform, the engine's process id and its folders. For a report to say which JIG it came
    from."""

    version = Output(str)
    build = Output(str)
    source = Output(str, name="Source Code")
    python = Output(str)
    platform = Output(str)
    pid = Output(int, name="Process")
    paths = Output("json", name="Folders")

    def run(self) -> dict:
        return version.system(self.ctx.ops.paths)


@node(
    "system.machine_state",
    label="System State",
    category="System",
    cache=False,
    search=("cpu", "gpu", "memory", "ram", "vram", "disk", "storage", "free space", "temperature"),
)
class SystemState(Node):
    """The engine machine's state now, as Preferences › System › About shows it. Storage: a
    list, one per volume, of what JIG keeps there (`holds`: data, files, cache, models), a `path`,
    and `total`, `used` and `free` bytes. CPU: `use` (0 to 100, null where it can't be read),
    `cores`, `available` (those the engine may use), `name` and `load` (1, 5 and 15 minutes; null on
    Windows). Memory: `total`, `available` and `used` bytes. GPUs: a list of `name`, `vendor`,
    `total`, `used` and `free` bytes, and `use` (%), `temperature` and `temperature_limit` (°C,
    where an NVIDIA card slows down, an AMD card's critical point) and `driver`, null where they
    can't be read; with none, No GPU says why (`none`, or `unreadable` when NVIDIA's tool is here
    but can't reach the driver). Runtimes: llama.cpp's and PyTorch's `build` installed and whether
    it runs on the GPU."""

    storage = Output("json")
    cpu = Output("json", name="CPU")
    cpu_use = Output(float, name="CPU Use")
    memory = Output("json")
    gpus = Output("json", name="GPUs")
    no_gpu = Output(str, name="No GPU")
    runtimes = Output("json")

    def run(self) -> dict:
        state = self.ctx.ops.machine_state()
        return {
            **state,
            "cpu_use": state["cpu"]["use"] or 0.0,
            "no_gpu": state["no_gpu"] or "",
        }
