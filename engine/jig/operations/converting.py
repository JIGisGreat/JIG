"""Converting a language model from safetensors into the model store
(docs/ai/models/converting.md): a model's folder made a GGUF file of JIG's by
llama.cpp's converter and `llama-quantize` (`runtimes/converting.py`), named, checked and put in
place here, from the files folder (Convert Model) or downloaded from a repository to be
converted (`hub_convert.py`, its download `downloads.py`'s, its files deleted once it's made),
with a vision model's projector, or a LoRA adapter against its base's config.
Progress is said to the caller; stopped, its programs are and its files deleted."""

from __future__ import annotations

import asyncio
import json
import math
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..files import remove
from ..messages import Said
from ..runtimes import (
    builds,
    converter,
    converting,
    converting_lora,
    downloads,
    git_downloads,
    hub,
    hub_convert,
    origins,
    projector_path,
)
from ..runtimes.pytorch import headers
from ..runtimes.pytorch import install as pytorch_install
from .base import Cause, Invalid, NotFound, Unavailable
from .downloads import DownloadOps

Progress = Callable[[dict[str, Any]], None]


def room(kind: converting.Quantization, size: int, adapter: bool = False) -> int:
    """About the most a conversion as `kind` writes into the models' folder at once, from its
    safetensors' `size` measured as 16-bit (`sixteen_bit`;
    docs/ai/models/converting.md#room-to-convert)."""
    # Measured as 16-bit, the BF16 the converter dequantizes an FP8 model to. A type the
    # converter writes itself (BF16, F16; an adapter's Q8_0 too) is one file of about that size,
    # F32 twice it. Quantized, its BF16 file is beside the quantized one until that's done, up to
    # about half again (Q8_0), so twice the size leaves the disk a little. The temporary folder
    # holds only the converter's home and hub folder, never a model's file, so it isn't counted.
    direct = adapter or kind.name in converting.CONVERTER_TYPES
    return size * (2 if kind.name == "F32" or not direct else 1)


def weights(folder: Path) -> list[Path]:
    """The safetensors files in `folder` the converter reads, as Download and Convert chooses
    them (`hub_convert.converted`): its index's shards, else all but Mistral's copy."""
    found = {p.name: p for p in folder.glob("*.safetensors")}
    index, indexed = folder / hub_convert.INDEX, None
    try:
        if index.stat().st_size <= hub_convert.LIMIT:
            indexed = hub_convert.indexed_by(json.loads(index.read_bytes()))
    except (OSError, ValueError):
        pass  # no index, or one the converter can't read either
    return [found[n] for n in hub_convert.converted(sorted(found), indexed)]


def sixteen_bit(path: Path) -> int:
    """A safetensors file's size as 16-bit, two bytes for each of its tensors' elements, from its
    header alone; its size on disk when that can't be read."""
    try:
        header = headers.read_file(path)
        return sum(
            2 * math.prod(int(n) for n in t["shape"])
            for name, t in header.items()
            if name != "__metadata__"
        )
    except (OSError, ValueError, TypeError):
        return path.stat().st_size


