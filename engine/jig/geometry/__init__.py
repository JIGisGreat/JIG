"""Geometry (docs/nodes/geometry/README.md): the `geometry` value, as Blender's (`model.py`), kept
in the cache by its content (`store.py`), and read from and written as 3D files with JIG's own code:
glTF 2.0 and GLB (`gltf_read.py`, `gltf_meshes.py`, `gltf_write.py`) and OBJ with its `.mtl`
(`obj.py`), their materials glTF's (`textures.py`), in Blender's space (`axes.py`); and USD
by Pixar's `usd-core` (`usd_read.py`, `usd_write.py`), which reads a stage from its file.
Blender's mesh primitives are made in `primitives.py` and `round.py`; geometry is moved in
`transform.py`, joined and its instances realized in `join.py`, attributes moved between
domains and types in `domains.py`, and made points and instances on them in `points.py`, spread
over faces by `scatter.py`; named attributes are stored, removed and summed up in `named.py`;
meshes are cut by one another in `boolean.py`, on `manifold3d`."""

from __future__ import annotations

import struct
from collections.abc import Callable
from pathlib import Path, PurePath

from . import gltf_read, gltf_write, obj, usd_read, usd_write
from .model import (
    Attribute,
    Geometry,
    Image,
    Instances,
    Mesh,
    Unreadable,
    Unwritable,
    attributes,
    bounds,
    counts,
)
from .store import PREFIX, Geometries, NotGeometry, from_bytes, geometry_id, reference_of, value

# What Load Geometry reads and Save Geometry writes, by extension.
USD = (".usd", ".usda", ".usdc", ".usdz")
READS = (".gltf", ".glb", ".obj", *USD)
SAVE_FORMATS = [("glb", "GLB"), ("gltf", "glTF"), ("usdz", "USDZ"), ("usdc", "USDC"),
                ("usda", "USDA"), ("usd", "USD")]  # fmt: skip


def read_file(data: bytes, name: str, beside: Callable[[str], bytes | None]) -> Geometry:
    """A 3D file's bytes as a geometry, by its extension (a GLB whatever it's called), the files
    it names read by `beside`, which gives None for one that isn't there."""
    suffix = PurePath(name).suffix.lower()
    if data[:4] == b"glTF" or suffix in (".gltf", ".glb"):

        def needed(uri: str) -> bytes:
            found = beside(uri)
            if found is None:
                raise Unreadable("{name} needs {file}, which isn't there", name=name, file=uri)
            return found

        return _damaged(lambda: gltf_read.read(data, name, needed), name)
    if suffix == ".obj":
        return _damaged(lambda: obj.read(data, name, beside), name)
    raise Unreadable(
        "{name} isn't a 3D file JIG reads ({known})", name=name, known=", ".join(READS)
    )


def _damaged(read: Callable[[], Geometry], name: str) -> Geometry:
    """What `read` gives, a file whose data isn't as its format says Unreadable as damaged
    rather than Python's own error: a key it lacks, a count that isn't one, a short array."""
    try:
        return read()
    except Unreadable:
        raise
    except (KeyError, IndexError, TypeError, ValueError, AttributeError, struct.error) as e:
        why = f"{e.args[0]!r} is missing" if isinstance(e, KeyError) and e.args else str(e)
        raise Unreadable("{name} is damaged: {error}", name=name, error=why) from e


def is_usd(path: PurePath) -> bool:
    """Whether a 3D file is USD, which is read from its file, not its bytes (`read_usd`)."""
    return path.suffix.lower() in USD


def read_usd(path: Path, allowed: Callable[[Path], None]) -> Geometry:
    """A USD file as a geometry, its stage composed from the layers it names, each given to
    `allowed`, which refuses one by raising."""
    return usd_read.read(path, allowed)


def write_file(geometry: Geometry, format: str) -> bytes:
    """A geometry as a file of `format`, one of SAVE_FORMATS, without the files it names."""
    return write_files(geometry, format).data


def write_files(geometry: Geometry, format: str) -> usd_write.Written:
    """A geometry as a file of `format`, one of SAVE_FORMATS, and the files to put beside it:
    USD's pictures, but a `.usdz`'s, which it holds."""
    if format not in dict(SAVE_FORMATS):
        raise Unwritable(
            "Format is one of {list}, not {format}",
            list=", ".join(dict(SAVE_FORMATS)),
            format=repr(format),
        )
    if format in usd_write.FORMATS:
        return usd_write.write(geometry, format)
    return usd_write.Written(gltf_write.write(geometry, binary=format == "glb"))


__all__ = [
    "PREFIX",
    "READS",
    "USD",
    "SAVE_FORMATS",
    "Attribute",
    "Geometries",
    "Geometry",
    "Image",
    "Instances",
    "Mesh",
    "NotGeometry",
    "Unreadable",
    "Unwritable",
    "attributes",
    "bounds",
    "counts",
    "from_bytes",
    "geometry_id",
    "is_usd",
    "read_file",
    "read_usd",
    "reference_of",
    "value",
    "write_file",
    "write_files",
]
