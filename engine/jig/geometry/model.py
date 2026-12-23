"""The `geometry` value (docs/nodes/geometry/the-value.md), as Blender's: a mesh and instances, in
NumPy. A mesh is points, edges, faces and corners, each a domain with attributes by name (the
points' `position` among them); a face is its corners, from `face_offsets`, and each corner names
its point, `corner_verts`, as Blender's mesh keeps them. Instances place other geometries, each
with a 4×4 transform and a name, so a file's parts stay apart in one geometry and a mesh used
twice is kept once. Space is Blender's, Z up; the glTF and OBJ readers turn Y up into it, and
their writers back.

Materials are MaterialX documents, each a Material's
(docs/nodes/materials.md#materials-on-geometry), kept on the mesh by slot (a face's
`material_index`) as their text, an empty slot empty; each image in one is `image:<id>`, its
picture in the geometry's `images` by that id, so a geometry holds all it needs.
Instances nest as deep as they're made: everything that walks them uses a stack."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..messages import Said

DOMAINS = ("point", "edge", "face", "corner", "instance")
MESH_DOMAINS = DOMAINS[:4]
# What an anonymous attribute's name starts with: what a field output reads, Blender's anonymous
# attributes (docs/graph/fields.md#field-outputs), kept on the geometry but never listed or
# written to a file.
ANONYMOUS = ".anonymous_"


def anonymous(name: str) -> bool:
    return name.startswith(ANONYMOUS)


class Unreadable(Said, ValueError):
    """A 3D file JIG can't read, and why."""


class Unwritable(Said, ValueError):
    """A geometry JIG can't write as a 3D file, and why."""


@dataclass
class Attribute:
    """An attribute's values, one row a domain's element: (n,) or (n, k)."""

    domain: str
    data: np.ndarray


@dataclass
class Image:
    """A texture's picture as its file has it."""

    mime: str
    data: bytes


@dataclass
class Mesh:
    edges: np.ndarray = field(default_factory=lambda: np.zeros((0, 2), np.int32))
    face_offsets: np.ndarray = field(default_factory=lambda: np.zeros(1, np.int32))
    corner_verts: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int32))
    attributes: dict[str, Attribute] = field(default_factory=dict)
    materials: list[str] = field(default_factory=list[str])

    @property
    def positions(self) -> np.ndarray:
        found = self.attributes.get("position")
        return found.data if found is not None else np.zeros((0, 3), np.float32)

    def size(self, domain: str) -> int:
        return {
            "point": len(self.positions),
            "edge": len(self.edges),
            "face": len(self.face_offsets) - 1,
            "corner": len(self.corner_verts),
        }[domain]

    def face_of_corner(self) -> np.ndarray:
        """Each corner's face."""
        sizes = np.diff(self.face_offsets)
        return np.repeat(np.arange(len(sizes), dtype=np.int32), sizes)


@dataclass
class Instances:
    references: list[Geometry] = field(default_factory=list)
    reference_index: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int32))
    transforms: np.ndarray = field(default_factory=lambda: np.zeros((0, 4, 4), np.float32))
    names: list[str] = field(default_factory=list)
    attributes: dict[str, Attribute] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.reference_index)


@dataclass(eq=False)
class Geometry:
    mesh: Mesh | None = None
    instances: Instances | None = None
    name: str = ""
    images: dict[str, Image] = field(default_factory=dict)


def following(face_offsets: np.ndarray) -> np.ndarray:
    """Each corner's next in its face, the last's its first."""
    after = np.arange(1, int(face_offsets[-1]) + 1)
    sizes = np.diff(face_offsets)
    after[face_offsets[1:][sizes > 0] - 1] = face_offsets[:-1][sizes > 0]
    return after


def preceding(face_offsets: np.ndarray) -> np.ndarray:
    """Each corner's one before in its face, the first's its last."""
    after = following(face_offsets)
    before = np.empty_like(after)
    before[after] = np.arange(len(after))
    return before


def triangles(mesh: Mesh) -> tuple[np.ndarray, np.ndarray]:
    """Each face's triangles, a fan from its first corner: each one's face and three corners."""
    starts, sizes = mesh.face_offsets[:-1], np.diff(mesh.face_offsets)
    per = np.maximum(sizes - 2, 0)
    face = np.repeat(np.arange(len(per), dtype=np.int64), per)
    step = np.arange(len(face)) - np.repeat(np.cumsum(per) - per, per) + 1
    first = starts[face].astype(np.int64)
    return face, np.stack([first, first + step, first + step + 1], axis=1)


def edges_of(face_offsets: np.ndarray, corner_verts: np.ndarray) -> np.ndarray:
    """Every face's edges, each once, its points in order of their index."""
    if not len(corner_verts):
        return np.zeros((0, 2), np.int32)
    pairs = np.stack([corner_verts, corner_verts[following(face_offsets)]], axis=1)
    return unique_edges(pairs[pairs[:, 0] != pairs[:, 1]])


def _keys(pairs: np.ndarray) -> np.ndarray:
    """Each edge packed into one number, its points in order, as NumPy finds and matches
    numbers many times faster than rows."""
    a, b = pairs[:, 0].astype(np.int64), pairs[:, 1].astype(np.int64)
    return np.minimum(a, b) << 32 | np.maximum(a, b)


