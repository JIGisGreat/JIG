"""JIG's own runtime (docs/ai/models/runtime.md): llama.cpp, installed from Preferences
for the GPU found, running each loaded model in a worker process.

`builds.py` is the pinned release and which build suits this machine, `install.py` downloading,
checking and unpacking one, `converter.py` the converter installed with it, `workers.py` the
`llama-server` processes, and `settings.py` what each model is loaded with (`offered.py` the
settings offered). `Runtime` joins them over the
runtime's folder in the data folder; the operations (`operations/runtimes.py`, `store.py`) and
the JIG connection's provider (`providers/jig.py`) use it."""

from __future__ import annotations

import asyncio
import json
import shutil
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from .. import hardware
from ..messages import Message, Value, msg, reason, said_of
from . import builds, converter, gguf, origins
from . import settings as model_settings
from .install import INFO, InstallError, Progress, install
from .workers import Worker, WorkerError, Workers

__all__ = ["InstallError", "Runtime", "SettingError", "Worker", "WorkerError"]

SettingError = model_settings.SettingError

NAME = "llama.cpp"


class Runtime:
    """llama.cpp in `folder` (`<data>/runtimes/llama.cpp`), running the GGUF files in `models`."""

    id = NAME
    label = NAME
    # The build this JIG installs.
    current = builds.BUILD

    def __init__(
        self,
        folder: Path,
        models: Path,
        environ: Callable[[], Mapping[str, str]],
        on_change: Callable[[], None] = lambda: None,
    ):
        self.folder = folder
        self.models_folder = models
        self.workers = Workers(
            self.server, environ, on_change, lambda: (self.installed() or {}).get("build")
        )
        self.settings = model_settings.Store(models)
        # The install under way, and the last one's error until another starts.
        self.task: asyncio.Task | None = None
        self.progress: dict[str, Any] | None = None
        self.error: Value | None = None
        # Each model file's metadata, by its path, size and time (`header`).
        self._headers: dict[tuple[Path, int, float], dict[str, Any]] = {}

    # ── What's installed and what suits this machine ────────────────────────

    def installed(self) -> dict[str, Any] | None:
        """What `runtime.json` says of the build installed, None when there's none."""
        try:
            info = json.loads((self.folder / INFO).read_text())
        except (OSError, ValueError):
            return None
        found = isinstance(info, dict) and (self.folder / builds.server()).is_file()
        return info if found else None

    def server(self) -> Path | None:
        return self.folder / builds.server() if self.installed() else None

    def choice(self, hw: hardware.Reading) -> builds.Choice[builds.Build]:
        """The build that suits this machine, from `hw`, which code on the event loop reads in a
        thread (`hardware.read`), as reading the GPUs can run `nvidia-smi`."""
        return builds.choose(builds.machine(), hw.gpus, hw.nvidia)

    def status(self, hw: hardware.Reading) -> dict[str, Any]:
        """As Preferences shows it: what's installed and whether it's the build this JIG
        installs, the build that suits this machine and why, the others it could have, an install
        under way or the last one's error, and the workers running."""
        where = builds.machine()
        choice = self.choice(hw)
        nvidia = hw.nvidia
        installed = self.installed()
        return {
            "id": self.id,
            "label": self.label,
            "description": msg(
                "Runs language models: chat, agents and embeddings, from GGUF files."
            ),
            "installed": installed,
            "current": builds.BUILD,
            # A build installed before its converter came with it is installed again.
            "update": bool(
                installed
                and (installed.get("build") != builds.BUILD or not converter.installed(self.folder))
            ),
            "recommended": choice.build.describe() if choice.build else None,
            "why": str(choice.why),
            "why_said": choice.why.said(),
            "builds": [b.describe() for b in builds.BUILDS[where].values()] if where else [],
            "gpus": [{k: g.get(k) for k in ("name", "vendor", "total")} for g in hw.gpus],
            "driver": nvidia["driver"] if nvidia else None,
            "installing": self.progress,
            "error": str(self.error) if self.error else None,
            "error_said": said_of(self.error),
            "workers": len(self.workers.alive()),
        }

    # ── Installing and removing ─────────────────────────────────────────────

    def build(self, hw: hardware.Reading, id: str = "") -> builds.Build:
        """The build `id` names for this machine, or the one that suits it."""
        where = builds.machine()
        if where is None:
            raise InstallError(self.choice(hw).why)
        if not id:
            chosen = self.choice(hw).build
            assert chosen is not None
            return chosen
        found = builds.BUILDS[where].get(id)
        if found is None:
            there = ", ".join(builds.BUILDS[where])
            raise InstallError(
                "There's no build {id} for this machine: there's {there}", id=repr(id), there=there
            )
        return found

    async def install(self, build: builds.Build, on_progress: Progress) -> dict[str, Any]:
        """Install `build`, stopping the workers first, since their program is replaced."""
        self.error = None
        await self.workers.stop_all()
        try:
            return await install(build, self.folder, on_progress)
        except InstallError as e:
            self.error = reason(e)
            raise
        except OSError as e:
            # A disk's error (it filled up, or can't be written) is said, as an install's are.
            self.error = Message("Couldn't install: {error}", error=e.strerror or str(e))
            raise InstallError(self.error) from e
        finally:
            self.progress = None

    async def remove(self) -> dict[str, Any] | None:
        """Remove what's installed, stopping its workers; what was, None when nothing was."""
        was = self.installed()
        await self.workers.stop_all()
        shutil.rmtree(self.folder, ignore_errors=True)
        return was

    # ── Its models (docs/ai/models/model-store.md) ──────────────────────

    def models(self) -> list[dict[str, Any]]:
        """The GGUF files in the models folder, each named by its file without `.gguf`: a model
        split in parts once, by its first, with their sizes added; a vision model's projector
        (`mmproj`, `projector`) is a model's part, not a model, its size counted in the model's
        as it's loaded with it, and its path the model's `projector` (None for one that can't
        see), so a listing finds them all in one scan."""
        if not self.models_folder.is_dir():
            return []
        found: dict[str, dict[str, Any]] = {}
        parts: dict[str, int] = {}
        for f in sorted(self.models_folder.rglob("*.gguf")):
            if gguf.is_projector(f.name) or not f.is_file():
                continue
            st = f.stat()
            name = gguf.model_name(f.name)
            shard = gguf.SHARD.search(f.name)
            if shard and shard[1] != "00001":
                parts[name] = parts.get(name, 0) + st.st_size
                continue
            found[name] = {"name": name, "path": f, "size": st.st_size, "modified": st.st_mtime}
        for name, size in parts.items():
            if name in found:
                found[name]["size"] += size
        for m in found.values():
            m["projector"] = None
            if (seeing := projector_path(m["path"], m["name"])).is_file():
                m["size"] += seeing.stat().st_size
                m["projector"] = seeing
        return list(found.values())

    def model(self, name: str) -> dict[str, Any] | None:
        return next((m for m in self.models() if m["name"] == name), None)

    async def header(self, m: dict[str, Any]) -> dict[str, Any]:
        """The metadata of one of `models()`, read from its file once per version of it, with
        the weights of all its parts when it's split; empty when it can't be read."""
        key = (m["path"], m["size"], m["modified"])
        if key not in self._headers:
            # In a thread: a header is megabytes with the tokenizer, read from disk.
            def read() -> dict[str, Any]:
                meta = asyncio.run(gguf.read_file(m["path"]))
                if gguf.SHARD.search(m["path"].name):
                    rest = [asyncio.run(gguf.read_file(f)) for f in self.model_files(m["name"])[1:]]
                    weights = [meta["gguf.weights"], *(p["gguf.weights"] for p in rest)]
                    meta["gguf.weights"] = gguf.merge_weights(weights)
                return meta

            try:
                self._headers[key] = await asyncio.to_thread(read)
            except (OSError, gguf.NotGGUF):
                self._headers[key] = {}
        return self._headers[key]

    def model_files(self, name: str) -> list[Path]:
        """A model's files: its parts too when it's split."""
        m = self.model(name)
        if m is None:
            return []
        path: Path = m["path"]
        if not gguf.SHARD.search(path.name):
            return [path]
        return sorted(
            f
            for f in path.parent.glob("*.gguf")
            if gguf.model_name(f.name) == name and gguf.SHARD.search(f.name)
        )

    def projector(self, name: str) -> Path | None:
        """A vision model's projector, which lets it see
        (docs/ai/models/replies-and-embeddings.md#images-in-messages): `<name>.mmproj.gguf` beside
        it, as the store downloads it; None for one that can't."""
        m = self.model(name)
        return m["projector"] if m else None

    async def remove_model(self, name: str) -> list[Path]:
        """Delete a model's files, its projector too, and where it came from, stopping its
        worker first; the files deleted."""
        files = self.model_files(name)
        if files:
            origins.remove(files[0])
        if seeing := self.projector(name):
            files.append(seeing)
        await self.workers.stop(name)
        for f in files:
            f.unlink(missing_ok=True)
        self.settings.set(name, {})
        return files

    # ── Its settings (docs/ai/models/model-settings.md) ─────────────────────

    async def _kinds(self) -> dict[str, str]:
        return {m["name"]: gguf.kind(await self.header(m)) for m in self.models()}

    async def model_settings(self, name: str) -> list[dict[str, Any]]:
        """The settings that apply to chat model `name`, each described with its `value`, None
        when it's llama.cpp's default: Experts on the CPU only for a model with experts, the
        split across GPUs only with more than one, the draft model's only with one. Flash Attention
        has what it `found` it came to when the model last loaded, once it has."""
        m = self.model(name)
        if m is None:
            raise LookupError(name)
        meta = await self.header(m)
        experts = bool(meta.get(f"{meta.get('general.architecture')}.expert_count"))
        gpus = len(await asyncio.to_thread(hardware.gpus))
        values = self.settings.get(name)
        flash = self.workers.flash.get(name)
        return [
            {**s.describe(), "value": values.get(s.id)}
            | ({"found": flash} if s.id == "flash_attention" and flash else {})
            for s in model_settings.SETTINGS
            if model_settings.applies(s, experts, gpus, values)
        ]

    async def change_settings(self, name: str, changes: Mapping[str, Any]) -> dict[str, Any]:
        """Change chat model `name`'s settings: each of `changes` checked, None (or its default)
        putting one back to its default. Its settings now, those changed from the defaults."""
        if self.model(name) is None:
            raise LookupError(name)
        kinds: dict[str, str] = await self._kinds()
        if kinds.get(name) != "chat":
            raise SettingError(f"{name} isn't a chat model: JIG runs it as it needs")
        values = self.settings.get(name)
        for id, value in changes.items():
            s = model_settings.BY_ID.get(id)
            if s is None:
                raise SettingError(f"There's no setting {id!r}")
            if value is None or value == s.default:
                values.pop(id, None)
            else:
                values[id] = s.check(value, lambda: kinds)
        if values.get("draft_model") == name:
            raise SettingError(f"{name} can't be its own draft model")
        model_settings.together(values)
        await self._adapters_fit(name, values.get("adapters") or [])
        self.settings.set(name, values)
        return values

    async def _adapters_fit(self, name: str, adapters: list[dict[str, Any]]) -> None:
        """A SettingError for an adapter made for another architecture than model `name`'s,
        which its worker would fail to start with. One that doesn't say is let through."""
        m = self.model(name)
        assert m is not None
        ours = str((await self.header(m)).get("general.architecture") or "")
        for a in adapters:
            other = self.model(a["model"])
            if other is None or not ours:
                continue
            theirs = str((await self.header(other)).get("general.architecture") or "")
            if theirs and theirs != ours:
                raise SettingError(
                    f"{a['model']} is an adapter for {theirs} models, and {name} is {ours}"
                )

    def load_args(self, name: str) -> list[str]:
        """The flags chat model `name` is loaded with, from its settings; a WorkerError when a
        model they name, a draft or an adapter, has been deleted."""

        def path(other: str) -> Path:
            m = self.model(other)
            if m is None:
                raise WorkerError(
                    "{name}'s settings name {other}, which JIG no longer has",
                    name=name,
                    other=other,
                )
            return m["path"]

        seeing = self.projector(name)
        args = model_settings.args(self.settings.get(name), path)
        return [*args, "--mmproj", str(seeing)] if seeing else args


def projector_path(model: Path, name: str) -> Path:
    """Where a model's projector is kept: `<name>.mmproj.gguf` beside its file."""
    return model.parent / f"{name}{gguf.PROJECTOR}"
