"""A geometry's materials written as USD's (docs/nodes/geometry/files.md#usd), UsdShade as USD
carries MaterialX: each document a Material prim in a `_materials` scope, as Blender's exporter puts
them, its nodes Shaders named as the document names them, each `info:id` its MaterialX definition,
its nodegraphs NodeGraphs, and its surface the Material's `outputs:mtlx:surface`. Beside it, for
what reads USD without MaterialX, a UsdPreviewSurface of glTF's model of it (`usd_preview.py`) is
its `outputs:surface`. A mesh's faces are bound to their slot's material, by a GeomSubset for
each slot where it has several. Each picture is a file in `textures/`, named by its content,
which a `.usdz` holds and the other formats have beside them. A shared mesh's materials are in
its prototype, which can name nothing outside it. pxr has no stubs, so its modules are `Any`
here."""

from __future__ import annotations

import importlib
from typing import Any

import numpy as np
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from ..images import PREFIX
from ..materials import document, to_gltf
from ..materials import values as mx
from ..materials.definitions import definition_of
from .model import Image, Mesh
from .usd_preview import Writer as Preview

TEXTURES = "textures"
SUFFIXES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/ktx2": "ktx2",
            "image/avif": "avif"}  # fmt: skip
# MaterialX's types as USD's, as UsdMtlx has them; a shader's or a material's is a token.
TYPES = {
    "float": "Float", "integer": "Int", "boolean": "Bool", "string": "String", "filename": "Asset",
    "color3": "Color3f", "color4": "Color4f", "vector2": "Float2", "vector3": "Float3",
    "vector4": "Float4", "matrix33": "Matrix3d", "matrix44": "Matrix4d",
    "floatarray": "FloatArray", "integerarray": "IntArray",
}  # fmt: skip
VERSION = "config:mtlx:version"


def _pxr(name: str) -> Any:
    return importlib.import_module(f"pxr.{name}")


def definition(el: Any) -> str | None:
    """A node's definition's name (`definitions.definition_of`)."""
    d = definition_of(el)
    return d.name if d else None


class Shading:
    """The materials written into a stage, each once in each scope, and the pictures they name,
    by their paths."""

    def __init__(self, stage: Any, images: dict[str, Image]) -> None:
        self.stage, self.images = stage, images
        self.Sdf, self.Tf, self.UsdGeom, self.UsdShade, self.Gf = (
            _pxr(n) for n in ("Sdf", "Tf", "UsdGeom", "UsdShade", "Gf")
        )
        self.made: dict[tuple[str, str], Any] = {}
        self.files: dict[str, bytes] = {}

    def asset(self, key: str) -> Any:
        """A picture's path, its file kept to write; None for one the geometry hasn't."""
        found = self.images.get(key)
        if found is None:
            return None
        path = f"{TEXTURES}/{key}.{SUFFIXES.get(found.mime, 'bin')}"
        self.files[path] = found.data
        return self.Sdf.AssetPath(f"./{path}")

    def bind(self, prim: Any, m: Mesh, scope: str) -> None:
        """A mesh's faces bound to their slots' materials."""
        slots = [self.material(t, scope) if t else None for t in m.materials]
        if not any(s is not None for s in slots):
            return
        given = m.attributes.get("material_index")
        faces = m.size("face")
        index = np.zeros(faces, np.int64) if given is None else given.data.astype(np.int64)
        index = np.clip(index, 0, len(slots) - 1)
        used = sorted({int(i) for i in np.unique(index)})
        api = self.UsdShade.MaterialBindingAPI.Apply(prim.GetPrim())
        if len(used) == 1:
            if (only := slots[used[0]]) is not None:
                api.Bind(only)
            return
        for s in used:
            if (material := slots[s]) is None:
                continue
            faces_of = np.flatnonzero(index == s).astype(np.int32)
            name = material.GetPrim().GetName()
            subset = api.CreateMaterialBindSubset(
                name, _pxr("Vt").IntArray.FromNumpy(faces_of), self.UsdGeom.Tokens.face
            )
            self.UsdShade.MaterialBindingAPI.Apply(subset.GetPrim()).Bind(material)
        api.SetMaterialBindSubsetsFamilyType(self.UsdGeom.Tokens.nonOverlapping)

    def material(self, text: str, scope: str) -> Any:
        """A document's Material in `scope`'s `_materials`, written the first time it's asked."""
        if (scope, text) in self.made:
            return self.made[(scope, text)]
        doc = etree.fromstring(text.encode(), document.PARSER)
        found = to_gltf.surface_of(doc)
        named = str(found[0].get("uiname") or found[0].get("name")) if found else "material"
        folder = f"{scope}/_materials"
        if not self.stage.GetPrimAtPath(folder).IsValid():
            self.UsdGeom.Scope.Define(self.stage, folder)
        base = self.Tf.MakeValidIdentifier(named)
        path, n = f"{folder}/{base}", 1
        while self.stage.GetPrimAtPath(path).IsValid():
            path, n = f"{folder}/{base}_{n}", n + 1
        material = self.UsdShade.Material.Define(self.stage, path)
        if all(definition(el) is not None for el in document.nodes_of(doc)):
            _Network(self, material, doc).write()
        Preview(self.stage, material, self.asset).write(to_gltf.material(doc))
        self.made[(scope, text)] = material
        return material


