"""The PyTorch runtime (docs/ai/models/image-runtime.md): a Python environment with PyTorch,
diffusers, transformers, safetensors, Spandrel and OpenCV, installed from Preferences for the GPU
found as llama.cpp is, and a worker holding the parts loaded of every model it runs.

`builds.py` is the pinned release and which build suits this machine (its wheels in `lock.json`),
`install.py` downloading, checking and installing one, `worker.py` the worker process and `serve.py`
its program (its modules in `serving/`), `schedulers.py` the families JIG runs and their sigmas,
`files.py` the image model files and `headers.py` what each is (`upscalers.py` an upscale model's
architecture, `face_parts.py` a face restorer's or detector's, `depth_parts.py` a depth model's,
`pth.py` a `.pth` file's tensors), `working.py` the GPU memory an image step needs beside its
weights. `PyTorch` joins them over the runtime's folder in the data folder; the operations
(`operations/runtimes.py`) and the JIG connection's provider use it (`providers/jig.py`,
which makes room on the GPU, docs/ai/models/runtime.md#loading-by-demand)."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from ... import hardware
from ...messages import Message, Value, msg, reason, said_of
from ...process import helpers
from ...providers import memory
from .. import builds as llama
from .. import origins
from ..install import INFO, InstallError, Progress
from ..workers import WorkerError
from . import builds, files, headers, install, schedulers
from .files import Files, is_part
from .worker import Worker, start
from .working import MARGIN as MARGIN
from .working import WORKING as WORKING
from .working import Working

NAME = "pytorch"
LABEL = "PyTorch"


class NoSuchPart(WorkerError):
    """An image model file that isn't there."""


def split(name: str) -> tuple[str, str]:
    """A part's file and, for a checkpoint's, which of its parts (`headers.PIECES`) it is."""
    file, _, piece = name.rpartition("#")
    if name.startswith("checkpoints/") and piece in headers.PIECES:
        return file, piece
    return name, ""