class ConvertOps(DownloadOps):
    async def convert_model(
        self,
        path: str,
        quantization: str = "",
        name: str = "",
        on_progress: Progress | None = None,
        cause: Cause | None = None,
        base: str = "",
    ) -> dict[str, Any]:
        """Make the model in the folder `path` (relative to the files folder) one of JIG's, a
        GGUF file quantized as `quantization` (Q4_K_M when empty; BF16, F16 and F32 as the
        converter makes them) and named `name` (the folder's, with its quantization, when
        empty): `{name, value, size}`. A vision model's projector is made beside it. A LoRA
        adapter's folder is made an adapter (F16 when empty), against the config of its base
        model, in the folder `base`, else read from the hub as its config names it. Progress is
        `{step, done}`, `step` convert, quantize or projector and `done` a fraction, None before
        it can say. A model's own code is never run."""
        folder = self.path(path)
        self._keep_out(cause, folder, holding=True)
        if not folder.is_dir():
            raise NotFound("There's no folder {path}", path=path)
        adapter = converting_lora.is_adapter(folder)
        try:
            if adapter:
                kind = converting_lora.kind(quantization)
                named = converting_lora.base_of(folder)
                base_config = await self._base_config(base, named, cause)
                sees = False
            else:
                kind = converting.quantization(quantization)
                converting.architecture(folder)
                sees = converting.sees(converting.config_of(folder))
                base_config = None
        except converting.ConvertError as e:
            raise Invalid(e.key, **e.values) from e
        name = name.strip() or f"{folder.name}-{kind.name}"

        def progress(step: str, done: float | None) -> None:
            if on_progress:
                on_progress({"step": step, "done": done})

        try:
            target = await self._convert_into(
                folder, kind, name, progress, sees=sees, base=base_config
            )
        except converting.ConvertError as e:
            raise Unavailable(e.key, **e.values) from e
        await self._added_origin(target, "converted", path)
        what = "adapter" if adapter else "model"
        self._done(
            f"Converted {folder} into the {what} {name} ({kind.name})", cause, model=f"jig:{name}"
        )
        self._models_changed(finished="conversion")
        return self._model_summary(name)

    async def _base_config(self, base: str, named: str, cause: Cause | None) -> dict[str, Any]:
        """A LoRA adapter's base model's config: from the folder `base` (relative to the files
        folder), else from the hub, by the repository its adapter's config names (`named`)."""
        if base.strip():
            folder = self.path(base)
            self._keep_out(cause, folder)
            if not folder.is_dir():
                raise NotFound("There's no folder {path}", path=base)
            return converting.config_of(folder)
        repo = converting_lora.on_hub(named)
        try:
            return await hub_convert.base_reader(self.environ())(repo)
        except hub.SourceError as e:
            raise Unavailable(
                "Its base model {base}'s config can't be read: {error}", base=repo, error=str(e)
            ) from e

    async def _convert_into(
        self,
        folder: Path,
        kind: converting.Quantization,
        name: str,
        progress: converting.Progress,
        own_code: bool = False,
        downloaded: bool = False,
        sees: bool = False,
        base: dict[str, Any] | None = None,
    ) -> Path:
        """The model in `folder` converted as `name`, its file, with its projector when it
        `sees` (one that can't be made only logged), or the LoRA adapter there against its
        `base` model's config; a ConvertError says why it can't be, logged. `downloaded` for a
        download's own, whose name it has."""
        programs = self._converting_programs(kind, adapter=base is not None)
        target = self._converted_path(name, downloaded)
        size = await asyncio.to_thread(lambda: sum(map(sixteen_bit, weights(folder))))
        if said := downloads.short_of(target.parent, room(kind, size, base is not None)):
            raise converting.ConvertError(
                "Converting {name} needs about {need} GB free in {folder}, and it has {free} GB.",
                name=name,
                **said,
            )
        part = target.with_name(target.name + downloads.PART)
        seeing = projector_path(target, name)
        seeing_part = seeing.with_name(seeing.name + downloads.PART)
        self._conversions().add(name)
        environ, tmp = self.environ(), self.paths.tmp
        made_seeing = False
        try:
            # One left by a conversion that never ended isn't this one's.
            seeing_part.unlink(missing_ok=True)
            if base is not None:
                tmp.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=tmp, prefix="base-") as own:
                    config = converting_lora.base_folder(base, Path(own))
                    await converting_lora.convert(
                        programs, folder, config, part, kind, environ, tmp, progress
                    )
            else:
                await converting.convert(
                    programs, folder, part, kind, environ, tmp, progress, own_code
                )
                if sees:
                    made_seeing = await self._projector(
                        programs, folder, seeing_part, progress, own_code
                    )
            if made_seeing:
                await asyncio.to_thread(seeing_part.rename, seeing)
            await asyncio.to_thread(part.rename, target)
        except BaseException as e:
            # Stopped or failed after the model was made (making its projector), its file too.
            part.unlink(missing_ok=True)
            if made_seeing and not target.exists():
                seeing.unlink(missing_ok=True)
            if isinstance(e, converting.ConvertError):
                self.log.error(f"Couldn't convert {folder}: {e}", source="jig")
            raise
        finally:
            self._conversions().discard(name)
            seeing_part.unlink(missing_ok=True)
        return target

    async def _projector(
        self,
        programs: converting.Programs,
        folder: Path,
        out: Path,
        progress: converting.Progress,
        own_code: bool,
    ) -> bool:
        """A vision model's projector made at `out`, and whether it was; one that can't be is
        logged, its model added without it."""
        try:
            await converting.project(
                programs, folder, out, self.environ(), self.paths.tmp, progress, own_code
            )
        except converting.ConvertError as e:
            self.log.warning(
                f"Couldn't make {folder.name}'s projector, so it's added without seeing: {e}",
                source="jig",
            )
            return False
        return True

    def _conversions(self) -> set[str]:
        """The models being converted, by name."""
        return self.__dict__.setdefault("_converting", set())

    def _converting_programs(
        self, kind: converting.Quantization, adapter: bool = False
    ) -> converting.Programs:
        """The programs converting runs, each checked as installed: llama-quantize for a model
        quantized, not an adapter."""
        llama = self.runtime.folder
        if self.runtime.installed() is None:
            raise Unavailable(
                "Converting needs llama.cpp: install it under Runtimes, in Preferences › System"
            )
        quantize = llama / builds.quantizer()
        if not converter.installed(llama) or (
            not adapter and kind.name not in converting.CONVERTER_TYPES and not quantize.is_file()
        ):
            raise Unavailable(
                "Converting needs llama.cpp's converter: update llama.cpp under Runtimes, in "
                "Preferences › System"
            )
        if self.pytorch.installed() is None:
            raise Unavailable(
                "Converting needs PyTorch, whose Python the converter runs in: install it under "
                "Runtimes, in Preferences › System"
            )
        python = pytorch_install.environment_python(self.pytorch.folder)
        return converting.Programs(python, llama, quantize)

    def _converted_path(self, name: str, downloaded: bool = False) -> Path:
        """Where a model converted as `name` goes, refused when it's taken: by a model, a
        download (but its own, when it's `downloaded`) or another conversion. A brace is refused
        too: the converter reads the name it's given as a template."""
        if not name or any(c in name for c in "/\\{}") or name.startswith("."):
            raise Invalid("{name} isn't a model's name", name=repr(name))
        downloading = not downloaded and any(d["name"] == name for d in self._download_list())
        if name in self._conversions() or downloading:
            raise Invalid("{name} is being added already", name=name)
        return self._new_model_path(f"{name}.gguf")

    # ── Downloaded to be converted ──────────────────────────────────────────

    def _convert_note(
        self,
        src: hub.Source,
        c: hub_convert.Convertible,
        want: str,
        own_code: bool,
    ) -> dict[str, Any]:
        """The download of a repository's language model in safetensors to convert as the
        quantization `want` names, as `downloads` keeps it: its files into `<name>.convert/`,
        its own code only when `own_code` allows it and it may need it, and whether its
        projector's made too; a LoRA adapter's with its base model's config, read already.
        Refused before anything is downloaded when it can't be converted, or converting isn't
        installed."""
        try:
            if c.error:
                raise c.error
            kind = converting_lora.kind(want) if c.adapter else converting.quantization(want)
        except converting.ConvertError as e:
            raise Invalid(e.key, **e.values) from e
        self._converting_programs(kind, c.adapter)
        name = f"{c.name}-{kind.name}"
        # One begun is gone on with, or waited on while it's going, as a model's download is.
        d = self._downloads.get(name)
        if not (d and d.task and not d.task.done()):
            self._converted_path(name, downloaded=True)
        code = own_code and c.own_code
        convert: dict[str, Any] = {"quantization": kind.name, "own_code": code, "sees": c.sees}
        if c.adapter:
            convert["base"] = {"repo": c.base, "config": c.base_config}
        return {
            "name": name,
            "source": src.shown,
            "hub": not src.git,
            "origin": origins.from_source(src),
            "convert": convert,
            "files": [
                {
                    "file": f"{name}{hub_convert.FOLDER}/{Path(f['path']).name}",
                    "path": f["path"],
                    "url": "" if src.git else src.file_url(f["path"]),
                    "size": f["size"],
                    "sha256": f["sha256"],
                    **git_downloads.in_git(f),
                }
                for f in [*c.files, *(c.code if code else [])]
            ],
        }

    def _conversion_room(self, note: dict[str, Any]) -> int:
        """The room a download to convert needs for its conversion once it's downloaded (none
        for another download): `room` of its safetensors' size."""
        # Bytes, as only sizes are known before it's downloaded: an FP8 model's is under its
        # 16-bit size, an F32 one's over it. `_convert_into` asks again from their headers.
        convert = note.get("convert")
        if not convert:
            return 0
        weights = [f for f in note["files"] if f["file"].endswith(".safetensors")]
        try:
            kind = converting.quantization(convert["quantization"])
        except converting.ConvertError:  # said when it's converted
            return 0
        size = sum(int(f.get("size") or 0) for f in weights)
        return room(kind, size, adapter=bool(convert.get("base")))

    async def _converted_download(
        self,
        note: dict[str, Any],
        folder: Path,
        progress: Callable[[str, int, int], None],
    ) -> None:
        """Convert what a download downloaded to be converted, then delete it. Its note is kept
        until it's converted, so one that fails or is stopped goes on from its files; its
        failure is a `DownloadError`, said as a download's is. Progress is in thousandths."""
        name = note["name"]
        files = folder / f"{name}{hub_convert.FOLDER}"
        downloads.write_note(folder, name, note)
        convert = note["convert"]
        base = convert.get("base")
        try:
            kind = converting.quantization(convert["quantization"])
            await self._convert_into(
                files,
                kind,
                name,
                lambda step, done: progress(step, round((done or 0) * 1000), 1000),
                bool(convert.get("own_code")),
                downloaded=True,
                sees=bool(convert.get("sees")),
                base=base["config"] if base else None,
            )
        except (converting.ConvertError, Invalid, Unavailable) as e:
            assert isinstance(e, Said)
            raise downloads.DownloadError(e.key, **e.values) from e
        await self._downloaded_origin(note, folder, "converted")
        downloads.note_path(folder, name).unlink(missing_ok=True)
        await asyncio.to_thread(remove, files)
