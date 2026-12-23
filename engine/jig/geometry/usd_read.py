"""USD read (docs/nodes/geometry/files.md#usd), by Pixar's `usd-core`: a stage opened and composed,
its sublayers, references, payloads and variants as USD resolves them, at its start time.

- **Each Mesh** is a part, an instance of its mesh placed where the stage puts it and named as
  Blender names its object: by the Xform it's the only child of, or by itself. Meshes of one
  instanced prototype are one mesh, so a prim made instanceable is kept once.
- **Points** are loose points (their `widths` halved as `radius`), and **BasisCurves** loose edges
  along each curve, as glTF's points and lines are read.
- **A PointInstancer** is a part whose instances are its prototypes, each a geometry of its own.
- **Primvars** are attributes on the domain their interpolation names: `st` is `UVMap`,
  `displayColor` with `displayOpacity` is `Colour`, and the rest keep their names; `normals` is
  `custom_normal`. A left-handed mesh's faces are turned over.
- **Materials** bound to a mesh, and to its faces by GeomSubsets, are its slots, MaterialX's
  networks as their documents and UsdPreviewSurface's as glTF PBR's (`usd_shade_read.py`).
- **Space:** a Y up stage is turned Z up, and metres per unit made metres, as Blender's importer
  does with Apply Unit Conversion Scale.

Invisible prims and guides aren't read, as Blender's importer leaves them by default; shapes
(Cube, Sphere and the rest), skeletons and animation aren't read yet. pxr has no stubs, so its
modules are `Any` here."""

from __future__ import annotations

import importlib
import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from . import axes
from .model import Attribute, Geometry, Instances, Mesh, Unreadable, edges_of, unique_edges
from .usd_shade_read import Materials

log = logging.getLogger("jig.geometry")

# Each layer the stage used, refused by raising (a run's or an agent's reach).
Allowed = Callable[[Path], None]

# A primvar's interpolation, as the domain it's on.
_DOMAINS = {"constant": "constant", "uniform": "face", "vertex": "point", "varying": "point",
            "faceVarying": "corner"}  # fmt: skip


def _pxr(name: str) -> Any:
    return importlib.import_module(f"pxr.{name}")


# Each of USD's errors in a RuntimeError's text: where in USD's code it was raised, then its words.
_ERRORS = re.compile(
    r"Error in '[^']*' at line \d+ in file [^\n]*? : '(.*?)'\s*(?=\n\s*Error in|$)", re.S
)
_INTERNAL = re.compile(r"pxrInternal_\w+?__pxrReserved__::|Sdf_\w+::")
_AT = re.compile(r"^.*?:(\d+):(\d+): ")


def _why(e: Exception) -> str:
    """A USD error's own words, without where in USD's code it was raised: the first of them,
    which says what's wrong (a parse error's line and column), not the "Failed to open layer"
    that follows it."""
    text = str(e).strip()
    found = _ERRORS.findall(text)
    if found:
        said = _INTERNAL.sub("", found[0].strip().splitlines()[0])
        return _AT.sub(lambda m: f"line {m[1]}, column {m[2]}: ", said, count=1)
    quoted = text.rsplit(" : ", 1)[-1].strip().strip("'").strip()
    return quoted.splitlines()[0] if quoted else "it isn't USD"


_ASSET = re.compile(r"@([^@]*)@")


# The composition errors that mean a layer or asset couldn't be used (a sublayer, a reference or a
# payload whose file is missing, unreadable or isn't USD); the rest (a reference's prim that isn't
# there, a bad target) leave the rest of the stage fine.
_REFUSED = ("ErrorInvalidAssetPath", "ErrorInvalidSublayerPath")


def _composed(stage: Any, path: Path) -> None:
    """Refuse a stage that couldn't use a layer it names (a sublayer, a reference or a payload
    that's missing or isn't USD), rather than read it as what's left: USD only warns. Other
    composition errors (a reference to a prim that isn't there) are logged and the rest loads."""
    errors = list(stage.GetCompositionErrors())
    for e in errors:
        if type(e).__name__ not in _REFUSED:
            log.warning("%s: USD composition: %s", path.name, e)
    for e in errors:
        if type(e).__name__ in _REFUSED:
            named = _ASSET.findall(str(e))
            if named:
                raise Unreadable(
                    "{name} uses {asset}, which can't be opened as USD",
                    name=path.name,
                    asset=named[0],
                )
            raise Unreadable("{name} uses a layer that can't be opened as USD", name=path.name)


