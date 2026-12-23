"""Materials as glTF 2.0 has them (docs/nodes/geometry/the-value.md#materials), on their way to and
from a geometry's MaterialX documents (`materials/from_gltf.py`, `to_gltf.py`): each texture in one
(`baseColorTexture`, an extension's `clearcoatTexture`) is held as
`{"image": <content id>, "sampler": {...}}` with the rest of its texture info, its picture the
geometry's. Reading turns a file's texture indices into that, and writing back (`Textures`),
sharing each picture, sampler and texture once."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

MIMES = ("image/png", "image/jpeg", "image/webp", "image/ktx2", "image/avif")


def guess_mime(data: bytes) -> str:
    """A picture's type from its first bytes."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:12] == b"\xabKTX 20\xbb\r\n\x1a\n":
        return "image/ktx2"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return "image/avif"
    return "application/octet-stream"


def _texture_infos(material: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    """Each texture info in a material, as the object holding it and its key; walked with a
    stack."""
    found: list[tuple[dict[str, Any], str]] = []
    stack: list[Any] = [material]
    while stack:
        item = stack.pop()
        if isinstance(item, list):
            stack += item
        elif isinstance(item, dict):
            for key, value in item.items():
                if key.endswith("Texture") and isinstance(value, dict):
                    found.append((item, key))
                elif isinstance(value, dict | list):
                    stack.append(value)
    return found


def pictures_of(material: dict[str, Any]) -> list[str]:
    """The content ids of the pictures a material's textures name."""
    found = (holder[key].get("image") for holder, key in _texture_infos(material))
    return [i for i in found if isinstance(i, str)]


def material_of(
    given: Any, texture: Callable[[int], tuple[str | None, dict[str, Any]]]
) -> dict[str, Any]:
    """A file's material with its textures' pictures named (`texture` gives a texture index's
    picture id and sampler); a texture with no picture is left out."""
    if not isinstance(given, dict):
        return {}
    material = copy.deepcopy(given)
    for holder, key in _texture_infos(material):
        info = holder[key]
        if not isinstance(info.get("index"), int):
            continue
        image, sampler = texture(info.pop("index"))
        if image is None:
            del holder[key]
        else:
            info["image"] = image
            info["sampler"] = sampler
    return material


class Textures:
    """A file's images, samplers and textures as a writer gives them, each once."""

    def __init__(self, add_image: Callable[[str], int]) -> None:
        self.add_image = add_image
        self.samplers: list[dict[str, Any]] = []
        self.textures: list[dict[str, Any]] = []
        self.used: set[str] = set()

    def material(self, given: dict[str, Any]) -> dict[str, Any]:
        """A geometry's material as the file's, its textures by index."""
        material = copy.deepcopy(given)
        for holder, key in _texture_infos(material):
            info = holder[key]
            image = info.pop("image", None)
            sampler = info.pop("sampler", None) or {}
            if not isinstance(image, str):
                del holder[key]
                continue
            texture: dict[str, Any] = {"source": self.add_image(image)}
            if sampler:
                if sampler not in self.samplers:
                    self.samplers.append(sampler)
                texture["sampler"] = self.samplers.index(sampler)
            if texture not in self.textures:
                self.textures.append(texture)
            info["index"] = self.textures.index(texture)
        stack: list[Any] = [material]
        while stack:
            item = stack.pop()
            if isinstance(item, dict):
                self.used |= set(item.get("extensions") or {})
                stack += [v for v in item.values() if isinstance(v, dict | list)]
            elif isinstance(item, list):
                stack += item
        return material
