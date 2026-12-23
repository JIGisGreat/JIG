"""A geometry as USD (docs/nodes/geometry/files.md#usd), by Pixar's `usd-core`: `.usda` text,
`.usdc` and `.usd` binary (crate), or `.usdz`, a package of a `.usdc`. The stage is Z up in
metres, its default prim `/root`, as Blender's exporter writes it.

- **Each mesh** is a Mesh prim of its faces as they are (not made triangles); its loose edges
  are a linear BasisCurves and its loose points a Points prim beside it.
- **Each instance** is an Xform with its transform and name, holding what it places. A
  geometry placed more than once is written once, under the abstract `/prototypes`, and each
  instance references it, instanceable, as USD keeps a mesh used twice.
- **Attributes** are primvars, their interpolation their domain's: `UVMap` is `st`, `Colour` is
  `displayColor` with `displayOpacity`, `custom_normal` is `normals`, Blender's where a mesh
  has none of its own (`normals.py`); an edge's or an instance's has no place in USD and isn't
  written, nor are `material_index` and `sharp_face`.
- **Materials** are UsdShade's, MaterialX's nodes and a UsdPreviewSurface, each mesh's faces
  bound to them (`usd_shade.py`); their pictures are files in `textures/`, inside a `.usdz` and
  beside the others (`Written.files`).

pxr has no stubs, so its modules are `Any` here."""

from __future__ import annotations

import importlib
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .model import Attribute, Geometry, Mesh, Unwritable, anonymous, loose_edges, walk
from .normals import SHARP_FACE, with_normals
from .usd_shade import Shading

FORMATS = ("usd", "usda", "usdc", "usdz")
_INTERPOLATION = {"point": "vertex", "face": "uniform", "corner": "faceVarying"}


def _pxr(name: str) -> Any:
    return importlib.import_module(f"pxr.{name}")


@dataclass
class Written:
    """A USD file, and the files it names to be put beside it, by their paths from it."""

    data: bytes
    files: dict[str, bytes] = field(default_factory=dict[str, bytes])


def write(root: Geometry, format: str) -> Written:
    """A geometry as a USD file of `format`, one of FORMATS."""
    Usd, UsdUtils = _pxr("Usd"), _pxr("UsdUtils")
    with tempfile.TemporaryDirectory(prefix="jig-usd-") as folder:
        layer = Path(folder) / f"geometry.{'usdc' if format == 'usdz' else format}"
        stage = Usd.Stage.CreateNew(str(layer))
        writer = _Writer(stage, root)
        writer.write(root)
        stage.GetRootLayer().Save()
        del stage
        files = writer.shading.files
        if format != "usdz":
            return Written(layer.read_bytes(), files)
        for path, data in files.items():
            (Path(folder) / path).parent.mkdir(parents=True, exist_ok=True)
            (Path(folder) / path).write_bytes(data)
        package = Path(folder) / "geometry.usdz"
        if not UsdUtils.CreateNewUsdzPackage(str(layer), str(package)):
            raise Unwritable("The USDZ package couldn't be made")
        return Written(package.read_bytes())