def _sorted_unique(keys: np.ndarray) -> np.ndarray:
    """Numbers each once, in order: sorted, as `np.unique` without its other answers hashes,
    many times slower."""
    keys = np.sort(keys)
    return keys[np.concatenate([[True], keys[1:] != keys[:-1]])] if len(keys) else keys


def unique_edges(pairs: np.ndarray) -> np.ndarray:
    """Edges each once, their points in order."""
    if not len(pairs):
        return np.zeros((0, 2), np.int32)
    keys = _sorted_unique(_keys(pairs))
    return np.stack([keys >> 32, keys & 0xFFFFFFFF], axis=1).astype(np.int32)


def loose_edges(mesh: Mesh) -> np.ndarray:
    """The edges no face has."""
    if not len(mesh.edges):
        return mesh.edges
    cv, fo = mesh.corner_verts, mesh.face_offsets
    if not len(cv):
        return mesh.edges
    # Each face's sides found in the edges by a sorted search, not made edges first.
    sides = np.sort(_keys(np.stack([cv, cv[following(fo)]], axis=1)))
    keys = _keys(mesh.edges)
    at = np.minimum(np.searchsorted(sides, keys), len(sides) - 1)
    return mesh.edges[sides[at] != keys]


def walk(root: Geometry) -> list[Geometry]:
    """The root and every geometry its instances reach, each once, each after all that place
    it: so its own counts are summed before theirs (`counts`)."""
    order: list[Geometry] = []
    seen: set[int] = set()
    stack: list[tuple[Geometry, bool]] = [(root, False)]
    while stack:
        g, done = stack.pop()
        if done:
            order.append(g)
            continue
        if id(g) in seen:
            continue
        seen.add(id(g))
        stack.append((g, True))
        for ref in g.instances.references if g.instances else ():
            if id(ref) not in seen:
                stack.append((ref, False))
    order.reverse()
    return order


def counts(root: Geometry) -> dict[str, int]:
    """Points, edges, faces and corners as Realize Instances would make them, every instance's
    counted, and the root's own instances."""
    order = walk(root)
    totals: dict[int, np.ndarray] = {}
    for g in reversed(order):
        own = np.array([g.mesh.size(d) if g.mesh else 0 for d in MESH_DOMAINS], np.int64)
        if g.instances and len(g.instances):
            uses = np.bincount(g.instances.reference_index, minlength=len(g.instances.references))
            for ref, n in zip(g.instances.references, uses, strict=True):
                own = own + totals[id(ref)] * int(n)
        totals[id(g)] = own
    made = totals[id(root)]
    out = {d + "s": int(n) for d, n in zip(MESH_DOMAINS, made, strict=True)}
    out["instances"] = len(root.instances) if root.instances else 0
    return out


def _box_corners(low: np.ndarray, high: np.ndarray) -> np.ndarray:
    pick = np.array([[i >> 2 & 1, i >> 1 & 1, i & 1] for i in range(8)], bool)
    return np.where(pick, high, low)


def bounds(root: Geometry, radius: bool = False) -> tuple[list[float], list[float]] | None:
    """The box around every point, an instance's the box around its own box placed; None when
    there are none. With `radius`, around each point's sphere, where its points have a
    `radius`."""
    boxes: dict[int, tuple[np.ndarray, np.ndarray] | None] = {}
    for g in reversed(walk(root)):
        found: list[np.ndarray] = []
        if g.mesh is not None and len(g.mesh.positions):
            p = g.mesh.positions
            r = g.mesh.attributes.get("radius")
            if radius and r is not None and r.domain == "point" and r.data.ndim == 1:
                found += [(p - r.data[:, None]).min(axis=0), (p + r.data[:, None]).max(axis=0)]
            else:
                found += [p.min(axis=0), p.max(axis=0)]
        if g.instances and len(g.instances):
            for i, ref in enumerate(g.instances.references):
                box = boxes[id(ref)]
                placed = g.instances.transforms[g.instances.reference_index == i]
                if box is None or not len(placed):
                    continue
                corners = np.c_[_box_corners(*box), np.ones(8)]
                moved = np.einsum("nij,kj->nki", placed, corners)[..., :3].reshape(-1, 3)
                found += [moved.min(axis=0), moved.max(axis=0)]
        boxes[id(g)] = (np.min(found, axis=0), np.max(found, axis=0)) if found else None
    box = boxes[id(root)]
    if box is None:
        return None
    return [float(v) for v in box[0]], [float(v) for v in box[1]]


def kind(data: np.ndarray) -> str:
    """An attribute's type, as Blender names its data types."""
    width = 1 if data.ndim == 1 else data.shape[1]
    if data.dtype == np.bool_:
        return "boolean"
    if data.dtype == np.uint8 and width == 4:
        return "byte_colour"
    if np.issubdtype(data.dtype, np.integer):
        return "integer" if width == 1 else f"integer_{width}d"
    return {1: "float", 2: "vector_2d", 3: "vector", 4: "colour"}.get(width, f"float_{width}")


def attributes(root: Geometry) -> list[dict[str, str]]:
    """Every attribute's name, domain and type, each once, as the spreadsheet lists them."""
    seen: dict[tuple[str, str], str] = {}
    for g in walk(root):
        for owner in (g.mesh, g.instances):
            for name, a in owner.attributes.items() if owner else ():
                if not anonymous(name):
                    seen.setdefault((name, a.domain), kind(a.data))
    return [{"name": n, "domain": d, "type": t} for (n, d), t in seen.items()]
