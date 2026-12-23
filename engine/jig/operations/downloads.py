"""Downloading models into the model store (docs/ai/models/model-store.md): from a hub's
repository, a Git repository or a link, checked, stopped and continued, through
`runtimes.downloads`. Progress is announced as `models` changes with `download`."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..files import remove
from ..messages import Value, reason
from ..paths import IMAGE_MODEL_KINDS
from ..runtimes import downloads, embedding, gguf, git_downloads, hub, hub_convert, origins
from ..runtimes.pytorch import is_part
from .base import Cause, Invalid, NotFound, Unavailable
from .store import StoreOps

# How often a download's progress is announced, in seconds.
PROGRESS_EVERY = 0.25


@dataclass
class Download:
    note: dict[str, Any]
    task: asyncio.Task | None = None
    progress: dict[str, Any] = field(default_factory=dict)
    error: Value | None = None


class DownloadOps(StoreOps):
    _downloads: dict[str, Download]
    # `ConvertOps`', which joins this part: a language model in safetensors downloaded to convert.
    _convert_note: Callable[..., dict[str, Any]]
    _converted_download: Callable[..., Awaitable[None]]
    _conversion_room: Callable[[dict[str, Any]], int]

    # ── Downloading ─────────────────────────────────────────────────────────

    async def start_model_download(
        self, text: str, file: str = "", cause: Cause | None = None, own_code: bool = False
    ) -> dict[str, Any]:
        """Start downloading a model from a repository or link: `file` names which, by its name,
        its quantization (Q4_K_M) or its path, and can be empty when there's one. Continues one
        begun. One had is downloaded again when its file has changed there since, and one had
        before projectors were downloaded is given its own. Its progress is announced as
        `models` changes with `download`. A Git repository's is downloaded at the commit it was
        listed at, its card read from its README then, once it's known to be downloaded (not
        refused, had already or going).

        A language model in safetensors is downloaded to be converted, `file` naming the
        quantization it's made (Q4_K_M when empty), its own code downloaded and run only when
        `own_code` allows it, which only Add Model asks
        (docs/ai/models/converting.md#its-own-code)."""
        want = file.strip()
        async with self._look(text, want) as (src, found, images, _, listing, convert):
            if convert is not None:
                assert src is not None
                note = self._convert_note(src, convert, want or src.tag, own_code)
            else:
                note = self._found_note(src, found, images, want)
            # Its commit and card read only once it's known to be downloaded, and not going.
            d = self._downloads.get(note["name"])
            if listing and not (d and d.task and not d.task.done()):
                note["git"] = git_downloads.noted(listing)
                note["origin"] = {**note["origin"], **await git_downloads.origin(listing)}
        return self._start_download(note, cause)

    def _found_note(
        self,
        src: hub.Source | None,
        found: list[hub.Entry],
        images: dict[str, Any] | None,
        want: str,
    ) -> dict[str, Any]:
        """The download of the GGUF model or image model file `want` names, refused when
        there's more than one it could be, or it's had already."""
        if images is not None and found and not self._offered(images, want):
            if not want:  # both: say which
                names = [*(e.name for e in found), *(o["name"] for o in images["offers"])]
                raise Invalid(
                    "{shown} has {n} models: say which, of {names}",
                    shown=images["shown"],
                    n=len(names),
                    names=", ".join(names),
                )
            images = None
        if images is not None:
            return self._image_note(images, want)
        assert src is not None
        chosen = hub.chosen(found, want)
        if len(chosen) != 1:
            names = ", ".join(e.name for e in found)
            if not chosen:
                raise NotFound(
                    "{shown} has no {want}: it has {names}",
                    shown=src.shown,
                    want=repr(want),
                    names=names,
                )
            raise Invalid(
                "{shown} has {n} models: say which, of {names}",
                shown=src.shown,
                n=len(chosen),
                names=names,
            )
        e = chosen[0]
        had = self.runtime.model(e.name)
        update = self._changed_model(e, src.shown)
        # One had before projectors were downloaded is given its own, so it sees.
        seeing = bool(e.projector) and (not had or self.runtime.projector(e.name) is None)
        if had and not update and not seeing:
            raise Invalid("There's already a model {name}", name=e.name)
        note = {
            "name": e.name,
            "source": src.shown,
            "hub": not src.url and not src.git,
            "origin": origins.from_source(src),
            "update": update,
            "files": [
                {
                    "file": hub.saved_as(e, f["path"]),
                    "path": f["path"],
                    "url": "" if src.git else src.file_url(f["path"]),
                    "size": f["size"],
                    "sha256": f["sha256"],
                    **git_downloads.in_git(f),
                    **({"replace": True} if update else {}),
                }
                for f in [
                    *(e.files if not had or update else []),
                    *([e.projector] if seeing else []),
                ]
            ],
        }
        if seeing:  # saved by the model's name, so it's known as its part
            note["files"][-1]["file"] = e.name + gguf.PROJECTOR
        return note

    def resume_model_download(self, name: str, cause: Cause | None = None) -> dict[str, Any]:
        """Go on with a download that was stopped, or that stopped with an error."""
        _download_name(name)
        d = self._downloads.get(name)
        note = d.note if d else next((n for n in self._noted() if n["name"] == name), None)
        if note is None:
            raise NotFound("There's no download of {name}", name=repr(name))
        return self._start_download(note, cause)

    def _start_download(self, note: dict[str, Any], cause: Cause | None) -> dict[str, Any]:
        name = note["name"]
        d = self._downloads.get(name)
        if d and d.task and not d.task.done():
            return self._download_status(name)
        downloads.write_note(self._download_folder(name), name, note)
        total = sum(int(f.get("size") or 0) for f in note["files"])
        d = self._downloads[name] = Download(
            note, progress={"step": "download", "done": 0, "total": total}
        )
        d.task = asyncio.create_task(self._download(d, cause))
        # Its failure is said through the list and the log, not raised here.
        d.task.add_done_callback(lambda t: t.cancelled() or t.exception())
        self._models_changed(download={"name": name, **d.progress})
        return self._download_status(name)

    def _download_status(self, name: str) -> dict[str, Any]:
        return next(d for d in self._download_list() if d["name"] == name)

    async def _download(self, d: Download, cause: Cause | None) -> list[Path]:
        name = d.note["name"]
        said = [0.0]

        def progress(step: str, done: int, total: int) -> None:
            d.progress = {"step": step, "done": done, "total": total}
            now = time.monotonic()
            if now - said[0] >= PROGRESS_EVERY:
                said[0] = now
                self._models_changed(download={"name": name, **d.progress})

        folder = self._download_folder(name)
        converted = bool(d.note.get("convert"))
        try:
            # One to convert is refused without room for its conversion too, before it's begun.
            after = self._conversion_room(d.note)
            got = await downloads.download(
                folder, d.note, self.environ(), progress, self.paths.tmp, after
            )
            if converted:
                await self._converted_download(d.note, folder, progress)
        except downloads.DownloadError as e:
            d.error = reason(e)
            self.log.error(f"Couldn't download {name}: {e}", source="jig")
            self._models_changed()
            raise
        except asyncio.CancelledError:
            self._models_changed()
            raise
        del self._downloads[name]
        if converted:  # its record kept as it was converted
            kind = d.note["convert"]["quantization"]
            self._done(
                f"Downloaded {name} from {d.note['source']} and converted it ({kind})",
                cause,
                model=f"jig:{name}",
            )
            self._models_changed(finished="download")
            return got
        await self._downloaded_origin(d.note, folder)
        if d.note.get("update"):  # what's loaded is the file it replaced
            if is_part(name):
                await self.pytorch.unload(name)
            else:
                await self.runtime.workers.stop(name)
        self._done(f"Downloaded {name} from {d.note['source']}", cause, model=f"jig:{name}")
        # `finished`: the window plays its sound (docs/editors/window/tray.md#sounds).
        self._models_changed(finished="download")
        return got

    async def _downloaded_origin(
        self, note: dict[str, Any], folder: Path, how: str = "downloaded"
    ) -> None:
        """Keep where a download came from beside its model; a disk's error only logged."""
        name = note["name"]
        model_file = self._model_file(name)
        if model_file is None:
            return
        try:
            await origins.downloaded(note, folder, model_file, self.environ(), how)
        except OSError as e:
            self.log.warning(f"Couldn't keep where {name} came from: {e}", source="jig")

    async def pull_model(
        self,
        text: str,
        file: str = "",
        on_progress: Callable[[dict[str, Any]], None] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Download a model and wait for it: what's downloaded, `{name, value, size}`. Stopped
        waiting, the download goes on."""
        status = await self.start_model_download(text, file, cause)
        await self._downloaded(status["name"], on_progress)
        return self._model_summary(status["name"])

    async def embedding_model(
        self,
        on_progress: Callable[[dict[str, Any]], None] | None = None,
        cause: Cause | None = None,
    ) -> None:
        """The embedding model JIG ships, downloaded if it isn't here yet, or waited for if it's
        downloading (docs/ai/models/runtime.md#the-embedding-model)."""
        if self.runtime.model(embedding.NAME) is not None:
            return
        if self.runtime.installed() is None:
            raise Unavailable(
                "Embedding needs a model: install llama.cpp under Runtimes, in "
                "Preferences › System, for JIG's own, {name}, or choose one",
                name=embedding.NAME,
            )
        self._start_download(embedding.note(self.environ()), cause)
        await self._downloaded(embedding.NAME, on_progress)

    async def _downloaded(
        self, name: str, on_progress: Callable[[dict[str, Any]], None] | None
    ) -> None:
        """Wait for a download begun, saying its progress."""
        d = self._downloads[name]
        task = d.task
        assert task is not None
        while not task.done():
            await asyncio.wait({task}, timeout=0.1)
            if on_progress:
                on_progress(d.progress)
        if task.cancelled():
            raise Unavailable("Downloading {name} was stopped", name=name)
        try:
            task.result()
        except downloads.DownloadError as e:
            raise Unavailable(str(e)) from e

    def _model_summary(self, name: str) -> dict[str, Any]:
        m = self.pytorch.files.get(name) if is_part(name) else self.runtime.model(name)
        if m is None:
            raise NotFound("JIG has no model {name}", name=repr(name))
        return {"name": name, "value": f"jig:{name}", "size": m["size"]}

    def stop_model_download(self, name: str) -> dict[str, Any]:
        """Stop a download, keeping what's downloaded so it can go on later."""
        _download_name(name)
        d = self._downloads.get(name)
        if d is None or d.task is None or d.task.done():
            raise Invalid("{name} isn't downloading", name=name)
        d.task.cancel()
        return {"name": name}

    async def discard_model_download(self, name: str, cause: Cause | None = None) -> dict[str, Any]:
        """Stop a download if it's going, and delete what it downloaded."""
        _download_name(name)
        d = self._downloads.pop(name, None)
        if d and d.task and not d.task.done():
            d.task.cancel()
            with contextlib.suppress(BaseException):
                await d.task
        folder = self._download_folder(name)
        noted = downloads.discard(folder, name)
        # What one to convert downloaded, kept until it's converted.
        if (kept := folder / f"{name}{hub_convert.FOLDER}").is_dir():
            await asyncio.to_thread(remove, kept)
            noted = True
        if not noted and d is None:
            raise NotFound("There's no download of {name}", name=repr(name))
        self._done(f"Discarded the download of {name}", cause, model=f"jig:{name}")
        self._models_changed()
        return {"name": name}

    async def stop_model_downloads(self) -> None:
        """At shutdown: every download stopped, to go on when it's resumed."""
        for d in list(self._downloads.values()):
            if d.task and not d.task.done():
                d.task.cancel()
                with contextlib.suppress(BaseException):
                    await d.task


def _download_name(name: str) -> None:
    """A download is named as its model is: a language model's name, or an image model's
    `<kind>/<file>`, never a path elsewhere."""
    kind, _, file = name.rpartition("/")
    if file in ("", ".", "..") or (kind and kind not in IMAGE_MODEL_KINDS):
        raise Invalid("{name} isn't a download's name", name=repr(name))