class _Writer:
    def __init__(self, stage: Any, root: Geometry) -> None:
        self.stage = stage
        self.shading = Shading(stage, {k: v for g in walk(root) for k, v in g.images.items()})
        self.Sdf, self.Tf, self.UsdGeom, self.Vt = (_pxr(n) for n in ("Sdf", "Tf", "UsdGeom", "Vt"))
        self.prototypes: dict[int, str] = {}

    def name(self, parent: str, wanted: str, fallback: str) -> str:
        """A child's path: its name made a USD identifier, numbered if its sibling has it."""
        base = self.Tf.MakeValidIdentifier(wanted) if wanted else fallback
        path, n = f"{parent}/{base}", 1
        while self.stage.GetPrimAtPath(path).IsValid():
            path, n = f"{parent}/{base}_{n}", n + 1
        return path

    def write(self, root: Geometry) -> None:
        UsdGeom, stage = self.UsdGeom, self.stage
        UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
        UsdGeom.SetStageMetersPerUnit(stage, 1.0)
        top = UsdGeom.Xform.Define(stage, "/root").GetPrim()
        stage.SetDefaultPrim(top)
        uses: dict[int, int] = {}
        for g in walk(root):
            for i, ref in enumerate(g.instances.references if g.instances else ()):
                n = int((g.instances.reference_index == i).sum()) if g.instances else 0
                uses[id(ref)] = uses.get(id(ref), 0) + n
        shared = [g for g in walk(root) if g is not root and uses.get(id(g), 0) > 1]
        if shared:
            stage.CreateClassPrim("/prototypes")
            for g in shared:
                self.prototypes[id(g)] = self.name("/prototypes", g.name, "geometry")
                UsdGeom.Xform.Define(stage, self.prototypes[id(g)])
        # What each prim holds, a list rather than recursion: instances nest as deep as made.
        # Each with the scope its materials are in: the root's, or its prototype's.
        todo = [("/root", root, "/root")]
        todo += [(self.prototypes[id(g)], g, self.prototypes[id(g)]) for g in shared]
        while todo:
            path, g, scope = todo.pop()
            if g.mesh is not None:
                self.mesh(path, g.mesh, g.name, scope)
            if not g.instances:
                continue
            ins = g.instances
            for k, ref_at in enumerate(ins.reference_index):
                ref = ins.references[int(ref_at)]
                name = ins.names[k] if k < len(ins.names) else ref.name
                child = self.name(path, name, "instance")
                xf = UsdGeom.Xform.Define(stage, child)
                matrix = np.asarray(ins.transforms[k], np.float64).T
                xf.AddTransformOp().Set(self._matrix(matrix))
                if id(ref) in self.prototypes:
                    prim = xf.GetPrim()
                    prim.GetReferences().AddInternalReference(self.prototypes[id(ref)])
                    prim.SetInstanceable(True)
                else:
                    todo.append((child, ref, scope))

    def _matrix(self, m: np.ndarray) -> Any:
        return _pxr("Gf").Matrix4d(*m.ravel().tolist())

    def mesh(self, parent: str, m: Mesh, name: str, scope: str) -> None:
        UsdGeom, Vt = self.UsdGeom, self.Vt
        points = np.ascontiguousarray(m.positions, np.float32)
        faces = m.size("face")
        if faces:
            prim = UsdGeom.Mesh.Define(self.stage, self.name(parent, name, "mesh"))
            prim.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(points))
            sizes = np.diff(m.face_offsets).astype(np.int32)
            prim.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(sizes))
            prim.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(m.corner_verts.astype(np.int32)))
            prim.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
            self.extent(prim, points)
            self.primvars(prim, with_normals(m))
            self.shading.bind(prim, m, scope)
        edges = loose_edges(m) if faces else m.edges
        if len(edges):
            curves = UsdGeom.BasisCurves.Define(self.stage, self.name(parent, "edges", "edges"))
            ends = np.ascontiguousarray(points[edges.ravel()], np.float32)
            curves.CreateTypeAttr(UsdGeom.Tokens.linear)
            curves.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(ends))
            twos = np.full(len(edges), 2, np.int32)
            curves.CreateCurveVertexCountsAttr(Vt.IntArray.FromNumpy(twos))
            self.extent(curves, ends)
        used = np.zeros(len(points), bool)
        used[m.corner_verts] = True
        used[m.edges.ravel()] = True
        if (~used).any():
            loose = np.ascontiguousarray(points[~used], np.float32)
            dots = UsdGeom.Points.Define(self.stage, self.name(parent, "points", "points"))
            dots.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(loose))
            self.extent(dots, loose)

    def extent(self, prim: Any, points: np.ndarray) -> None:
        if len(points):
            box = np.stack([points.min(axis=0), points.max(axis=0)]).astype(np.float32)
            prim.CreateExtentAttr(self.Vt.Vec3fArray.FromNumpy(box))

    def primvars(self, prim: Any, m: Mesh) -> None:
        UsdGeom, Sdf, Vt = self.UsdGeom, self.Sdf, self.Vt
        api = UsdGeom.PrimvarsAPI(prim)
        for name, a in m.attributes.items():
            interpolation = _INTERPOLATION.get(a.domain)
            if interpolation is None or name in ("position", "material_index", SHARP_FACE):
                continue
            if anonymous(name):
                continue
            if name == "custom_normal" and a.data.ndim == 2 and a.data.shape[1] == 3:
                prim.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(_floats(a.data)))
                prim.SetNormalsInterpolation(interpolation)
                continue
            if name == "Colour" and a.data.ndim == 2 and a.data.shape[1] in (3, 4):
                rgba = _floats(a.data / 255.0 if a.data.dtype == np.uint8 else a.data)
                colour = api.CreatePrimvar("displayColor", Sdf.ValueTypeNames.Color3fArray)
                colour.Set(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(rgba[:, :3])))
                colour.SetInterpolation(interpolation)
                if rgba.shape[1] == 4 and (rgba[:, 3] < 1).any():
                    opacity = api.CreatePrimvar("displayOpacity", Sdf.ValueTypeNames.FloatArray)
                    opacity.Set(Vt.FloatArray.FromNumpy(np.ascontiguousarray(rgba[:, 3])))
                    opacity.SetInterpolation(interpolation)
                continue
            typed = _typed(a, Sdf, Vt)
            if typed is None:
                continue
            kind, values = typed
            named = "st" if name == "UVMap" else self.Tf.MakeValidIdentifier(name)
            if name == "UVMap" and kind == Sdf.ValueTypeNames.Float2Array:
                kind = Sdf.ValueTypeNames.TexCoord2fArray
            pv = api.CreatePrimvar(named, kind)
            pv.Set(values)
            pv.SetInterpolation(interpolation)


def _floats(data: np.ndarray) -> np.ndarray:
    return np.ascontiguousarray(data, np.float32)


def _typed(a: Attribute, Sdf: Any, Vt: Any) -> tuple[Any, Any] | None:
    """An attribute's USD type and its values; None for one USD has no array of."""
    data = a.data
    width = 1 if data.ndim == 1 else data.shape[1]
    names = Sdf.ValueTypeNames
    if data.dtype == np.bool_ and width == 1:
        return names.BoolArray, Vt.BoolArray.FromNumpy(np.ascontiguousarray(data))
    if np.issubdtype(data.dtype, np.integer):
        kinds = {1: (names.IntArray, Vt.IntArray), 2: (names.Int2Array, Vt.Vec2iArray),
                 3: (names.Int3Array, Vt.Vec3iArray),
                 4: (names.Int4Array, Vt.Vec4iArray)}  # fmt: skip
        if width not in kinds:
            return None
        kind, array = kinds[width]
        return kind, array.FromNumpy(np.ascontiguousarray(data, np.int32))
    kinds = {1: (names.FloatArray, Vt.FloatArray), 2: (names.Float2Array, Vt.Vec2fArray),
             3: (names.Float3Array, Vt.Vec3fArray),
             4: (names.Float4Array, Vt.Vec4fArray)}  # fmt: skip
    if width not in kinds or not np.issubdtype(data.dtype, np.floating):
        return None
    kind, array = kinds[width]
    return kind, array.FromNumpy(_floats(data))