class PyTorch:
    """PyTorch in `folder` (`<data>/runtimes/pytorch`), loading the files in the image kinds'
    folders of `models`."""

    id = NAME
    label = LABEL

    def __init__(
        self,
        folder: Path,
        models: Path,
        environ: Callable[[], Mapping[str, str]],
        on_change: Callable[[], None] = lambda: None,
    ):
        self.folder = folder
        self.models_folder = models
        self.files = Files(models)
        self.environ = environ
        self.on_change = on_change
        self.worker: Worker | None = None
        self._lock = asyncio.Lock()
        # The install under way, and the last one's error until another starts.
        self.task: asyncio.Task | None = None
        self.progress: dict[str, Any] | None = None
        self.error: Value | None = None
        # What each part's step needs on the GPU beside its weights (`working.py`).
        self.working = Working()

    # ── What's installed and what suits this machine ────────────────────────

    def installed(self) -> dict[str, Any] | None:
        """What `runtime.json` says of the environment installed, None when there's none."""
        try:
            info = json.loads((self.folder / INFO).read_text())
        except (OSError, ValueError):
            return None
        return info if isinstance(info, dict) and self._python().exists() else None

    @property
    def current(self) -> str:
        """The PyTorch release this JIG installs."""
        return builds.release()

    def _python(self) -> Path:
        return install.environment_python(self.folder)

    def choice(self, hw: hardware.Reading) -> llama.Choice[builds.Build]:
        return builds.choose(builds.machine(), hw.gpus, hw.nvidia)

    def status(self, hw: hardware.Reading) -> dict[str, Any]:
        """As Preferences shows it, as llama.cpp's is (`Runtime.status`). An update is offered
        when JIG pins another release or other packages for its build, or runs on another Python
        than it was installed for."""
        offered = builds.offered(builds.machine())
        choice = self.choice(hw)
        nvidia = hw.nvidia
        installed = self.installed()
        same = offered.get(str((installed or {}).get("variant")))
        stale = bool(
            installed
            and (
                installed.get("build") != builds.release()
                or installed.get("python") != builds.python()
                or (same is not None and installed.get("packages") != same.packages)
            )
        )
        return {
            "id": self.id,
            "label": self.label,
            "description": msg("Makes pictures with image models, from safetensors files."),
            "installed": installed,
            "current": self.current,
            "update": stale,
            "recommended": choice.build.describe() if choice.build else None,
            "why": str(choice.why),
            "why_said": choice.why.said(),
            "builds": [b.describe() for b in offered.values()],
            "gpus": [{k: g.get(k) for k in ("name", "vendor", "total")} for g in hw.gpus],
            "driver": nvidia["driver"] if nvidia else None,
            "installing": self.progress,
            "error": str(self.error) if self.error else None,
            "error_said": said_of(self.error),
            "workers": len(self.worker.parts) if self.worker and self.worker.alive else 0,
        }

    # ── Installing and removing ─────────────────────────────────────────────

    def build(self, hw: hardware.Reading, id: str = "") -> builds.Build:
        """The build `id` names for this machine, or the one that suits it."""
        offered = builds.offered(builds.machine())
        if not offered:
            raise InstallError(self.choice(hw).why)
        if not id:
            chosen = self.choice(hw).build
            assert chosen is not None
            return chosen
        found = offered.get(id)
        if found is None:
            raise InstallError(
                "There's no build {id} for this machine: there's {offered}",
                id=repr(id),
                offered=", ".join(offered),
            )
        return found

    async def install(self, build: builds.Build, on_progress: Progress) -> dict[str, Any]:
        """Install `build`, stopping the worker first, since its Python is replaced."""
        self.error = None
        await self.stop()
        try:
            return await install.install(build, self.folder, on_progress)
        except InstallError as e:
            self.error = reason(e)
            raise
        except OSError as e:
            self.error = Message("Couldn't install: {error}", error=e.strerror or str(e))
            raise InstallError(self.error) from e
        finally:
            self.progress = None

    async def remove(self) -> dict[str, Any] | None:
        """Remove what's installed, stopping its worker; what was, None when nothing was."""
        was = self.installed()
        await self.stop()
        shutil.rmtree(self.folder, ignore_errors=True)
        return was

    # ── The parts loaded (docs/ai/models/image-runtime.md) ──────────────

    def path(self, name: str) -> Path:
        """The file part `name` (`vae/ae.safetensors`) is, in its kind's folder; a LookupError
        when there's none."""
        name = split(name)[0]
        kind, _, file = name.partition("/")
        if not is_part(name):
            raise LookupError(name)
        # Its name stays in the folder; the file may be a link to one elsewhere.
        folder = self.models_folder / kind
        found = Path(os.path.normpath(folder / file))
        if not found.is_relative_to(folder) or not found.is_file():
            raise LookupError(name)
        return found

    async def _worker(self) -> Worker:
        """The worker, started if it isn't running."""
        async with self._lock:
            if self.worker and self.worker.alive:
                return self.worker
            if self.installed() is None:
                raise WorkerError(
                    "PyTorch isn't installed: install it under Runtimes, in Preferences › System"
                )
            self.worker = await start(self._python(), self.environ())
            self.on_change()
            return self.worker

    def has_gpu(self) -> bool:
        """Whether the worker has a GPU to move parts onto."""
        return bool(self.worker and self.worker.alive and self.worker.health.get("gpu"))

    async def load(self, name: str, weight: str = "stored") -> dict[str, Any]:
        """Load part `name` into system memory, starting the worker, its weights as stored or,
        with `weight` "fp8", a bf16 file's as fp8; as the worker describes it: its path, size in
        bytes and device (`cpu`, `gpu`). A file of a family JIG doesn't know, or doesn't run
        yet, is refused, and one already loaded otherwise is loaded again. One not loaded is
        refused when system memory hasn't room for it, rather than the machine swapping."""
        path = self.path(name)
        shape = await self.shape(name)
        w = await self._worker()
        if name not in w.parts:
            await self._fits(name, weight)
        body = {"name": name, "path": str(path), "kind": shape["kind"], "family": shape["family"]}
        if piece := split(name)[1]:
            body["prefixes"] = headers.PIECES[piece][1]
        return self._held(w, await w.ask("/load", {**body, "weight": weight}))

    async def _fits(self, name: str, weight: str) -> None:
        """A WorkerError when part `name`'s weights (`weight` fp8 halving a bf16 file's) are more
        than system memory has available now."""
        need = await self.held(name, weight)
        ram = await asyncio.to_thread(hardware.memory_now)
        if ram and need > ram["available"]:
            raise WorkerError(
                "There isn't room in system memory for {name}: it takes {need} GB, and "
                "{available} GB is available",
                name=name,
                need=f"{need / 1e9:.1f}",
                available=f"{ram['available'] / 1e9:.1f}",
            )

    async def held(self, name: str, weight: str = "stored") -> int:
        """The bytes part `name` takes loaded: `weight` fp8 halving a wide file's, and an fp8
        file's twice its own on a GPU without fp8 (Apple's, whose memory is one pool)."""
        size = await self.size(name)
        if weight == "fp8":
            return size // 2
        gpus = await asyncio.to_thread(hardware.gpus)
        if memory.unified(gpus) and (await self.shape(name)).get("precision") == "fp8":
            return size * 2
        return size

    async def size(self, name: str) -> int:
        """Part `name`'s bytes in its file: a checkpoint's part's alone. A LookupError when
        there's no such file."""
        file, piece = split(name)
        size = self.path(file).stat().st_size
        if not piece:
            return size
        found = self.files.get(file)
        shape = await self.files.describe(found) if found else {}
        return int((shape.get("pieces") or {}).get(piece, size))

    async def shape(self, name: str) -> dict[str, Any]:
        """What file `name` is, from its header (`headers.describe`), once it's known JIG runs
        its family, a checkpoint's part as its kind and family; a WorkerError saying why not."""
        file, piece = split(name)
        found = self.files.get(file)
        shape = await self.files.describe(found) if found else None
        if shape is None:
            raise NoSuchPart("There's no image model {file}", file=file)
        if shape["error"]:
            raise WorkerError(Message.taken(shape["error"], shape.get("error_said")))
        if not shape["family"] and shape["kind"] not in files.SPANDREL:
            raise WorkerError(
                "{file} is of a family JIG doesn't know, so it can't load it", file=file
            )
        kind = file.partition("/")[0]
        if (why := schedulers.refused(kind, shape["family"])) is not None:
            raise WorkerError("{file} can't be loaded: {why}", file=file, why=why)
        if piece:
            kind = headers.PIECES[piece][0]
            return {**shape, "kind": kind, "family": headers.piece_family(kind, shape["family"])}
        return {**shape, "kind": kind}

    async def run(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        """A step of the image nodes, not streamed (`/encode`, `/depth`…), on parts loaded."""
        w = await self._worker()
        return await w.ask(path, body)

    async def stream(
        self, path: str, body: dict[str, Any], on_step: Callable[[int, int], None]
    ) -> dict[str, Any]:
        """Sample's latents (`/sample`), Upscale Image's picture (`/upscale`), Restore Faces'
        (`/restore_faces`), Transcribe Audio's text (`/transcribe`) or Speak Text's sound
        (`/speak`), saying each step, tile, face, second or piece as it's done."""
        w = await self._worker()
        async for line in w.stream(path, body):
            if "step" in line:
                on_step(line["step"], line["of"])
            else:
                return line
        raise WorkerError("PyTorch's worker stopped without a result")

    async def gpu(self, name: str) -> dict[str, Any]:
        """Move part `name` onto the GPU, once the room's been made for it."""
        w = await self._worker()
        return self._held(w, await w.ask("/gpu", {"name": name}))

    async def cpu(self, name: str) -> dict[str, Any]:
        """Move part `name` into system memory, giving its room on the GPU back."""
        w = await self._worker()
        return self._held(w, await w.ask("/cpu", {"name": name}))

    def _held(self, w: Worker, part: dict[str, Any]) -> dict[str, Any]:
        w.parts[part["name"]] = part
        self.on_change()
        return part

    async def unload(self, name: str) -> bool:
        """Unload part `name`, stopping the worker when it held nothing else, so all its memory
        is given back; False when it wasn't loaded."""
        w = self.worker
        if w is None or not w.alive or name not in w.parts:
            return False
        await w.ask("/unload", {"name": name})
        del w.parts[name]
        if not w.parts:
            await self.stop()
        self.on_change()
        return True

    async def delete_file(self, name: str) -> Path:
        """Delete image model file `name`, and where it came from, unloading it first: its
        path."""
        path = self.path(name)
        await self.unload(name)
        for piece in headers.PIECES if name.startswith("checkpoints/") else ():
            await self.unload(f"{name}#{piece}")
        path.unlink()
        origins.remove(path)
        return path

    async def stop(self) -> None:
        """Stop the worker, unloading everything."""
        async with self._lock:
            w, self.worker = self.worker, None
            if w is not None:
                await helpers.end(w.process)
                self.on_change()

    def loaded(self, until: Callable[[str], str | None]) -> list[dict[str, Any]]:
        """The parts loaded, as Loaded Models lists them: each one's size, how much of it is on
        the GPU (`vram`) and its `device`, and when it'll be unloaded if it's left unused."""
        w = self.worker
        if w is None or not w.alive:
            return []
        return [
            {
                "name": p["name"],
                "size": p["size"],
                "vram": p["size"] if p["device"] == "gpu" else 0,
                "device": p["device"],
                "context": None,
                "until": until(p["name"]),
            }
            for p in w.parts.values()
        ]
