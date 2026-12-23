"""A material shown on Blender's preview sphere (docs/nodes/materials.md#preview), for the 3D
Viewer: a smooth sphere given the material as glTF's metallic-roughness model has it
(`to_gltf.py`), with the pictures its textures name, which Solid draws; Material Preview draws
the document itself, which the sphere's slot holds."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..geometry import Geometry, Image
from ..geometry.round import uv_sphere
from ..geometry.textures import guess_mime, pictures_of
from ..images import PREFIX
from .document import text_of
from .to_gltf import material

# Blender's preview sphere: a UV sphere, smooth.
SEGMENTS, RINGS = 64, 32


def sphere(doc: Any, image: Callable[[str], bytes | None]) -> Geometry:
    """Blender's preview sphere with the material on it, named as the material is; `image`
    gives a picture's bytes from its reference."""
    made = uv_sphere(SEGMENTS, RINGS, 1.0)
    mesh = made.mesh
    assert mesh is not None
    mesh.attributes.pop("sharp_face", None)
    found = material(doc)
    for key in pictures_of(found):
        if (data := image(PREFIX + key)) is not None:
            made.images[key] = Image(guess_mime(data), data)
    mesh.materials = [text_of(doc).decode()]
    made.name = found.get("name", "")
    return made