class _Network:
    """A document's nodes and nodegraphs as a Material's Shaders and NodeGraphs."""

    def __init__(self, shading: Shading, material: Any, doc: Any) -> None:
        self.s, self.material, self.doc = shading, material, doc
        self.kinds = shading.Sdf.ValueTypeNames
        self.shaders: dict[tuple[str, str], Any] = {}
        self.graphs: dict[str, Any] = {}

    def kind(self, mx_type: str) -> Any:
        return getattr(self.kinds, TYPES.get(mx_type, "Token"))

    def value(self, text: str, mx_type: str) -> Any:
        if mx_type == "filename":
            if text.startswith(PREFIX):
                return self.s.asset(text.removeprefix(PREFIX))
            return self.s.Sdf.AssetPath(text)
        if mx_type in ("matrix33", "matrix44"):
            numbers = [float(p) for p in text.split(",")]
            matrix = self.s.Gf.Matrix3d if mx_type == "matrix33" else self.s.Gf.Matrix4d
            return matrix(*numbers)
        if mx_type.endswith("array"):
            return [float(p) if mx_type == "floatarray" else int(p) for p in text.split(",")]
        found = mx.parsed(text, mx_type)
        return tuple(found) if isinstance(found, list) else found

    def write(self) -> None:
        root = self.material.GetPath()
        scopes: list[tuple[str, Any, Any]] = []
        for el in self.doc:
            if el.tag == "nodegraph":
                graph = self.s.UsdShade.NodeGraph.Define(
                    self.s.stage, root.AppendChild(el.get("name"))
                )
                self.graphs[str(el.get("name"))] = graph
                for i in el.iter("input"):
                    if i.getparent() is el:
                        self.set(
                            graph.CreateInput(str(i.get("name")), self.kind(str(i.get("type")))), i
                        )
                scopes += [(str(el.get("name")), n, graph) for n in el if _node(n)]
            elif _node(el) and el.get("type") != "material":
                scopes.append(("", el, None))
        for scope, el, graph in scopes:
            parent = graph.GetPath() if graph is not None else root
            shader = self.s.UsdShade.Shader.Define(self.s.stage, parent.AppendChild(el.get("name")))
            shader.SetShaderId(definition(el))
            self.shaders[(scope, str(el.get("name")))] = shader
        for name, graph in self.graphs.items():
            el = next(g for g in self.doc.iter("nodegraph") if g.get("name") == name)
            for o in el.iter("output"):
                out = graph.CreateOutput(str(o.get("name")), self.kind(str(o.get("type"))))
                if (source := self.source(o, name, str(o.get("type")))) is not None:
                    out.ConnectToSource(source)
        for scope, el, graph in scopes:
            shader = self.shaders[(scope, str(el.get("name")))]
            for i in el.iter("input"):
                inp = shader.CreateInput(str(i.get("name")), self.kind(str(i.get("type"))))
                self.set(inp, i, scope, graph)
            # Its inputs in the document's order, which USD would sort, so they read back so.
            order = [f"inputs:{i.get('name')}" for i in el.iter("input")]
            shader.GetPrim().SetPropertyOrder(order)
        for el in self.doc:
            if _node(el) and el.get("type") == "material":
                self.surface(el)
                break
        self.material.GetPrim().CreateAttribute(
            VERSION, self.kinds.String, False, self.s.Sdf.VariabilityUniform
        ).Set(document.WRITTEN_VERSION)

    def surface(self, el: Any) -> None:
        for i in el.iter("input"):
            source = self.source(i, "", "token")
            if source is None:
                continue
            if i.get("type") == "surfaceshader":
                self.material.CreateSurfaceOutput("mtlx").ConnectToSource(source)
            elif i.get("type") == "displacementshader":
                self.material.CreateDisplacementOutput("mtlx").ConnectToSource(source)

    def source(self, el: Any, scope: str, mx_type: str) -> Any:
        """What an input or a nodegraph's output is linked to: a node's output, or a nodegraph's."""
        if (name := el.get("nodename")) is not None:
            shader = self.shaders.get((scope, str(name)))
            out = str(el.get("output") or "out")
            return None if shader is None else shader.CreateOutput(out, self.kind(mx_type))
        if (name := el.get("nodegraph")) is not None and name in self.graphs:
            graph = self.graphs[str(name)]
            outs = graph.GetOutputs()
            wanted = el.get("output")
            found = next((o for o in outs if o.GetBaseName() == wanted), outs[0] if outs else None)
            if found is None and wanted is not None:
                found = graph.CreateOutput(str(wanted), self.kind(mx_type))
            return found
        return None

    def set(self, inp: Any, el: Any, scope: str = "", graph: Any = None) -> None:
        mx_type = str(el.get("type"))
        if (face := el.get("interfacename")) is not None and graph is not None:
            inp.ConnectToSource(graph.CreateInput(str(face), self.kind(mx_type)))
        elif (source := self.source(el, scope, mx_type)) is not None:
            inp.ConnectToSource(source)
        elif (text := el.get("value")) is not None and (
            value := self.value(str(text), mx_type)
        ) is not None:
            inp.Set(value)
        if (space := el.get("colorspace")) is not None:
            inp.GetAttr().SetColorSpace(str(space))


def _node(el: Any) -> bool:
    return isinstance(el.tag, str) and el.tag not in document.NOT_NODES
