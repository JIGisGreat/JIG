"""Materials (docs/nodes/materials.md#the-material-value): Surface Material's shader value kept in
the cache as a MaterialX document, a `.mtlx` file read into it (Load Material) and one saved with
its images beside it (Save Material), a material shown on the preview sphere, and the sweep of the
cache's materials nothing uses. A Material value is its reference and summary, a bare reference,
or a `.mtlx` file's path. An image a material names is kept in the cache as `image:<id>`, so what
was made with it doesn't change when its file does. Set Material puts one on a geometry's meshes,
its document and pictures copied into it (docs/nodes/materials.md#materials-on-geometry)."""

from __future__ import annotations

import asyncio
import copy
import functools
from collections.abc import Awaitable, Callable
from pathlib import Path, PurePosixPath
from typing import Any

from .. import files, geometry, images
from ..fields import into_material, sources
from ..fields.applied import faces_given, stored
from ..geometry.points import each
from ..geometry.textures import guess_mime
from ..materials import document, preview, store
from .base import Cause, Invalid, NotFound, OperationsBase, _os_message

GONE = "The material {ref} is gone: run the node that made it again"
IMAGE_GONE = "The image {ref} is gone: run the node that made it again"
EXTENSION = ".mtlx"


class MaterialOps(OperationsBase):
    _sweep_unused: Callable[..., Awaitable[int]]
    image_reference: Callable[..., Awaitable[str]]
    keep_image: Callable[..., str]
    geometry_of: Callable[..., Awaitable[geometry.Geometry]]
    keep_geometry: Callable[..., dict[str, Any]]
    read_geometry: Callable[[str], geometry.Geometry]

    @functools.cached_property
    def materials(self) -> store.Materials:
        """The materials runs made or read, in the cache's `material/`."""
        return store.Materials(self.paths.materials)

    def _keep_document(self, data: bytes, doc: Any, reads: Any = None) -> dict[str, Any]:
        return store.value(self.materials.put(data), document.summary(doc), reads)

    async def keep_material(self, value: Any, cause: Cause | None = None) -> dict[str, Any]:
        """Surface Material's shader value kept as a document, its images' files read into the
        cache first, and what its fields read that it can't kept with it for Set Material to
        store (docs/graph/fields.md#fields-into-materials); the material's value."""
        value = copy.deepcopy(value)
        reads: dict[str, Any] = {}
        try:
            # Its images' files changed in its own copy, its nodes then made again by
            # `stored`, so each node's id is what it is.
            for holder, name in document.filenames(value):
                holder[name] = await self.image_reference(holder[name], cause=cause)
            value, reads = into_material.stored(value)
            data = document.written(value)
            doc = document.parsed(data)
        except document.NotMaterial as e:
            raise Invalid(e.key, **e.values) from e
        return await asyncio.to_thread(self._keep_document, data, doc, reads)

    def _read_mtlx(self, path: Path, cause: Cause | None) -> tuple[bytes, Any]:
        """A `.mtlx` file checked, its images read from beside it into the cache."""
        self._keep_out(cause, path, reading=True)
        try:
            doc = document.parsed(path.read_bytes(), path.name)
        except document.NotMaterial as e:
            raise Invalid(e.key, **e.values) from e
        except OSError as e:
            raise Invalid(_os_message(e)) from e
        for i in document.file_inputs(doc):
            given = str(i.get("value"))
            prefix = "".join(
                str(a.get("fileprefix") or "") for a in reversed(list(i.iterancestors()))
            )
            uri = PurePosixPath(prefix + given)
            if images.image_id(given) is not None:
                continue
            if "<" in given or "$" in given:
                raise Invalid(
                    "{name} names images by tile or frame, which isn't read yet", name=path.name
                )
            outside = uri.is_absolute() or ":" in uri.parts[0] or ".." in uri.parts
            if PurePosixPath(given).is_absolute() or outside:
                raise Invalid(
                    "{name} names {file}, which isn't beside it", name=path.name, file=given
                )
            found = path.parent.joinpath(*uri.parts)
            self._keep_out(cause, found, reading=True)
            if not found.is_file():
                raise Invalid("{name} names {file}, which isn't there", name=path.name, file=given)
            try:
                i.set("value", self.keep_image(found.read_bytes(), found.name))
            except OSError as e:
                raise Invalid(_os_message(e)) from e
        for el in doc.iter():
            el.attrib.pop("fileprefix", None)
        return document.text_of(doc), doc

    async def load_material(self, path: str, cause: Cause | None = None) -> dict[str, Any]:
        """A `.mtlx` file read into the cache as a material's value, with the images it names."""
        if not (path or "").strip():
            raise Invalid("No file was given")
        found = self._mtlx(path)
        data, doc = await asyncio.to_thread(self._read_mtlx, found, cause)
        return await asyncio.to_thread(self._keep_document, data, doc)

    def _mtlx(self, value: str) -> Path:
        path = self.path(value.strip())
        if not path.is_file():
            raise NotFound("There's no file at {value}", value=value)
        return path

    async def material_of(self, value: Any, cause: Cause | None = None) -> tuple[str, Any]:
        """The reference and document a value names: its reference's, found in the cache, or a
        `.mtlx` file's, read into it."""
        ref = store.reference_of(value)
        if ref is None and isinstance(value, str) and value.strip():
            if value.strip().startswith(store.PREFIX):
                raise Invalid("{value} isn't a material reference", value=value)
            made = await self.load_material(value, cause)
            ref = made["material"]
        if ref is None:
            if value in (None, "", {}):
                raise Invalid("No material was given")
            raise Invalid("That isn't a material: link one in, or give a .mtlx file's path")
        found = self.materials.find(store.material_id(ref) or "")
        if found is None:
            raise NotFound(GONE, ref=ref)
        self.materials.touch(found)
        try:
            data = await asyncio.to_thread(found.read_bytes)
            return ref, document.parsed(data)
        except document.NotMaterial as e:
            raise Invalid(e.key, **e.values) from e

    def _image_bytes(self, ref: str) -> bytes | None:
        found = self.images.find(images.image_id(ref) or "")
        return found.read_bytes() if found else None

    async def material_sphere(self, value: Any) -> geometry.Geometry:
        """A material on Blender's preview sphere, for the 3D Viewer."""
        _, doc = await self.material_of(value)
        return await asyncio.to_thread(preview.sphere, doc, self._image_bytes)

    async def set_material(
        self, value: Any, material: Any, selection: Any = True, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Blender's Set Material: every face of the geometry's mesh, and of every mesh its
        instances place, given the material, its only slot, and no material leaves them none;
        with a Selection field, the faces it picks, the material added to the mesh's slots
        (`fields/applied.faces_given`). What the material's fields read that it can't is
        worked out on each mesh's points and stored as the attribute it reads. The geometry's
        value, the material's document and pictures in it."""
        made = await self.geometry_of(value, cause)
        reads = store.reads_of(material)
        slots: list[str] = []
        pictures: dict[str, geometry.Image] = {}
        if material not in (None, "", {}):
            _, doc = await self.material_of(material, cause)
            slots = [document.text_of(doc).decode()]
            for ref in document.summary(doc).images:
                data = await asyncio.to_thread(self._image_bytes, ref)
                if data is None:
                    raise NotFound(IMAGE_GONE, ref=ref)
                pictures[ref.removeprefix(images.PREFIX)] = geometry.Image(guess_mime(data), data)

        slot = slots[0] if slots else None

        def given(g: geometry.Geometry) -> geometry.Geometry:
            for name, (field, kind) in reads.items():
                g = stored(g, name, "point", kind, field)
            return faces_given(g, slot, selection)

        out = await sources.worked(self, each, made, given, cause=cause)
        out.images.update(pictures)
        return await asyncio.to_thread(self.keep_geometry, out)

    async def save_material(
        self,
        value: Any,
        folder: str = "",
        name: str = "material",
        *,
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
        cause: Cause | None = None,
    ) -> tuple[Path, dict[str, Any]]:
        """Save a material into `folder` as `name`, a `.mtlx` file, each image it names beside it
        as `<name>_<node>` with its own extension; its path, and the material's value."""
        if if_exists not in files.REPLACE:
            raise Invalid(
                "If Exists is one of {list}, not {if_exists}",
                list=", ".join(files.REPLACE),
                if_exists=repr(if_exists),
            )
        ref, doc = await self.material_of(value, cause)
        try:
            target = files.join(self.paths.files, folder, _named(name))
            if if_exists == "number":
                target = files.numbered(target, padding, delimiter)
            self._keep_out(cause, target)
            files.check_replace(target, if_exists)
            made_path = self._made(target)
            summary = document.summary(doc)
            pictures = self._material_images(doc, target, if_exists, cause)
            for path, data in pictures:
                files.write_bytes(path, data)
            files.write_bytes(target, document.text_of(doc))
        except (OSError, ValueError) as e:
            raise Invalid(_os_message(e)) from e
        changed = [target, *(p for p, _ in pictures)]
        self._files_changed(f"Saved {ref} as {target}", cause, *changed, made=made_path)
        return target, store.value(ref, summary)

    def _material_images(
        self, doc: Any, target: Path, if_exists: str, cause: Cause | None
    ) -> list[tuple[Path, bytes]]:
        """The images a document names as the files to write beside it, its inputs renamed to
        them; each image once, named by the first node that uses it."""
        stem = target.name.removesuffix(EXTENSION)
        written: dict[str, str] = {}
        out: list[tuple[Path, bytes]] = []
        for i in document.file_inputs(doc):
            ref = str(i.get("value"))
            if ref not in written:
                found = self.images.find(images.image_id(ref) or "")
                if found is None:
                    raise NotFound(IMAGE_GONE, ref=ref)
                node = str(i.getparent().get("name") or "image")
                file = f"{stem}_{node}{found.suffix}"
                path = target.with_name(file)
                self._keep_out(cause, path)
                files.check_replace(path, "error" if if_exists == "error" else "overwrite")
                out.append((path, found.read_bytes()))
                written[ref] = file
            i.set("value", written[ref])
            i.attrib.pop("fileprefix", None)
        return out

    async def sweep_materials(self) -> int:
        """Delete the cache's materials nothing has used for an hour, as images are swept."""
        return await self._sweep_unused(self.materials, store.PREFIX)


def _named(name: str) -> str:
    """A file name ending in `.mtlx`; empty is `material`."""
    name = name.strip() or "material"
    return name if name.lower().endswith(EXTENSION) else f"{name}{EXTENSION}"
