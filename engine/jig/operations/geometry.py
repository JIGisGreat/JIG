"""Geometry (docs/nodes/geometry/README.md): a 3D file read into the cache as a geometry (Load
Geometry), what one is (Geometry Info), and one saved as a file (Save Geometry), with JIG's own glTF
and OBJ code and Pixar's USD (`geometry/`); 3D files' thumbnails, which the editor draws and the
cache keeps; and the sweep of the cache's geometry and thumbnails nothing uses, as images are swept.
A Geometry value is its reference and counts, a bare reference, or a 3D file's path. The files a
glTF or OBJ names (buffers, `.mtl`, pictures) are read from beside it, and the layers a USD
stage composes where USD finds them; for a run or an agent, never JIG's own (`_keep_out`)."""

from __future__ import annotations

import asyncio
import functools
import json
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import files, geometry, references
from ..materials import store as materials
from ..media.peaks import Peaks
from .base import Cause, Invalid, NotFound, OperationsBase, _os_message

GONE = "The geometry {ref} is gone: run the node that made it again"

# 3D files the 3D Viewer read last, kept while they're unchanged, and this many seconds after
# they're read: it asks for one's binary glTF and its Geometry Info at once, and a large file
# takes seconds to read.
VIEWED, VIEWED_FOR = 2, 30.0

# A 3D file's thumbnail: a PNG the editor drew, kept as a strip's frames are, this many pixels
# on a side at least and at most, and no larger than this.
THUMBNAIL_PIXELS = (16, 1024)
LARGEST_THUMBNAIL = 4_000_000
PNG = b"\x89PNG\r\n\x1a\n"


class Thumbnails(Peaks):
    """3D files' thumbnails in the cache, `<id>.png`, named by the file's path, size and time
    and the thumbnail's size (docs/editors/file-browser/previews.md#3d-files)."""

    SUFFIX = ".png"