def _matrix(m: Any) -> np.ndarray:
    """A USD matrix, which moves row vectors, as JIG's, which move columns."""
    return np.array(m, np.float64).reshape(4, 4).T


def read(path: Path, allowed: Allowed) -> Geometry:
    """A USD file (`.usd`, `.usda`, `.usdc`, `.usdz`) as a geometry, each layer it used
    given to `allowed` before anything it read is returned."""
    Usd, UsdGeom = _pxr("Usd"), _pxr("UsdGeom")
    try:
        stage = Usd.Stage.Open(str(path), Usd.Stage.LoadAll)
    except RuntimeError as e:
        raise Unreadable("{name} can't be read as USD: {why}", name=path.name, why=_why(e)) from e
    _composed(stage, path)
    try:
        made = _Reader(stage, Usd, UsdGeom, allowed).root()
    except RuntimeError as e:
        raise Unreadable("{name} can't be read as USD: {why}", name=path.name, why=_why(e)) from e
    for layer in stage.GetUsedLayers():
        if layer.realPath:
            allowed(Path(layer.realPath.split("[", 1)[0]))
    made.name = path.stem
    return made


class _Reader:
    def __init__(self, stage: Any, Usd: Any, UsdGeom: Any, allowed: Allowed) -> None:
        self.stage, self.Usd, self.UsdGeom = stage, Usd, UsdGeom
        self.time = (
            Usd.TimeCode(stage.GetStartTimeCode())
            if stage.HasAuthoredTimeCodeRange()
            else Usd.TimeCode.EarliestTime()
        )
        self.xforms = UsdGeom.XformCache(self.time)
        self.materials = Materials(self.time, allowed)
        self.meshes: dict[str, Geometry] = {}
        self.prototypes: dict[str, Geometry] = {}
        self.pending: list[tuple[Any, Geometry]] = []

    def root(self) -> Geometry:
        UsdGeom = self.UsdGeom
        space = np.eye(4) * UsdGeom.GetStageMetersPerUnit(self.stage)
        space[3, 3] = 1.0
        if UsdGeom.GetStageUpAxis(self.stage) == UsdGeom.Tokens.y:
            space = axes.TO_Z @ space
        made = Geometry(instances=self.parts(self.stage.GetPseudoRoot(), space))
        made.images = self.materials.images
        # Each PointInstancer's prototypes, filled in as they're found: a list, not recursion.
        while self.pending:
            prim, into = self.pending.pop()
            into.instances = self.parts(prim, np.eye(4), within=prim)
        return made

    def parts(self, top: Any, space: np.ndarray, within: Any = None) -> Instances:
        """The parts under `top`, placed in `space`: relative to `within` (a prototype's root,
        whose own transform its instancer gives) or the world."""
        Usd, UsdGeom = self.Usd, self.UsdGeom
        refs: list[Geometry] = []
        index: dict[int, int] = {}
        uses: list[int] = []
        placed: list[np.ndarray] = []
        names: list[str] = []
        walk = iter(Usd.PrimRange(top, Usd.TraverseInstanceProxies()))
        for prim in walk:
            if prim.IsA(UsdGeom.Imageable):
                seen = UsdGeom.Imageable(prim)
                if (
                    seen.ComputeVisibility(self.time) == UsdGeom.Tokens.invisible
                    or seen.ComputePurpose() == UsdGeom.Tokens.guide
                ):
                    walk.PruneChildren()
                    continue
            made = self.part(prim)
            if made is None:
                continue
            if prim.IsA(UsdGeom.PointInstancer):
                walk.PruneChildren()
            if within is None:
                where = self.xforms.GetLocalToWorldTransform(prim)
            else:
                where = self.xforms.ComputeRelativeTransform(prim, within)[0]
            if id(made) not in index:
                index[id(made)] = len(refs)
                refs.append(made)
            uses.append(index[id(made)])
            placed.append(space @ _matrix(where))
            names.append(_name(prim, Usd, UsdGeom))
        return Instances(
            references=refs,
            reference_index=np.array(uses, np.int32),
            transforms=np.array(placed, np.float32).reshape(-1, 4, 4),
            names=names,
        )

    def part(self, prim: Any) -> Geometry | None:
        """The geometry a prim is, kept once for a prototype's; None for one that isn't."""
        UsdGeom = self.UsdGeom
        if prim.IsA(UsdGeom.PointInstancer):
            return self.instancer(UsdGeom.PointInstancer(prim))
        if not prim.IsA(UsdGeom.PointBased):
            return None
        key = str((prim.GetPrimInPrototype() if prim.IsInstanceProxy() else prim).GetPath())
        if key not in self.meshes:
            mesh = self.point_based(prim)
            if mesh is None:
                return None
            self.meshes[key] = Geometry(mesh=mesh, name=prim.GetName())
        return self.meshes[key]

    def instancer(self, pi: Any) -> Geometry | None:
        targets = pi.GetPrototypesRel().GetForwardedTargets()
        protos = [self.stage.GetPrimAtPath(t) for t in targets]
        indices = np.asarray(pi.GetProtoIndicesAttr().Get(self.time) or [], np.int32)
        if not protos or not len(indices):
            return None
        xs = pi.ComputeInstanceTransformsAtTime(
            self.time, self.time, pi.IncludeProtoXform, pi.IgnoreMask
        )
        transforms = np.array(xs, np.float64).reshape(-1, 4, 4).transpose(0, 2, 1)
        keep = np.asarray(pi.ComputeMaskAtTime(self.time) or [True] * len(indices), bool)
        keep &= (indices >= 0) & (indices < len(protos))
        if len(transforms) != len(indices):
            return None
        refs: list[Geometry] = []
        for p in protos:
            key = str(p.GetPath())
            if key not in self.prototypes:
                self.prototypes[key] = Geometry(name=p.GetName())
                if p.IsValid():
                    self.pending.append((p, self.prototypes[key]))
            refs.append(self.prototypes[key])
        indices = indices[keep]
        return Geometry(
            instances=Instances(
                references=refs,
                reference_index=indices,
                transforms=transforms[keep].astype(np.float32),
                names=[refs[i].name for i in indices],
            ),
            name=pi.GetPrim().GetName(),
        )

    def point_based(self, prim: Any) -> Mesh | None:
        UsdGeom = self.UsdGeom
        shape = UsdGeom.PointBased(prim)
        points = np.asarray(shape.GetPointsAttr().Get(self.time) or [], np.float32).reshape(-1, 3)
        n = len(points)
        if prim.IsA(UsdGeom.Mesh):
            m = _faces(UsdGeom.Mesh(prim), self.time, n, UsdGeom)
            if m is not None:
                slots, index = self.materials.slots(prim, m[0].size("face"))
                m[0].materials = slots
                if index is not None and len(slots) > 1:
                    m[0].attributes["material_index"] = Attribute("face", index)
        elif prim.IsA(UsdGeom.BasisCurves):
            m = _curves(UsdGeom.BasisCurves(prim), self.time, n, UsdGeom)
        elif prim.IsA(UsdGeom.Points):
            m = Mesh(), None
            widths = np.asarray(UsdGeom.Points(prim).GetWidthsAttr().Get(self.time) or [])
            if len(widths) == n:
                m[0].attributes["radius"] = Attribute("point", widths.astype(np.float32) / 2)
        else:
            return None
        if m is None:
            return None
        mesh, turned = m
        mesh.attributes["position"] = Attribute("point", points)
        _primvars(prim, mesh, self.time, turned, UsdGeom)
        return mesh


