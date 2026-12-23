"""Where a field is worked out (docs/graph/fields.md#where-its-worked-out): one domain of a
geometry, a mesh's points, edges, faces or face corners, or its instances, as Blender's field
context is. What a field reads from the geometry is read here, once each, moved to the domain
from the one it's in as an attribute is (`geometry/domains.py`)."""

from __future__ import annotations

from functools import cached_property

import numpy as np

from ..geometry import domains
from ..geometry.model import Attribute, Geometry
from ..geometry.normals import normals, unit

# What each MaterialX type is held as.
DTYPES = {"integer": np.dtype(np.int64), "boolean": np.dtype(np.bool_)}


class Context:
    """One domain of one geometry: its mesh's, or its own instances'."""

    def __init__(self, geometry: Geometry, domain: str) -> None:
        self.geometry = geometry
        self.domain = domain
        self.mesh = geometry.mesh if domain != "instance" else None
        self.instances = geometry.instances if domain == "instance" else None
        if self.mesh is not None:
            self.size = self.mesh.size(domain)
        else:
            self.size = len(self.instances) if self.instances is not None else 0

    def _found(self, name: str) -> Attribute | None:
        if self.mesh is not None:
            return self.mesh.attributes.get(name)
        if self.instances is not None:
            return self.instances.attributes.get(name)
        return None

    def _moved(self, a: Attribute) -> np.ndarray:
        assert self.mesh is not None
        return domains.adapted(self.mesh, a.data, a.domain, self.domain)

    @cached_property
    def position(self) -> np.ndarray:
        """Each element's place: a point's, the middle of an edge's or a face's points, an
        instance's origin."""
        if self.instances is not None:
            return np.asarray(self.instances.transforms, np.float64)[:, :3, 3]
        if self.mesh is None:
            return np.zeros((0, 3))
        return self._moved(Attribute("point", self.mesh.positions.astype(np.float64)))

    @cached_property
    def normal(self) -> np.ndarray:
        """Each element's normal, Blender's (or the mesh's own), of unit length; an instance's
        is its Z axis turned as it's placed, and an element without faces' is zero."""
        if self.instances is not None:
            z = np.asarray(self.instances.transforms, np.float64)[:, :3, 2]
            return unit(z)
        m = self.mesh
        if m is None:
            return np.zeros((0, 3))
        found = m.attributes.get("custom_normal") or normals(m)
        if found is None:
            return np.zeros((self.size, 3))
        return unit(self._moved(Attribute(found.domain, found.data.astype(np.float64))))

    @cached_property
    def index(self) -> np.ndarray:
        return np.arange(self.size, dtype=np.int64)

    @cached_property
    def id(self) -> np.ndarray:
        """Each element's `id`, where the geometry has one (points scattered do), else its
        index, as Blender's ID."""
        found = self.attribute("id", "integer")
        return self.index if found is None else found.reshape(-1)

    def texcoord(self, index: int) -> np.ndarray:
        """MaterialX's texture coordinates of the index: the UV map Blender names so (`UVMap`,
        then `UVMap.001`…), 0 where there's none."""
        found = self.attribute(_layer("UVMap", index), "vector2")
        return np.zeros((self.size, 2)) if found is None else found

    def colour(self, index: int) -> np.ndarray:
        """MaterialX's geometry colour of the index (`Colour`, `Colour.001`…), opaque black
        where there's none."""
        found = self.attribute(_layer("Colour", index), "color4")
        if found is None:
            return np.tile([0.0, 0.0, 0.0, 1.0], (self.size, 1))
        return found

    def exists(self, name: str) -> bool:
        return self._found(name) is not None

    def attribute(self, name: str, mx_type: str) -> np.ndarray | None:
        """A named attribute on each element, of `mx_type`, or None where it hasn't one."""
        found = self._found(name)
        if found is None:
            return None
        data = found.data if self.mesh is None else self._moved(found)
        width = 1 if mx_type in ("float", "integer", "boolean") else int(mx_type[-1])
        dtype = DTYPES.get(mx_type, np.dtype(np.float64))
        out = domains.converted(data, dtype, width)
        return out.reshape(len(out), width)


def _layer(base: str, index: int) -> str:
    return base if index <= 0 else f"{base}.{index:03d}"
