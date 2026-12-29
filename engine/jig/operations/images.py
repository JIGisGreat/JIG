"""Images (docs/graph/images/README.md): a value an Image socket takes, a reference or a path, as a
file or as a reference, what it is, and saved as a file (Load Image, Image Info and Save Image);
and the sweep of the cache's images nothing uses, with what's in use found as Media's sweep
finds it. A reference's file is in `Images`; Pillow reads it. A save is logged, and announces
its folder so browsers showing it refresh. Barcodes are made and read here too (`barcodes`)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .. import barcodes, exr, files, image_edits, images, provenance, references
from ..image_edits import Planes
from .base import Cause, Invalid, NotFound, OperationsBase, _os_message

GONE = "The image {ref} is gone: run the node that made it again"


class ImageOps(OperationsBase):
    def keep_image(
        self,
        data: bytes,
        name: str = "The picture",
        *,
        shown: bool = False,
        layer: str = "",
        made: provenance.Made | None = None,
    ) -> str:
        """Keep a picture's bytes in the cache, returning its reference, `image:<id>`: an EXR's
        `layer` alone (`Images.put`). With `shown`, one browsers don't show (TIFF, EXR) is kept
        as a PNG of it, as a chat keeps its pictures (`images.for_browser`). A model's mark,
        `made`, is written into it (docs/architecture/safeguards/generated-media.md)."""
        try:
            return self.images.put(provenance.stamped(data, made), name, shown=shown, layer=layer)
        except images.NotAnImage as e:
            raise Invalid(str(e)) from e

    def keep_planes(self, image: Planes, name: str, made: provenance.Made | None) -> str:
        """An edit's planes kept (`image_edits.write`), carrying `made`: an EXR's in its header
        as it's written, any other picture's stamped into its PNG."""
        if image.exr:
            data = image_edits.write(image, header=provenance.exr_header(made))
            return self.keep_image(data, name)
        return self.keep_image(image_edits.write(image), name, made=made)

    async def made_of(self, value: str | None) -> provenance.Made | None:
        """The model's mark an image value's file carries, None for none (or no file): read off
        the event loop, as an EXR's header may be large."""
        if not value:
            return None
        try:
            return await asyncio.to_thread(provenance.of_file, self.image_file(value))
        except (Invalid, NotFound):
            return None

    def image_file(self, value: str, also: Iterable[Path] = (), cause: Cause | None = None) -> Path:
        """The file an image value names: a reference's, found in the cache, the resources or
        the folders in `also` (a chat's), or a path, relative to the files folder, which for a
        run or an agent is never one of JIG's own (`_keep_out`)."""
        value = (value or "").strip()
        if not value:
            raise Invalid("No image was given")
        found = images.image_id(value)
        if found is not None:
            path = self.images.find(found, also)
            if path is None:
                raise NotFound(GONE.format(ref=value))
            return path
        if value.startswith(images.PREFIX):
            raise Invalid("{value} isn't an image reference", value=value)
        path = self.path(value)
        self._keep_out(cause, path, reading=True)
        if not path.is_file():
            raise NotFound("There's no file at {value}", value=value)
        return path

    async def image_reference(
        self,
        value: str,
        also: Iterable[Path] = (),
        *,
        shown: bool = False,
        layer: str = "",
        cause: Cause | None = None,
    ) -> str:
        """An image value as a reference: one that's found is itself, put back in the cache when
        only a folder in `also` had it, and a file is read into the cache, so what's run with it
        doesn't change when the file does (with `shown` and an EXR's `layer`, as `keep_image`
        says). A reference is one layer already, so `layer` is refused with one."""
        also = list(also)
        layer = (layer or "").strip()
        path = self.image_file(value, also, cause)
        if images.image_id(value.strip()) is not None:
            if layer:
                raise Invalid("Layer picks one of an EXR file's; a reference is one already")
            self._restored(path, also)
            return value.strip()

        def read() -> str:
            return self.keep_image(path.read_bytes(), path.name, shown=shown, layer=layer)

        try:
            return await asyncio.to_thread(read)
        except OSError as e:
            raise Invalid(
                "{name} can't be read: {error}", name=path.name, error=e.strerror or e
            ) from e

    async def image_info(
        self, value: str, also: Iterable[Path] = (), cause: Cause | None = None
    ) -> dict[str, Any]:
        """What an image is (`images.describe`): its width and height as shown, its format, its
        size in bytes, whether any of it is transparent, its channels and depth, and an EXR's
        layers."""
        path = self.image_file(value, also, cause)
        try:
            return await asyncio.to_thread(images.describe, path)
        except images.NotAnImage as e:
            raise Invalid(str(e)) from e

    async def load_image(
        self, path: str, *, shown: bool = False, layer: str = "", cause: Cause | None = None
    ) -> tuple[str, dict[str, Any]]:
        """A picture file read into the cache, as its reference and what it is; an EXR's `layer`
        alone, and with `shown`, as `keep_image` says. Its `layers` are the file's, its unnamed
        one's empty, and `layer` the one kept, so it can be changed for another (the Image
        Viewer's Layer)."""
        ref = await self.image_reference(path, shown=shown, layer=layer, cause=cause)
        info = await self.image_info(ref)
        if images.image_id(path.strip()) is None:
            try:
                every = await asyncio.to_thread(exr.names_in, self.image_file(path, cause=cause))
            except exr.NotAnExr as e:
                raise Invalid(str(e)) from e
            info["layers"] = every
            info["layer"] = layer.strip() or ("" if "" in every else every[0]) if every else ""
        return ref, info

    async def save_image(
        self,
        value: str,
        folder: str = "",
        name: str = "image",
        *,
        format: str = "png",
        quality: int = 90,
        depth: str = "half",
        compression: str = "zip",
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
        also: Iterable[Path] = (),
        listed: files.Listed | None = None,
        cause: Cause | None = None,
    ) -> Path:
        """Save an image into `folder` as `name`, with `format`'s extension (`images.named`),
        encoded by `images.encode`, or as an EXR of `depth` and `compression` by
        `image_edits.as_exr_file`, written beside it and renamed into place. One of a list
        is numbered after `listed`, the files saved of it so far, and added to it: the next
        number free on disk too for If Exists' Number, else the same names each time."""
        if if_exists not in files.REPLACE:
            raise Invalid(
                "If Exists is one of {list}, not {if_exists}",
                list=", ".join(files.REPLACE),
                if_exists=repr(if_exists),
            )
        if format == "exr" and depth not in dict(exr.DEPTHS):
            raise Invalid(
                "Depth is one of {list}, not {depth}",
                list=", ".join(dict(exr.DEPTHS)),
                depth=repr(depth),
            )
        if format == "exr" and compression not in dict(exr.COMPRESSIONS):
            raise Invalid(
                "Compression is one of {list}, not {compression}",
                list=", ".join(dict(exr.COMPRESSIONS)),
                compression=repr(compression),
            )
        source = self.image_file(value, also, cause)
        try:
            if format == "exr":
                data = await asyncio.to_thread(_as_exr, source, depth, compression)
            else:
                data = await asyncio.to_thread(images.encode, source, format, quality)
        except (images.NotAnImage, ValueError) as e:
            raise Invalid(str(e)) from e
        except OSError as e:
            raise Invalid(_os_message(e)) from e
        try:
            target = files.join(self.paths.files, folder, images.named(name, format))
            if listed is not None:
                on_disk = if_exists == "number"
                target = files.numbered(target, padding, delimiter, listed, on_disk)
            elif if_exists == "number":
                target = files.numbered(target, padding, delimiter)
            self._keep_out(cause, target)
            files.check_replace(target, if_exists)
            made = self._made(target)
            files.write_bytes(target, data)
        except (OSError, ValueError) as e:
            raise Invalid(_os_message(e)) from e
        self._files_changed(f"Saved {value} as {target}", cause, target, made=made)
        return target

    async def make_barcode(self, text: str, format: str = "qr_code", **options: Any) -> str:
        """A code holding `text` as an image's reference (`barcodes.make`, its options)."""
        try:
            data = await asyncio.to_thread(barcodes.make, text, format, **options)
        except barcodes.BarcodeError as e:
            raise Invalid(str(e)) from e
        return self.keep_image(data, "The code")

    async def read_barcodes(
        self,
        value: str,
        format: str = "any",
        also: Iterable[Path] = (),
        cause: Cause | None = None,
    ) -> list[dict[str, Any]]:
        """The codes an image holds (`barcodes.read`): their text, format and box."""
        path = self.image_file(value, also, cause)
        try:
            return await asyncio.to_thread(barcodes.read, path, format)
        except (barcodes.BarcodeError, images.NotAnImage) as e:
            raise Invalid(str(e)) from e

    def served_image(self, image_id: str, chat: str | None = None) -> Path:
        """A reference's file, to show it; something showing it uses it, so its time is set.
        With a chat, its copy is looked for too, and put back in the cache, so what's shown of
        it (full size, Save As) finds it there."""
        kept = self.chat_images(chat)
        path = self.images.find(image_id, kept)
        if path is None:
            raise NotFound(GONE.format(ref=images.PREFIX + image_id))
        path = self._restored(path, kept)
        self.images.touch(path)
        return path

    def served_thumbnail(self, image_id: str, size: int, chat: str | None = None) -> bytes:
        """A reference's picture made small for a grid (`images.thumbnail`), made each time it's
        asked for, as the browser keeps it."""
        path = self.served_image(image_id, chat)
        try:
            return images.thumbnail(path, size)
        except (images.NotAnImage, ValueError) as e:
            raise Invalid(str(e)) from e
        except OSError as e:
            raise Invalid(_os_message(e)) from e

    def served_pixels(self, image_id: str) -> tuple[int, int, bytes]:
        """A float reference's values for the Image Viewer, an EXR's or a float TIFF's, as half
        floats (`image_edits.pixels`)."""
        path = self.served_image(image_id)
        try:
            return image_edits.pixels(path)
        except (exr.NotAnExr, image_edits.Unworkable, images.NotAnImage) as e:
            raise Invalid(str(e)) from e
        except OSError as e:
            raise Invalid(_os_message(e)) from e

    def for_browser(self, path: Path) -> bytes:
        """A served file browsers don't show (a TIFF or EXR Load Image read, or a chat kept before
        F2bu) as the PNG they're sent of it (`images.for_browser`)."""
        try:
            return images.for_browser(path.read_bytes(), path.name)
        except images.NotAnImage as e:
            raise Invalid(str(e)) from e
        except OSError as e:
            raise Invalid(_os_message(e)) from e

    def _restored(self, path: Path, kept: list[Path]) -> Path:
        """A reference's file found only in a chat's folder (`kept`) put back in the cache, so
        what's done with it next finds it there; the cache's copy, or the chat's when it can't be
        written."""
        if path.parent not in kept:
            return path
        try:
            self.images.write(self.images.folder / path.name, path.read_bytes())
        except OSError:
            return path
        return self.images.folder / path.name

    def _in_use(self, prefix: str) -> set[str]:
        """The ids of the references with `prefix` (`image:`, `media:`) the result cache's
        entries, the kept runs and the areas' state name: the layout's and the dashboards' area
        widgets', where a chat's draft keeps its pictures, and the forms' kept results
        (`dashboard_results.py`); zone states' are read apart, as
        they're in the database (`_sweep_unused`)
        (docs/graph/images/image-values.md#kept-while-used)."""
        used = self.cache.named(prefix) if self.cache else set()
        for run in self.runs.runs.values() if self.runs else ():
            text = json.dumps([run.inputs, run.events, run.outputs], default=str)
            used |= references.ids_in(text, prefix)
        texts = [self.paths.layout, *sorted(self.paths.dashboards.glob("*.json"))]
        for path in [*texts, *self.kept_results.files()]:  # forms' kept results too
            try:
                used |= references.ids_in(path.read_text(encoding="utf-8"), prefix)
            except (OSError, UnicodeDecodeError):
                continue
        return used

    def images_in_use(self) -> set[str]:
        """The ids of the images the result cache's entries, the kept runs and the areas name."""
        return self._in_use(images.PREFIX)

    async def sweep_images(self) -> int:
        """Delete the cache's images nothing has used for an hour (`Kept.sweep_unused`);
        returns how many went."""
        return await self._sweep_unused(self.images, images.PREFIX)

    async def _sweep_unused(self, kept: references.Kept, prefix: str) -> int:
        """`kept`'s sweep, keeping what `_in_use` names and what zone states keep too, read
        first: if they can't be, the sweep fails and is tried again next time, as a value only
        a state names would otherwise go (docs/graph/zones/kinds.md#state)."""
        held = await self.zone_state.naming(prefix)
        return await kept.sweep_unused(lambda: self._in_use(prefix) | held)


def _as_exr(source: Path, depth: str, compression: str) -> bytes:
    """Save Image's EXR, written once with the mark its source carries: another EXR's
    attributes as they were, a picture's mark as JIG writes it."""
    given: dict[str, Any] = {}
    if exr.is_exr(source):
        with source.open("rb") as stream:
            given = exr.header(stream)
    header = provenance.exr_header(provenance.of_file(source), given)
    return image_edits.as_exr_file(source, depth, compression, header)