def _name(prim: Any, Usd: Any, UsdGeom: Any) -> str:
    """A part's name, as Blender names the object: its only parent Xform's, or its own."""
    parent = prim.GetParent()
    if (
        prim.IsA(UsdGeom.Gprim)
        and parent.IsA(UsdGeom.Xform)
        and len(parent.GetFilteredChildren(Usd.TraverseInstanceProxies())) == 1
        and parent.GetParent().IsValid()
        and not parent.GetParent().IsPseudoRoot()
    ):
        return parent.GetName()
    return prim.GetName()


def _faces(mesh: Any, time: Any, n: int, UsdGeom: Any) -> tuple[Mesh, np.ndarray | None] | None:
    """A Mesh's faces, and the order its corners were turned into if it's left-handed."""
    sizes = np.asarray(mesh.GetFaceVertexCountsAttr().Get(time) or [], np.int64)
    corners = np.asarray(mesh.GetFaceVertexIndicesAttr().Get(time) or [], np.int64)
    if sizes.sum() != len(corners) or (sizes < 0).any() or ((corners < 0) | (corners >= n)).any():
        return None
    offsets = np.zeros(len(sizes) + 1, np.int64)
    np.cumsum(sizes, out=offsets[1:])
    m = Mesh(
        face_offsets=offsets.astype(np.int32),
        corner_verts=corners.astype(np.int32),
    )
    turned = None
    if mesh.GetOrientationAttr().Get(time) == UsdGeom.Tokens.leftHanded:
        turned = _turned(offsets)
        m.corner_verts = m.corner_verts[turned]
    m.edges = edges_of(m.face_offsets, m.corner_verts)
    return m, turned


