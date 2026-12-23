"""The model store (docs/ai/models/model-store.md): the models JIG runs itself, listed with
what each is and the downloads not finished; what a repository or link offers; models added
from a file in the files folder or one uploaded, or deleted; and each model's settings
(docs/ai/models/model-settings.md). Downloading is `downloads.py`'s, image model files
`image_files.py`'s, and what a model's card edits, its settings and notes, `model_card.py`'s."""

from __future__ import annotations

import asyncio
import hashlib
import os
import shutil
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from .. import hardware
from ..messages import said_of
from ..paths import IMAGE_MODEL_KINDS
from ..providers import memory
from ..runtimes import (
    civitai,
    converting,
    converting_lora,
    downloads,
    gguf,
    hub,
    hub_convert,
    licences,
    origins,
)
from ..runtimes.pytorch import files, is_part
from .base import Cause, Invalid, NotFound
from .looking import LookingOps


class StoreOps(LookingOps):
    # ── What's there (docs/ai/models/model-store.md) ───────────────────

    async def local_models(self) -> dict[str, Any]:
        """JIG's own models, each `{name, file, size, kind, capabilities, family, parameters,
        quantization, context_length, loaded, origin, notes}` (`origin` where it came from,
        `origins`' record, None when it was added before those were kept; `notes` the user's own),
        the image model files (`image_models`), and the downloads not finished, each `{name,
        source, done, total, step, running, error}`."""
        loaded = {w.model for w in self.runtime.workers.alive()}
        models = []
        for m in self.runtime.models():
            meta = await self.runtime.header(m)
            shape = gguf.describe(meta)
            models.append(
                {
                    "name": m["name"],
                    "file": str(m["path"].relative_to(self._models_folder)),
                    "size": m["size"],
                    **shape,
                    "quantization": shape["quantization"] or gguf.quantization(m["name"]),
                    # With its projector it sees, as the connection's details say.
                    "capabilities": [
                        *shape["capabilities"],
                        *(["vision"] if m["projector"] else []),
                    ],
                    "context_length": memory.context_length(meta),
                    "loaded": m["name"] in loaded,
                    "origin": (origin := origins.read(m["path"])),
                    "terms": licences.of_origin(origin),
                    "notes": origins.notes(m["path"]),
                }
            )
        images = await self.image_models()
        return {"models": models, "images": images, "downloads": self._download_list()}

    def _noted(self) -> list[dict[str, Any]]:
        """The downloads not finished, language models' and image models'."""
        return [
            *downloads.notes(self._models_folder),
            *downloads.notes(self._image_folder, IMAGE_MODEL_KINDS),
        ]

    def _download_folder(self, name: str) -> Path:
        """The folder a download's files are named in: an image model's, `vae/ae.safetensors`,
        in `models/`."""
        return self._image_folder if is_part(name) else self._models_folder

    def _changed_model(self, e: hub.Entry, source: str) -> bool:
        """Whether a model had has a file in `source` that isn't the one it was downloaded as."""
        found = self._model_file(e.name)
        origin = origins.read(found) if found else None
        return any(
            origins.changed(origin, source, f["path"], f["sha256"], f.get("oid")) for f in e.files
        )

    def _download_list(self) -> list[dict[str, Any]]:
        noted = {n["name"]: n for n in self._noted()}
        out = []
        for name in sorted({*noted, *self._downloads}):
            d = self._downloads.get(name)
            note = d.note if d else noted[name]
            running = bool(d and d.task and not d.task.done())
            total = sum(int(f.get("size") or 0) for f in note["files"])
            step = {"step": "download", "done": noted.get(name, {}).get("done", 0), "total": total}
            out.append(
                {
                    "name": name,
                    "source": note.get("source", ""),
                    **(d.progress if running and d and d.progress else step),
                    "running": running,
                    "error": str(d.error) if d and d.error else None,
                    "error_said": said_of(d.error) if d else None,
                }
            )
        return out

    async def browse_models(self, text: str) -> dict[str, Any]:
        """What `_browse_models` lists, with `terms`, what its card says of its licence
        (`licences.terms`): Civitai's from the listing, a hub repository's asked of its API
        (docs/architecture/safeguards/generated-media.md#licences), unknown for a link or Git."""

        async def card() -> dict[str, Any] | None:
            try:
                src = None if civitai.is_link(text) else self._source(text)
            except Invalid:
                return None  # `_browse_models` says why
            if src is None or src.url or src.git:
                return None
            return (await origins.hub_card(src, self.environ(), with_readme=False))[1]

        # The card is asked alongside the listing, not after it.
        found, carded = await asyncio.gather(self._browse_models(text), card())
        if "terms" not in found:
            found["terms"] = licences.terms(carded)
        return found

    async def _browse_models(self, text: str) -> dict[str, Any]:
        """What a repository or link offers before anything is downloaded: each model in it
        (`{name, size, files, quantization, have, downloading, place}`, `place` whether it runs
        here, `memory.place`, counting the models that could be unloaded as free, and with its
        settings when it has some), and what the model is, read from the smallest file's header
        (every quantization of a model has the same shape, and its tensors the same shares of
        it, near enough). One had is `changed` when its file there isn't the one it was
        downloaded as, so it can be downloaded again."""
        async with self._look(text) as (src, found, images, peek, _, convert):
            if convert is not None:
                assert src is not None
                return self._browse_convert(src, convert)
            if not found:
                assert images is not None
                return await self._browse_images(images)
            assert src is not None and peek is not None
            meta, header_error = await self._model_header(found[0], peek)
        beside = (await self._browse_images(images))["images"] if images else []
        model: dict[str, Any] | None = None
        if header_error is None:
            if len(found[0].files) > 1:  # its first part's tensors, not the model's
                meta["gguf.weights"] = None
            model = {
                **gguf.describe(meta),
                "context_length": memory.context_length(meta),
                "kv": memory.kv_cache(meta),
            }
        gpus = await asyncio.to_thread(hardware.gpus)
        ram = await asyncio.to_thread(hardware.memory)
        # The models that could be unloaded for it are free for it, as loading by demand counts.
        free = (await self.demand.held(""))[1] if gpus else 0
        have = {m["name"]: m for m in self.runtime.models()}
        pending = {d["name"] for d in self._download_list()}
        kv = model.pop("kv") if model else None
        trained = model["context_length"] if model else None
        if model:
            # Every quantization's own is in its row; the smallest's isn't the model's.
            del model["quantization"]
            model["kv_per_token"] = kv[0] if kv else None
        return {
            "source": src.shown,
            "link": bool(src.url),
            "model": model,
            "header_error": str(header_error) if header_error else None,
            "header_error_said": said_of(header_error),
            "models": [
                {
                    "name": e.name,
                    "size": e.size,
                    "files": [f["path"] for f in e.files],
                    "quantization": gguf.quantization(e.files[0]["path"]),
                    "have": e.name in have,
                    "changed": e.name in have and self._changed_model(e, src.shown),
                    # Had from before projectors were downloaded: downloading adds its own.
                    "vision_missing": bool(e.projector)
                    and e.name in have
                    and have[e.name]["projector"] is None,
                    "downloading": e.name in pending,
                    "place": memory.place(
                        memory.split(meta, e.size, self.runtime.settings.get(e.name)),
                        trained,
                        gpus,
                        ram,
                        free,
                    )
                    if model
                    else None,
                }
                for e in found
            ],
            "images": beside,
            "gpus": [{k: g.get(k) for k in ("name", "total", "used")} for g in gpus],
            "memory": ram,
        }

    def _browse_convert(self, src: hub.Source, c: hub_convert.Convertible) -> dict[str, Any]:
        """A language model in safetensors, as `browse_models` offers it to download and convert
        (docs/ai/models/converting.md): its architecture, or why it can't be
        converted, its files' size, whether it may need its own code, whether it sees, and each
        quantization, had or downloading as the model it makes, `<name>-<quantization>`; a LoRA
        adapter's with its base model and the types it's made."""
        pending = {d["name"] for d in self._download_list()}
        have = {m["name"] for m in self.runtime.models()}
        made = {q: f"{c.name}-{q}" for q in converting.QUANTIZATIONS}
        kinds = (
            [converting.QUANTIZATIONS[t] for t in converting_lora.TYPES]
            if c.adapter
            else converting.QUANTIZATIONS.values()
        )
        return {
            "source": src.shown,
            "link": False,
            "model": None,
            "header_error": None,
            "header_error_said": None,
            "models": [],
            "images": [],
            "convert": {
                "name": c.name,
                "architecture": c.architecture,
                "error": str(c.error) if c.error else None,
                "error_said": c.error.said() if c.error else None,
                "size": c.size,
                "files": len(c.files),
                "own_code": c.own_code,
                "code": [f["path"] for f in c.code] if c.own_code else [],
                "sees": c.sees,
                "adapter": {"base": c.base} if c.adapter else None,
                "default": converting_lora.DEFAULT if c.adapter else converting.DEFAULT,
                "quantizations": [
                    {
                        "name": q.name,
                        "about": q.about,
                        "imatrix": q.imatrix,
                        "meant": q.meant or None,
                        "have": made[q.name] in have,
                        "downloading": made[q.name] in pending,
                    }
                    for q in kinds
                ],
            },
        }

    # ── Adding a file, and deleting ─────────────────────────────────────────

    def _new_model_path(self, file_name: str) -> Path:
        name = Path(file_name).name
        if not name.lower().endswith(".gguf"):
            raise Invalid(
                "{name} isn't a GGUF or safetensors file: JIG's runtimes run those", name=name
            )
        if gguf.is_projector(name) or gguf.SHARD.search(name):
            raise Invalid(
                "{name} is part of a model: download it from its repository, which has its other "
                "parts",
                name=name,
            )
        if self.runtime.model(gguf.model_name(name)) is not None:
            raise Invalid("There's already a model {model_name}", model_name=gguf.model_name(name))
        self._models_folder.mkdir(parents=True, exist_ok=True)
        return self._models_folder / name

    async def import_model(self, path: str, cause: Cause | None = None) -> dict[str, Any]:
        """Add a GGUF file from the files folder (or anywhere the engine can read): linked where
        it's on the same drive, so it takes no more room, else copied. An image model's
        safetensors file goes into its kind's folder, as an upscale model's or face restorer's
        `.pth` does, and YuNet's `.onnx`."""
        source = self.path(path)
        self._keep_out(cause, source)
        if not source.is_file():
            raise NotFound("There's no file {path}", path=path)
        if source.name.lower().endswith(files.IMAGE_SUFFIXES):
            return await self._import_image(source, path, cause)
        target = self._new_model_path(source.name)
        try:
            await gguf.read_file(source)
        except gguf.NotGGUF as e:
            raise Invalid("{name}: {error}", name=source.name, error=e) from e
        part = target.with_name(target.name + downloads.PART)

        def place() -> None:
            try:
                os.link(source, part)
            except OSError:
                shutil.copyfile(source, part)
            part.rename(target)

        try:
            await asyncio.to_thread(place)
        finally:
            part.unlink(missing_ok=True)
        await self._added_origin(target, "imported", path)
        self._done(
            f"Added the model {target.stem} from {source}", cause, model=f"jig:{target.stem}"
        )
        self._models_changed()
        return self._model_summary(target.stem)

    async def upload_model(
        self, file_name: str, chunks: AsyncIterator[bytes], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Add a GGUF file uploaded from another computer, written as it comes, or an image
        model's safetensors file (or an upscale model's or face restorer's `.pth`, or YuNet's
        `.onnx`), into its kind's folder."""
        if Path(file_name).name.lower().endswith(files.IMAGE_SUFFIXES):
            return await self._upload_image(file_name, chunks, cause)
        target = self._new_model_path(file_name)
        part = target.with_name(target.name + ".upload")
        counted = hashlib.sha256()
        try:
            with part.open("wb") as out:
                async for chunk in chunks:
                    out.write(chunk)
                    counted.update(chunk)
            try:
                await gguf.read_file(part)
            except gguf.NotGGUF as e:
                raise Invalid("{name}: {error}", name=target.name, error=e) from e
            part.rename(target)
        finally:
            part.unlink(missing_ok=True)
        await self._added_origin(target, "uploaded", target.name, counted.hexdigest())
        self._done(f"Added the model {target.stem}, uploaded", cause, model=f"jig:{target.stem}")
        self._models_changed()
        return self._model_summary(target.stem)

    async def _added_origin(
        self, target: Path, how: str, source: str, sha256: str | None = None
    ) -> None:
        """Keep where a model added from a file came from: the file's path, or its name when it
        was uploaded, with its SHA-256, counted here when it wasn't as it came."""
        try:
            sha = sha256 or await asyncio.to_thread(origins.digest, target)
            kept = [
                {
                    "file": target.name,
                    "path": target.name,
                    "sha256": sha,
                    "size": target.stat().st_size,
                }
            ]
            origins.write(target, origins.record(how, source, kept))
        except OSError as e:
            self.log.warning(f"Couldn't keep where {target.name} came from: {e}", source="jig")

    async def delete_model(self, name: str, cause: Cause | None = None) -> dict[str, Any]:
        """Delete one of JIG's models, or an image model's file, unloading it first: what it
        was. A value on another connection (`lab:qwen3:8b`) isn't one of JIG's."""
        if ":" in name and not name.startswith("jig:") and self.runtime.model(name) is None:
            raise Invalid(
                "{name} isn't one of JIG's own models: another connection's are deleted where "
                "they run, Ollama's with `ollama rm`",
                name=name,
            )
        name = name.removeprefix("jig:")
        if is_part(name):
            found = self.pytorch.files.get(name)
            if found is None:
                raise NotFound("JIG has no image model {name}", name=repr(name))
            await self.pytorch.delete_file(name)
            self._done(f"Deleted the image model {name}", cause, model=f"jig:{name}")
            self._models_changed()
            return {"name": name, "size": found["size"]}
        was = self.runtime.model(name)
        if was is None:
            raise NotFound("JIG has no model {name}", name=repr(name))
        await self.runtime.remove_model(name)
        self._done(f"Deleted the model {name}", cause, model=f"jig:{name}")
        self._models_changed()
        return {"name": name, "size": was["size"]}
