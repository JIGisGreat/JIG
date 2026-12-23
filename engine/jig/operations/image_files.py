"""Image model files in the model store (docs/ai/models/image-runtime.md#image-model-files): those
in the image kinds' folders, listed with what their headers say; what a Hugging Face link or a
Civitai model offers, with whether each would run here; and a file added from the files folder or
uploaded, into its kind's folder. `store.py` lists, browses and adds GGUF files, and hands these
here."""

from __future__ import annotations

import asyncio
import hashlib
import os
import shutil
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import hardware
from ..messages import Listed, Message
from ..runtimes import civitai, downloads, gguf, hub, hub_images, licences, origins
from ..runtimes.pytorch import files, headers, schedulers
from .base import Cause, Invalid, NotFound, OperationsBase, Unavailable


class ImageFileOps(OperationsBase):
    # `StoreOps`', which joins this part.
    _models_changed: Callable[..., None]
    _download_list: Callable[[], list[dict[str, Any]]]
    _added_origin: Callable[..., Awaitable[None]]
    _model_header: Callable[..., Awaitable[tuple[dict[str, Any], Message | str | None]]]

    @property
    def _image_folder(self) -> Path:
        return self.pytorch.models_folder

    async def image_models(self) -> list[dict[str, Any]]:
        """The image model files, each `{name, folder, size, kind, family, parameters, precision,
        misplaced, error, loaded, origin}`: `kind` what its header says it is (None for none JIG
        knows), `misplaced` when that's another folder's, `family` "" for one JIG doesn't know,
        `origin` where it came from (`origins`)."""
        loaded = self._loaded_images()
        return [await self._image_entry(f, loaded) for f in self.pytorch.files.listed()]

    async def image_model_info(self, name: str) -> dict[str, Any]:
        """One image model file's details (docs/ai/models/image-runtime.md#image-model-info), `name`
        its folder and file (`loras/style.safetensors`, `jig:` before it too): what `image_models`
        lists, with `runs`, whether JIG runs it, `why` it doesn't (None when it does), and its
        card's `base_model`, `trigger_words` and `licence` (None and [] when it has no card), and
        the user's `notes`."""
        file = name.strip().removeprefix("jig:")
        found = self.pytorch.files.get(file)
        if found is None:
            raise NotFound("There's no image model {file}", file=file)
        entry = await self._image_entry(found, self._loaded_images())
        why = _why_not(entry)
        card = (entry["origin"] or {}).get("card") or {}
        return {
            **entry,
            "runs": why is None,
            "why": str(why) if why else None,
            "why_said": why.said() if isinstance(why, Message) else None,
            "base_model": card.get("base_model"),
            "trigger_words": card.get("trigger_words") or [],
            "licence": card.get("licence"),
        }

    def _loaded_images(self) -> set[str]:
        return {p["name"] for p in self.pytorch.loaded(lambda _: None)}

    async def _image_entry(self, f: dict[str, Any], loaded: set[str]) -> dict[str, Any]:
        shape = await self.pytorch.files.describe(f)
        return {
            "name": f["name"],
            "folder": f["folder"],
            "size": f["size"],
            **_shown(shape),
            "misplaced": shape["misplaced"],
            "error": shape["error"],
            "error_said": shape.get("error_said"),
            "loaded": f["name"] in loaded,
            "origin": (origin := origins.read(f["path"])),
            "terms": licences.of_origin(origin),
            "notes": origins.notes(f["path"]),
        }

    # ── Looking before downloading ──────────────────────────────────────────

    async def _civitai_offers(self, text: str) -> dict[str, Any]:
        environ = self.environ()
        try:
            link = civitai.parse(text)
            found = await civitai.version(link, environ)
        except hub.SourceError as e:
            raise Unavailable(str(e)) from e
        listed = civitai.files(found)
        if not listed:
            if names := [n for n in civitai.others(found) if n]:
                raise Invalid(
                    "{shown} has no safetensors file, only {files}: it isn't a model JIG's "
                    "image runtime runs",
                    shown=link.shown,
                    files=Listed(names),
                )
            raise Invalid(
                "{shown} has no safetensors file: JIG's image runtime runs those", shown=link.shown
            )
        source = " · ".join(filter(None, [found["modelName"], str(found.get("name") or "")]))
        model = found.get("modelId")
        origin = {
            "source": f"civitai.com/models/{model}" if isinstance(model, int) else link.shown,
            "name": source or None,
            "link": civitai.page(found, link.site) or f"https://{link.shown}",
            "card": origins.civitai_card(found),
        }

        def peek(f: dict[str, Any], read: hub.Reader) -> Awaitable[tuple[dict[str, Any], Any]]:
            sent = civitai.token_headers(environ, f["url"])
            return hub.peek(f["url"], read, sent, civitai.refused, environ)

        offers = await asyncio.gather(*(self._offer(f, peek, f["url"], False) for f in listed))
        return {
            "source": source or link.shown,
            "shown": link.shown,
            "link": True,
            "origin": origin,
            "offers": offers,
        }

    async def _hub_offers(
        self, src: hub.Source, listed: list[dict[str, Any]], peek: hub.Peek
    ) -> dict[str, Any]:
        """A hub's, a Git repository's or a link's image model files offered, each read through
        `peek`. A Git repository's have no lasting link: its LFS's expire."""
        offers = await asyncio.gather(
            *(
                self._offer(
                    f,
                    peek,
                    "" if src.git else src.file_url(f["path"]),
                    not src.url and not src.git,
                    hub_images.image_file_name(src, f["path"]),
                )
                for f in listed
            )
        )
        return {
            "source": src.shown,
            "shown": src.shown,
            "link": bool(src.url),
            "origin": origins.from_source(src),
            "offers": offers,
        }

    async def _beside(
        self, offers: dict[str, Any], found: list[hub.Entry], peek: hub.Peek
    ) -> tuple[dict[str, Any] | None, list[hub.Entry]]:
        """A repository's GGUFs and its safetensors together: of those, only the files of a kind
        JIG knows (a language model's own weights aren't one), and the GGUFs only if JIG's
        llama.cpp runs them as a language model, told from the smallest's header, so a speech
        model's GGUF (Phonon's) isn't taken for one."""
        offers["offers"] = [o for o in offers["offers"] if o["shape"]["kind"]]
        if not offers["offers"]:
            return None, found
        meta, error = await self._model_header(found[0], peek)
        shape = gguf.describe(meta)
        runs = error is not None or (shape["loads"] and not shape["image"])
        return offers, found if runs else []

    async def _offer(
        self, f: dict[str, Any], peek: hub.Peek, url: str, on_hub: bool, file: str = ""
    ) -> dict[str, Any]:
        """One file offered, what its header says it is, `name` its folder and the `file` it's
        saved as once that's known (its own name unless given); its size made exact by the
        download's when the listing's isn't (Civitai's)."""
        file = file or Path(f["path"]).name
        shape: dict[str, Any] = files.unknown()
        error = None
        size, exact = f["size"], f.get("exact", True)
        try:
            header, length = await peek(f, headers.read_stream)
            shape = headers.describe(header)
            size, exact = length or size, exact or length is not None
        except hub.SourceError as e:
            error = Message.taken(str(e), e.said())
        kind = shape["kind"]
        if not error and not kind:
            error = Message("{file} isn't an image model JIG knows the kind of", file=file)
        return {
            "name": f"{kind}/{file}" if kind else file,
            "file": f["path"],
            "url": url,
            "sha256": f["sha256"],
            # A Git repository's file in Git itself, not LFS: its blob's id, to fetch it by.
            "oid": None if f["sha256"] else f.get("oid"),
            "hub": on_hub,
            "exact": exact,
            "size": size,
            "shape": shape,
            "error": str(error) if error else None,
            "error_said": error.said() if isinstance(error, Message) else None,
        }

    async def _browse_images(self, found: dict[str, Any]) -> dict[str, Any]:
        """What `_civitai_offers` or `_hub_offers` found, as `browse_models` lists it."""
        gpus = await asyncio.to_thread(hardware.gpus)
        ram = await asyncio.to_thread(hardware.memory)
        free = (await self.demand.held(""))[1] if gpus else 0
        pending = {d["name"] for d in self._download_list()}
        # Civitai's listing carries its permissions; a hub's licence is asked by `browse_models`.
        card = (found.get("origin") or {}).get("card")
        return {
            **({"terms": licences.terms(card)} if card else {}),
            "source": found["source"],
            "link": found["link"],
            "model": None,
            "header_error": None,
            "header_error_said": None,
            "models": [],
            "images": [
                {
                    "name": o["name"],
                    "file": o["file"],
                    "size": o["size"],
                    **_shown(o["shape"]),
                    "error": o["error"],
                    "error_said": o["error_said"],
                    "have": bool(o["shape"]["kind"]) and (self._image_folder / o["name"]).is_file(),
                    "changed": self._changed_file(found, o),
                    "downloading": o["name"] in pending,
                    "place": files.place(o["shape"], o["size"], gpus, ram, free),
                }
                for o in found["offers"]
            ],
            "gpus": [{k: g.get(k) for k in ("name", "total", "used")} for g in gpus],
            "memory": ram,
        }

    def _changed_file(self, found: dict[str, Any], o: dict[str, Any]) -> bool:
        """Whether a file offered is had, and isn't the one it was downloaded as."""
        had = self._image_folder / o["name"]
        if not o["shape"]["kind"] or not had.is_file():
            return False
        origin = origins.read(had)
        return origins.changed(origin, found["origin"]["source"], o["file"], o["sha256"], o["oid"])

    def _offered(self, found: dict[str, Any], want: str) -> list[dict[str, Any]]:
        """The files offered that `want` names, by their name, file or path."""
        return [o for o in found["offers"] if want in (o["name"], o["file"], Path(o["file"]).name)]

    def _image_note(self, found: dict[str, Any], want: str) -> dict[str, Any]:
        """The download of the file `want` names (its name, file or path; empty when there's
        one), as `downloads` keeps it."""
        offers = found["offers"]
        chosen = self._offered(found, want) if want else offers
        if len(chosen) != 1:
            names = ", ".join(o["name"] for o in offers)
            if not chosen:
                raise Invalid(
                    "{shown} has no {want}: it has {names}",
                    shown=found["shown"],
                    want=repr(want),
                    names=names,
                )
            raise Invalid(
                "{shown} has {n} files: say which, of {names}",
                shown=found["shown"],
                n=len(chosen),
                names=names,
            )
        o = chosen[0]
        if o["error"]:
            raise Invalid(Message.taken(o["error"], o["error_said"]))
        update = self._changed_file(found, o)
        if (self._image_folder / o["name"]).is_file() and not update:
            raise Invalid("There's already an image model {name}", name=o["name"])
        return {
            "name": o["name"],
            "source": found["shown"],
            "hub": o["hub"],
            "origin": found["origin"],
            "update": update,
            "files": [
                {
                    "file": o["name"],
                    "path": o["file"],
                    "url": o["url"],
                    # Civitai's are in kilobytes: one not said exactly isn't held to it.
                    "size": o["size"] if o["exact"] else 0,
                    "sha256": o["sha256"],
                    **({"oid": o["oid"]} if o["oid"] else {}),
                    **({"replace": True} if update else {}),
                }
            ],
        }

    # ── Adding a file ───────────────────────────────────────────────────────

    def _image_path(self, file_name: str, header: dict[str, Any]) -> Path:
        """Where a file whose header is `header` goes: its kind's folder, refused when JIG
        doesn't know its kind or has a file of its name there."""
        name = Path(file_name).name
        kind = headers.describe(header)["kind"]
        if kind is None:
            raise Invalid(
                "{name} isn't an image model JIG knows the kind of (a diffusion model, text "
                "encoder, VAE, LoRA, checkpoint, upscale model, face restorer, face detector, "
                "depth model, background model, segment model, speech model or ControlNet)",
                name=name,
            )
        pickle = next((s for s in files.PICKLES if name.lower().endswith(s)), None)
        if pickle and pickle not in files.suffixes(kind):
            raise Invalid(
                "{name} isn't an upscale model, face restorer, face detector, depth model, "
                "background model or segment model, the only kinds JIG takes as a .pth file (and "
                "SAM 2's as .pt): save it as safetensors",
                name=name,
            )
        target = self._image_folder / kind / name
        if target.exists():
            raise Invalid("There's already an image model {kind}/{name}", kind=kind, name=name)
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    async def _import_image(self, source: Path, given: str, cause: Cause | None) -> dict[str, Any]:
        try:
            header = await asyncio.to_thread(headers.read_file, source)
        except headers.UNREADABLE as e:
            raise Invalid(e.of(source.name)) from e
        target = self._image_path(source.name, header)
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
        await self._added_origin(target, "imported", given)
        return self._image_added(target, f"from {source}", cause)

    async def _upload_image(
        self, file_name: str, chunks: AsyncIterator[bytes], cause: Cause | None
    ) -> dict[str, Any]:
        name = Path(file_name).name
        self._image_folder.mkdir(parents=True, exist_ok=True)
        part = self._image_folder / f"{name}.upload"
        counted = hashlib.sha256()
        try:
            with part.open("wb") as out:
                async for chunk in chunks:
                    out.write(chunk)
                    counted.update(chunk)
            try:
                header = await asyncio.to_thread(headers.read_file, part, name)
            except headers.UNREADABLE as e:
                raise Invalid(e.of(name)) from e
            target = self._image_path(name, header)
            part.rename(target)
        finally:
            part.unlink(missing_ok=True)
        await self._added_origin(target, "uploaded", name, counted.hexdigest())
        return self._image_added(target, "uploaded", cause)

    def _image_added(self, target: Path, how: str, cause: Cause | None) -> dict[str, Any]:
        name = target.relative_to(self._image_folder).as_posix()
        self._done(f"Added the image model {name}, {how}", cause, model=f"jig:{name}")
        self._models_changed()
        return {"name": name, "value": f"jig:{name}", "size": target.stat().st_size}


def _why_not(entry: dict[str, Any]) -> Message | str | None:
    """Why JIG can't run a file `_image_entry` describes, None when it can."""
    kind, name = entry["kind"], entry["name"]
    if entry["error"]:
        return Message.taken(entry["error"], entry.get("error_said"))
    if kind is None:
        return Message("{name} isn't an image model JIG knows the kind of", name=name)
    if entry["misplaced"]:
        return Message(schedulers.MISPLACED[kind], name=name, folder=kind)
    if not entry["family"] and kind not in files.SPANDREL:  # Spandrel tells its kinds' family
        return Message("{name} is of a family JIG doesn't know", name=name)
    return schedulers.refused(kind, entry["family"])


def _shown(shape: dict[str, Any]) -> dict[str, Any]:
    """What a file is, as the store shows it: its parameters as a label (6.2B)."""
    return {
        "kind": shape["kind"],
        "family": shape["family"],
        "parameters": shape["size_label"],
        "precision": shape["precision"],
    }