class GeometryOps(OperationsBase):
    _sweep_unused: Callable[..., Awaitable[int]]
    material_sphere: Callable[..., Awaitable[geometry.Geometry]]

    @functools.cached_property
    def geometries(self) -> geometry.Geometries:
        """The geometry runs made or read, in the cache's `geometry/`."""
        return geometry.Geometries(self.paths.geometry)

    @functools.cached_property
    def geometry_thumbnails(self) -> Thumbnails:
        """3D files' thumbnails, drawn by the editor's 3D Viewer and kept in the cache."""
        return Thumbnails(self.paths.geometry_thumbnails)

    @functools.cached_property
    def _viewed(self) -> dict[tuple[str, int, int], asyncio.Future[geometry.Geometry]]:
        return {}

    async def _view_3d(self, value: str) -> geometry.Geometry:
        """A 3D file the viewer shows, read once while it's unchanged, both its asks sharing the
        read (`VIEWED`)."""
        path = self._file_3d(value)
        st = path.stat()
        key = (str(path), st.st_mtime_ns, st.st_size)
        if (found := self._viewed.pop(key, None)) is None:
            found = asyncio.ensure_future(asyncio.to_thread(self._read_3d, path, None))
            later = asyncio.get_running_loop().call_later
            found.add_done_callback(lambda f: later(VIEWED_FOR, self._unview, key, f))
        self._viewed[key] = found
        while len(self._viewed) > VIEWED:
            del self._viewed[next(iter(self._viewed))]
        try:
            return await asyncio.shield(found)
        except Exception:
            self._viewed.pop(key, None)
            raise

    def _unview(self, key: tuple[str, int, int], read: asyncio.Future[geometry.Geometry]) -> None:
        if self._viewed.get(key) is read:
            del self._viewed[key]

    def keep_geometry(self, made: geometry.Geometry) -> dict[str, Any]:
        """Keep a geometry in the cache, returning its value: its reference and counts."""
        return geometry.value(self.geometries.put(made), made)

    def _read_3d(self, path: Path, cause: Cause | None) -> geometry.Geometry:
        """A 3D file as a geometry, what it names read from beside it."""
        self._keep_out(cause, path, reading=True)
        if geometry.is_usd(path):
            try:
                return geometry.read_usd(
                    path, lambda used: self._keep_out(cause, used, reading=True)
                )
            except geometry.Unreadable as e:
                raise Invalid(e.key, **e.values) from e

        def beside(uri: str) -> bytes | None:
            # As materials' files (`materials.py`): nothing up out of the file's folder either.
            parts = uri.replace("\\", "/").split("/")
            if ":" in parts[0] or Path(uri).is_absolute() or not parts[0] or ".." in parts:
                raise geometry.Unreadable(
                    "{name} names {file}, which isn't beside it", name=path.name, file=uri
                )
            found = path.parent / uri
            self._keep_out(cause, found, reading=True)
            return found.read_bytes() if found.is_file() else None

        try:
            return geometry.read_file(path.read_bytes(), path.name, beside)
        except geometry.Unreadable as e:
            raise Invalid(e.key, **e.values) from e
        except OSError as e:
            raise Invalid(_os_message(e)) from e

    def _file_3d(self, value: str) -> Path:
        path = self.path(value.strip())
        if not path.is_file():
            raise NotFound("There's no file at {value}", value=value)
        return path

    async def load_geometry(self, path: str, cause: Cause | None = None) -> dict[str, Any]:
        """A glTF, GLB, OBJ or USD file read into the cache as a geometry's value, so what's run
        with it doesn't change when the file does."""
        if not (path or "").strip():
            raise Invalid("No file was given")
        found = self._file_3d(path)
        made = await asyncio.to_thread(self._read_3d, found, cause)
        return await asyncio.to_thread(self.keep_geometry, made)

    def read_geometry(self, ref: str) -> geometry.Geometry:
        """The geometry a reference (`geometry:<id>`) names, read from the cache."""
        found = self.geometries.find(geometry.geometry_id(ref) or "")
        if found is None:
            raise NotFound(GONE.format(ref=ref))
        self.geometries.touch(found)
        try:
            return geometry.from_bytes(found.read_bytes())
        except geometry.NotGeometry as e:
            raise Invalid(e.key, **e.values) from e

    async def geometry_of(self, value: Any, cause: Cause | None = None) -> geometry.Geometry:
        """The geometry a value names: its reference's, found in the cache, or a 3D file's."""
        ref = geometry.reference_of(value)
        if ref is not None:
            return await asyncio.to_thread(self.read_geometry, ref)
        if isinstance(value, str) and value.strip():
            if value.strip().startswith(geometry.PREFIX):
                raise Invalid("{value} isn't a geometry reference", value=value)
            return await asyncio.to_thread(self._read_3d, self._file_3d(value), cause)
        if value in (None, "", {}):
            raise Invalid("No geometry was given")
        raise Invalid("That isn't geometry: link one in, or give a 3D file's path")

    async def geometry_info(
        self, value: Any, cause: Cause | None = None, *, viewed: bool = False
    ) -> dict[str, Any]:
        """What a geometry is: its counts as Realize Instances would make them, its own
        instances, its bounds, its attributes and its parts' names. `viewed`, for the 3D
        Viewer, shares a file's read with its binary glTF."""
        made = await self._shown(value) if viewed else await self.geometry_of(value, cause)

        def describe() -> dict[str, Any]:
            box = geometry.bounds(made)
            return {
                **geometry.counts(made),
                "min": box[0] if box else [0.0, 0.0, 0.0],
                "max": box[1] if box else [0.0, 0.0, 0.0],
                "attributes": geometry.attributes(made),
                "parts": list(made.instances.names) if made.instances else [],
            }

        return await asyncio.to_thread(describe)

    async def geometry_glb(self, value: Any, materialx: bool = False) -> bytes:
        """A geometry as binary glTF, as Save Geometry writes it, for the 3D Viewer to draw
        (docs/editors/3d-viewer.md#what-it-shows): its reference's, or a 3D file's read now.
        `materialx` adds each material's MaterialX document and its pictures, which Material
        Preview draws (docs/editors/3d-viewer.md#shading)."""
        made = await self._shown(value)
        try:
            return await asyncio.to_thread(geometry.gltf_write.write, made, True, materialx, True)
        except geometry.Unwritable as e:
            raise Invalid(e.key, **e.values) from e

    async def _shown(self, value: Any) -> geometry.Geometry:
        """What the 3D Viewer shows: a 3D file, read once for both its asks; a material, on the
        preview sphere (docs/nodes/materials.md#preview); or a geometry."""
        if materials.reference_of(value) is not None:
            return await self.material_sphere(value)
        if isinstance(value, str) and value.strip() and geometry.reference_of(value) is None:
            return await self._view_3d(value)
        return await self.geometry_of(value)

    async def save_geometry(
        self,
        value: Any,
        folder: str = "",
        name: str = "geometry",
        *,
        format: str = "glb",
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
        cause: Cause | None = None,
    ) -> tuple[Path, dict[str, Any]]:
        """Save a geometry into `folder` as `name`, with `format`'s extension (GLB, glTF with its
        data inside it, or USD, its pictures in `textures/` beside it but a `.usdz`'s), written
        beside it and renamed into place; its path, and the geometry's value, a 3D file's kept
        in the cache, read once for both."""
        if if_exists not in files.REPLACE:
            raise Invalid(
                "If Exists is one of {list}, not {if_exists}",
                list=", ".join(files.REPLACE),
                if_exists=repr(if_exists),
            )
        if format not in dict(geometry.SAVE_FORMATS):
            raise Invalid(
                "Format is one of {list}, not {format}",
                list=", ".join(dict(geometry.SAVE_FORMATS)),
                format=repr(format),
            )
        made = await self.geometry_of(value, cause)
        try:
            written = await asyncio.to_thread(geometry.write_files, made, format)
        except geometry.Unwritable as e:
            raise Invalid(e.key, **e.values) from e
        try:
            target = files.join(self.paths.files, folder, _named(name, format))
            if if_exists == "number":
                target = files.numbered(target, padding, delimiter)
            self._keep_out(cause, target)
            files.check_replace(target, if_exists)
            made_path = self._made(target)
            files.write_bytes(target, written.data)
            # USD's pictures beside it, named by their content, so one already there is the same.
            beside = [target.parent / path for path in written.files]
            for path, data in zip(beside, written.files.values(), strict=True):
                self._keep_out(cause, path)
                files.write_bytes(path, data)
        except (OSError, ValueError) as e:
            raise Invalid(_os_message(e)) from e
        ref = geometry.reference_of(value)
        self._files_changed(
            f"Saved {ref or value} as {target}", cause, target, *beside, made=made_path
        )
        if ref is not None:
            return target, geometry.value(ref, made)
        return target, await asyncio.to_thread(self.keep_geometry, made)

    def _thumbnail_id(self, path: str, size: int) -> str:
        found = self._file_3d(path)
        if found.suffix.lower() not in geometry.READS:
            raise Invalid("{name} isn't a 3D file Load Geometry reads", name=found.name)
        st = found.stat()
        lo, hi = THUMBNAIL_PIXELS
        key = {
            "thumbnail": str(found),
            "size": st.st_size,
            "time": st.st_mtime_ns,
            "pixels": max(lo, min(int(size), hi)),
        }
        return references.content_id(json.dumps(key, sort_keys=True).encode())

    def geometry_thumbnail(self, path: str, size: int) -> bytes | None:
        """A 3D file's thumbnail `size` pixels on a side as the editor drew it, kept while the
        file is unchanged; None when it isn't drawn yet
        (docs/editors/file-browser/previews.md#3d-files)."""
        kept = self.geometry_thumbnails.find(self._thumbnail_id(path, size))
        if kept is None:
            return None
        self.geometry_thumbnails.touch(kept)
        return kept.read_bytes()

    def keep_geometry_thumbnail(self, path: str, size: int, data: bytes) -> None:
        """Keep a 3D file's thumbnail, a PNG the editor drew, for the file as it is now."""
        if not data.startswith(PNG) or len(data) > LARGEST_THUMBNAIL:
            raise Invalid("A thumbnail is a PNG of at most 4 MB")
        kept = self.geometry_thumbnails
        try:
            kept.write(kept.path(self._thumbnail_id(path, size)), data)
        except OSError as e:
            raise Invalid(_os_message(e)) from e

    async def sweep_geometry(self) -> int:
        """Delete the cache's geometry and 3D files' thumbnails nothing has used for an hour, as
        images are swept."""
        gone = await self._sweep_unused(self.geometries, geometry.PREFIX)
        return gone + await self.geometry_thumbnails.sweep_unused(set)


def _named(name: str, format: str) -> str:
    """A file name with Format's extension, replacing a 3D file's own (`a.obj` saved as GLB is
    `a.glb`) and added to anything else; empty is `geometry`."""
    name = name.strip() or "geometry"
    stem, dot, ext = name.rpartition(".")
    if dot and stem and f".{ext.lower()}" in geometry.READS:
        name = stem
    return f"{name}.{format}"