def _turned(offsets: np.ndarray) -> np.ndarray:
    """The corners of each face in the other order."""
    sizes = np.diff(offsets)
    face = np.repeat(np.arange(len(sizes)), sizes)
    k = np.arange(offsets[-1]) - offsets[face]
    return offsets[face] + sizes[face] - 1 - k


def _curves(curves: Any, time: Any, n: int, UsdGeom: Any) -> tuple[Mesh, None] | None:
    sizes = np.asarray(curves.GetCurveVertexCountsAttr().Get(time) or [], np.int64)
    if sizes.sum() != n or (sizes < 0).any():
        return None
    starts = np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int64)
    pairs = [np.stack([np.arange(s, s + k - 1), np.arange(s + 1, s + k)], axis=1)
             for s, k in zip(starts, sizes, strict=True) if k > 1]  # fmt: skip
    if curves.GetWrapAttr().Get(time) == UsdGeom.Tokens.periodic:
        pairs += [np.array([[s + k - 1, s]]) for s, k in zip(starts, sizes, strict=True) if k > 2]
    edges = unique_edges(np.concatenate(pairs)) if pairs else np.zeros((0, 2), np.int32)
    return Mesh(edges=edges), None


def _primvars(prim: Any, m: Mesh, time: Any, turned: np.ndarray | None, UsdGeom: Any) -> None:
    """A prim's primvars and normals as the mesh's attributes, on their domains: a constant
    one on every point, `displayColor` and `displayOpacity` joined as `Colour`."""
    found: dict[str, tuple[str, Any]] = {}
    for pv in UsdGeom.PrimvarsAPI(prim).GetPrimvarsWithValues():
        domain = _DOMAINS.get(str(pv.GetInterpolation()))
        values = pv.ComputeFlattened(time)
        if domain is not None and values is not None:
            found[str(pv.GetPrimvarName())] = (domain, values)
    shape = UsdGeom.PointBased(prim)
    if "normals" not in found and (normals := shape.GetNormalsAttr().Get(time)) is not None:
        found["normals"] = (_DOMAINS.get(str(shape.GetNormalsInterpolation()), "point"), normals)
    kept: dict[str, Attribute] = {}
    for name, (domain, values) in found.items():
        data = _numbers(values)
        if not data.size:
            continue
        if domain == "constant":
            domain, data = "point", np.repeat(data[:1], m.size("point"), axis=0)
        if len(data) != m.size(domain):
            continue
        if domain == "corner" and turned is not None:
            data = data[turned]
        kept[name] = Attribute(domain, data)
    rgb, alpha = kept.get("displayColor"), kept.get("displayOpacity")
    if rgb is not None and rgb.data.ndim == 2 and rgb.data.shape[1] == 3:
        a = np.ones((len(rgb.data), 1), np.float32)
        if alpha is not None and alpha.domain == rgb.domain and alpha.data.ndim == 1:
            a = alpha.data.reshape(-1, 1).astype(np.float32)
            del kept["displayOpacity"]
        del kept["displayColor"]
        kept["Colour"] = Attribute(rgb.domain, np.concatenate([rgb.data.astype(np.float32), a], 1))
    for name, a in kept.items():
        named = {"st": "UVMap", "normals": "custom_normal"}.get(name, name)
        if named != "position":
            m.attributes.setdefault(named, a)


def _numbers(values: Any) -> np.ndarray:
    """A primvar's values as an array of numbers, or an empty one for what isn't: text,
    matrices, or more than four to a row."""
    try:
        data = np.asarray(values)
    except (TypeError, ValueError):
        return np.zeros(0)
    if data.dtype == np.bool_:
        return data
    if np.issubdtype(data.dtype, np.integer):
        data = data.astype(np.int32)
    elif np.issubdtype(data.dtype, np.floating):
        data = data.astype(np.float32)
    else:
        return np.zeros(0)
    if data.ndim > 2 or (data.ndim == 2 and data.shape[1] > 4):
        return np.zeros(0)
    return data
