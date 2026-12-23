"""A USD stage's materials read (docs/nodes/geometry/files.md#usd), as USD carries them in UsdShade:

- **MaterialX's** network, a Material's `outputs:mtlx:surface`, each Shader's `info:id` one of
  MaterialX's definitions, read as the document it is, its nodegraphs' nodes in it as theirs;
  `usd_shade.py` writes it.
- **UsdPreviewSurface**, the universal surface, where there's no MaterialX, made glTF's and so
  glTF PBR's (`usd_preview.py`, `materials/from_gltf.py`), as Blender makes it a Principled BSDF.

A mesh's slots are the materials bound to it and to its GeomSubsets of faces, each once; faces
no binding reaches have an empty slot. Each picture a texture names is read through USD's
resolver, from beside the file or inside a `.usdz`, its file given to `allowed` first; one that
isn't a picture glTF holds is left out. pxr has no stubs, so its modules are `Any` here."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from ..images import PREFIX
from ..materials import document, from_gltf
from ..materials import values as mx
from ..materials.definitions import node_defs
from ..references import content_id
from .model import Image
from .textures import MIMES, guess_mime
from .usd_preview import Reader as Preview

MATERIAL = "ND_surfacematerial"


def _pxr(name: str) -> Any:
    return importlib.import_module(f"pxr.{name}")


class Materials:
    """The materials a stage's meshes are bound to, each read once, and their pictures."""

    def __init__(self, time: Any, allowed: Callable[[Path], None]) -> None:
        self.time, self.allowed = time, allowed
        self.UsdShade, self.Ar = _pxr("UsdShade"), _pxr("Ar")
        self.documents: dict[str, str | None] = {}
        self.images: dict[str, Image] = {}

    def slots(self, prim: Any, faces: int) -> tuple[list[str], np.ndarray | None]:
        """A mesh's materials and each face's slot; none if nothing's bound to it."""
        api = self.UsdShade.MaterialBindingAPI(prim)
        own = self.document(api.ComputeBoundMaterial()[0])
        found: list[str] = []
        index = np.full(faces, -1, np.int64)
        for subset in api.GetMaterialBindSubsets():
            bound = self.UsdShade.MaterialBindingAPI(subset.GetPrim()).ComputeBoundMaterial()[0]
            if (text := self.document(bound)) is None:
                continue
            at = np.asarray(subset.GetIndicesAttr().Get(self.time) or [], np.int64)
            at = at[(at >= 0) & (at < faces)]
            if text not in found:
                found.append(text)
            index[at] = found.index(text)
        if (index < 0).any():
            rest = own or ""
            if rest not in found:
                found.append(rest)
            index[index < 0] = found.index(rest)
        if not any(found):
            return [], None
        return found, index.astype(np.int32)

    def document(self, material: Any) -> str | None:
        """A Material's document, MaterialX's network or glTF PBR of its UsdPreviewSurface; None
        for one that's neither."""
        if not material:
            return None
        key = str(material.GetPath())
        if key not in self.documents:
            name = material.GetPrim().GetName()
            found = self._network(material, name)
            if found is None:
                found = self._preview(material, name)
            self.documents[key] = found
        return self.documents[key]

    def _shader(self, output: Any) -> tuple[Any, str] | None:
        """The Shader and its output a Material's output or a Shader's input takes its value
        from, through any NodeGraphs between."""
        if not output:
            return None
        for attr in output.GetValueProducingAttributes():
            base, kind = self.UsdShade.Utils.GetBaseNameAndType(attr.GetName())
            if kind == self.UsdShade.AttributeType.Output:
                return self.UsdShade.Shader(attr.GetPrim()), str(base)
        return None

    def _preview(self, material: Any, name: str) -> str | None:
        found = self._shader(material.GetSurfaceOutput())
        if found is None or found[0].GetShaderId() != "UsdPreviewSurface":
            return None
        gltf = Preview(found[0], self.image).read()
        return from_gltf.text({**gltf, "name": name})

    def _network(self, material: Any, name: str) -> str | None:
        found = self._shader(material.GetSurfaceOutput("mtlx"))
        if found is None:
            return None
        # Each shader's definition and inputs, a link its shader's path and output.
        read: dict[str, tuple[str, dict[str, Any]]] = {}
        stack = [found[0]]
        while stack:
            shader = stack.pop()
            path = str(shader.GetPath())
            if path in read:
                continue
            nodedef = node_defs().get(str(shader.GetShaderId()))
            if nodedef is None:
                return None
            read[path] = (nodedef.name, {})
            ports = {p.name: p.type for p in nodedef.inputs}
            for inp in shader.GetInputs():
                port = ports.get(str(inp.GetBaseName()))
                if port is None:
                    continue
                up = self._shader(inp)
                if up is not None:
                    stack.append(up[0])
                    read[path][1][str(inp.GetBaseName())] = (str(up[0].GetPath()), up[1])
                elif (value := self._value(inp, port)) is not None:
                    read[path][1][str(inp.GetBaseName())] = value
        surface = _made(read, str(found[0].GetPath()), found[1])
        if surface is None:
            return None
        try:
            written = document.written(mx.node_value(MATERIAL, {"surfaceshader": surface}))
            document.parsed(written)
        except (document.NotMaterial, ValueError):
            return None
        return from_gltf.named(written, name)

    def _value(self, inp: Any, mx_type: str) -> Any:
        """An input's constant as a MaterialX value; None for one that has none."""
        attrs = inp.GetValueProducingAttributes()
        value = attrs[0].Get(self.time) if attrs else None
        if value is None or mx_type.startswith("matrix"):
            return None
        if mx_type == "filename":
            key = self.image(value)
            return None if key is None else PREFIX + key
        if mx_type in mx.SIZES:
            return [float(v) for v in value]
        if mx_type in ("float", "integer", "boolean"):
            return {"float": float, "integer": int, "boolean": bool}[mx_type](value)
        return str(value)

    def image(self, asset: Any) -> str | None:
        """A texture's file read as a picture kept with the geometry: its content id, or None
        for one that isn't there or isn't a picture glTF holds."""
        resolved = str(getattr(asset, "resolvedPath", "") or "")
        if not resolved:
            return None
        self.allowed(Path(resolved.split("[", 1)[0]))
        found = self.Ar.GetResolver().OpenAsset(self.Ar.ResolvedPath(resolved))
        if not found:
            return None
        data = bytes(found.GetBuffer())
        mime = guess_mime(data)
        if mime not in MIMES:
            return None
        key = content_id(data)
        self.images[key] = Image(mime, data)
        return key


def _made(read: dict[str, tuple[str, dict[str, Any]]], root: str, output: str) -> Any:
    """The shaders read as a shader value, each made after those it links to, by a stack; None
    for a network that links back to itself."""
    made: dict[str, dict[str, Any]] = {}
    stack: list[tuple[str, bool]] = [(root, False)]
    walking: set[str] = set()
    while stack:
        path, ready = stack.pop()
        if path in made:
            continue
        nodedef, inputs = read[path]
        links = [v[0] for v in inputs.values() if isinstance(v, tuple)]
        if not ready:
            if path in walking:
                return None
            walking.add(path)
            stack.append((path, True))
            stack.extend((up, False) for up in links if up not in made)
            continue
        given = {
            k: _output(made[v[0]], v[1]) if isinstance(v, tuple) else v for k, v in inputs.items()
        }
        made[path] = mx.node_value(nodedef, given)
    return _output(made[root], output)


def _output(value: dict[str, Any], output: str) -> dict[str, Any]:
    """A node's value read at another of its outputs."""
    return {**value, "output": output}
