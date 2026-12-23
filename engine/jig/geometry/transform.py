"""Geometry moved, turned and scaled, as Blender's Transform Geometry, Set Position and its
instance nodes move it (docs/nodes/geometry/making-geometry.md#transforms). A rotation is Euler XYZ
in degrees, as Blender shows one: X's turn first, then Y's, then Z's, each about the world's axis.
Nothing is changed in place, as a geometry read from the cache is read-only."""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from .model import Attribute, Geometry
from .normals import unit


def _about(axis: int, angle: float) -> np.ndarray:
    c, s = np.cos(angle), np.sin(angle)
    a, b = (axis + 1) % 3, (axis + 2) % 3  # Y's from Z to X, as a right hand turns
    m = np.eye(3)
    m[a, a], m[a, b], m[b, a], m[b, b] = c, -s, s, c
    return m


def euler(degrees: np.ndarray) -> np.ndarray:
    """An Euler XYZ rotation in degrees as a 3×3 matrix."""
    x, y, z = np.radians(degrees)
    return _about(2, z) @ _about(1, y) @ _about(0, x)


def matrix(translation: np.ndarray, rotation: np.ndarray, scale: np.ndarray) -> np.ndarray:
    """Scaled, then turned, then moved, as Blender's Transform Geometry: a 4×4 matrix."""
    m = np.eye(4)
    m[:3, :3] = euler(rotation) * scale
    m[:3, 3] = translation
    return m


# What placing a mesh moves, beside its points: its normals and tangents.
MOVED = ("position", "custom_normal", "tangent")


def moved(attrs: dict[str, Attribute], placed: np.ndarray) -> dict[str, np.ndarray]:
    """A mesh's points, normals and tangents placed by each of `placed` (k, 4, 4), one copy
    after another: normals turned as Blender turns custom normals (by the inverse transpose,
    kept a unit long), a tangent's sign turned over by a mirror."""
    linear, out = placed[:, :3, :3], {}
    for name in MOVED:
        a = attrs.get(name)
        if a is None or a.data.ndim != 2:
            continue
        d = a.data.astype(np.float64)
        if name == "position" and d.shape[1] == 3:
            v = np.einsum("kij,nj->kni", linear, d) + placed[:, None, :3, 3]
        elif name == "custom_normal" and d.shape[1] == 3:
            v = unit(np.einsum("nj,kji->kni", d, np.linalg.pinv(linear)))
        elif name == "tangent" and d.shape[1] == 4:
            turned = unit(np.einsum("kij,nj->kni", linear, d[:, :3]))
            sign = d[None, :, 3] * np.sign(np.linalg.det(linear))[:, None]
            v = np.concatenate([turned, sign[..., None]], axis=2)
        else:
            continue
        out[name] = v.reshape(-1, d.shape[1])
    return out


def moved_attributes(attrs: dict[str, Attribute], m: np.ndarray) -> dict[str, Attribute]:
    """A mesh's attributes moved by `m`."""
    found = moved(attrs, m[None])
    return {n: Attribute(a.domain, found[n]) if n in found else a for n, a in attrs.items()}


def transformed(g: Geometry, m: np.ndarray) -> Geometry:
    """Transform Geometry: the mesh's points moved by `m`, and each instance placed by it."""
    mesh, instances = g.mesh, g.instances
    if mesh is not None:
        mesh = replace(mesh, attributes=moved_attributes(mesh.attributes, m))
    if instances is not None:
        instances = replace(instances, transforms=m @ instances.transforms)
    return replace(g, mesh=mesh, instances=instances)


def set_position(g: Geometry, position: np.ndarray | None, offset: np.ndarray) -> Geometry:
    """Set Position: every point, and every instance, at `position` (where it is, when None),
    and moved by `offset`."""
    mesh = g.mesh
    if mesh is not None:
        p = mesh.positions if position is None else np.broadcast_to(position, mesh.positions.shape)
        attrs = {**mesh.attributes, "position": Attribute("point", p + offset)}
        mesh = replace(mesh, attributes=attrs)
    instances = g.instances
    if instances is not None:
        t = np.array(instances.transforms, np.float64)
        if position is not None:
            t[:, :3, 3] = position
        t[:, :3, 3] += offset
        instances = replace(instances, transforms=t)
    return replace(g, mesh=mesh, instances=instances)


def _with(g: Geometry, transforms: np.ndarray) -> Geometry:
    assert g.instances is not None
    return replace(g, instances=replace(g.instances, transforms=transforms))


def _each(value: np.ndarray | bool, n: int, *shape: int) -> np.ndarray:
    """One value for every instance, or each one's own, as (n, *shape)."""
    return np.broadcast_to(np.asarray(value), (n, *shape))


def _picked(old: np.ndarray, new: np.ndarray, selection: np.ndarray | None) -> np.ndarray:
    """`new` where `selection` is (everywhere for None), `old` elsewhere."""
    return new if selection is None else np.where(selection[:, None, None], new, old)


def eulers(degrees: np.ndarray) -> np.ndarray:
    """Euler XYZ rotations in degrees (n, 3), as (n, 3, 3) matrices, as `euler` makes one."""
    r = np.radians(np.asarray(degrees, np.float64))
    turned = np.tile(np.eye(3), (len(r), 1, 1))
    for axis in (0, 1, 2):
        c, s = np.cos(r[:, axis]), np.sin(r[:, axis])
        a, b = (axis + 1) % 3, (axis + 2) % 3
        m = np.tile(np.eye(3), (len(r), 1, 1))
        m[:, a, a], m[:, a, b], m[:, b, a], m[:, b, b] = c, -s, s, c
        turned = m @ turned
    return turned


def _product(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Quaternions (w, x, y, z) multiplied, `a` after `b`."""
    w = a[:, :1] * b[:, :1] - np.sum(a[:, 1:] * b[:, 1:], axis=1, keepdims=True)
    v = a[:, :1] * b[:, 1:] + b[:, :1] * a[:, 1:] + np.cross(a[:, 1:], b[:, 1:])
    return np.hstack([w, v])


def _rotations(q: np.ndarray) -> np.ndarray:
    w, x, y, z = q.T
    return np.stack(
        [
            np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], 1),
            np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], 1),
            np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], 1),
        ],
        1,
    )


def _eulers_of(m: np.ndarray) -> np.ndarray:
    """(n, 3, 3) rotations as Euler XYZ in degrees, of Blender's two the one turning least."""
    cy = np.hypot(m[:, 0, 0], m[:, 1, 0])
    upright = cy > 16 * np.finfo(np.float32).eps
    x = np.where(upright, np.arctan2(m[:, 2, 1], m[:, 2, 2]), np.arctan2(-m[:, 1, 2], m[:, 1, 1]))
    z = np.where(upright, np.arctan2(m[:, 1, 0], m[:, 0, 0]), 0.0)
    first = np.stack([x, np.arctan2(-m[:, 2, 0], cy), z], 1)
    second = np.stack(
        [
            np.arctan2(-m[:, 2, 1], -m[:, 2, 2]),
            np.arctan2(-m[:, 2, 0], -cy),
            np.arctan2(-m[:, 1, 0], -m[:, 0, 0]),
        ],
        1,
    )
    better = upright & (np.abs(first).sum(1) > np.abs(second).sum(1))
    return np.degrees(np.where(better[:, None], second, first))


def toward(normals: np.ndarray) -> np.ndarray:
    """Euler XYZ rotations in degrees that turn Z to each of `normals` (of length 1), Y kept up
    as Blender's Distribute Points on Faces turns its points (its `vec_to_quat`): the shortest
    turn, then one about the normal by its X and Y."""
    t = np.asarray(normals, np.float64).reshape(-1, 3)
    flat = np.abs(t[:, 0]) + np.abs(t[:, 1]) < 1e-4
    axis = np.stack([-t[:, 1], np.where(flat, 1.0, t[:, 0]), np.zeros(len(t))], 1)
    axis = unit(axis)
    half = np.arccos(np.clip(t[:, 2], -1, 1))[:, None] / 2
    q = np.hstack([np.cos(half), axis * np.sin(half)])
    z = _rotations(q)[:, :, 2]  # where Z goes
    roll = (np.arctan2(z[:, 0], z[:, 1]) / 2)[:, None]
    q = _product(np.hstack([np.cos(roll), t * np.sin(roll)]), q)
    return _eulers_of(_rotations(q))


def matrices(rotation: np.ndarray, scale: np.ndarray) -> np.ndarray:
    """Each of (n, 3) rotations and scales as a 4×4 matrix, scaled then turned, as `matrix`."""
    m = np.tile(np.eye(4), (len(rotation), 1, 1))
    m[:, :3, :3] = eulers(rotation) * np.asarray(scale, np.float64)[:, None, :]
    return m


def translate_instances(
    g: Geometry, translation: np.ndarray, local: np.ndarray | bool, selection=None
) -> Geometry:
    """Translate Instances: each moved by `translation`, along its own axes when `local`;
    each value one for all or each instance's own, and only those `selection` picks."""
    if g.instances is None:
        return g
    old = np.asarray(g.instances.transforms, np.float64)
    n = len(old)
    d = _each(translation, n, 3).astype(np.float64)
    along = np.einsum("nij,nj->ni", old[:, :3, :3], d)
    t = old.copy()
    t[:, :3, 3] += np.where(_each(local, n)[:, None], along, d)
    return _with(g, _picked(old, t, selection))


def _axis_angle(axes: np.ndarray, angle: np.ndarray) -> np.ndarray:
    """Each of `axes` turned about by its `angle`, as matrices (Rodrigues'); none for no axis."""
    k = unit(axes)
    x, y, z = k[:, 0], k[:, 1], k[:, 2]
    zero = np.zeros_like(x)
    cross = np.stack([zero, -z, y, z, zero, -x, -y, x, zero], 1).reshape(-1, 3, 3)
    c, s = np.cos(angle)[:, None, None], np.sin(angle)[:, None, None]
    return np.eye(3) + s * cross + (1 - c) * (cross @ cross)


def rotate_instances(
    g: Geometry, rotation: np.ndarray, pivot: np.ndarray, local: np.ndarray | bool, selection=None
) -> Geometry:
    """Rotate Instances: each turned by `rotation` about `pivot`; when `local`, about its own
    axes and its own pivot, as Blender's. Each value one for all or each instance's own."""
    if g.instances is None:
        return g
    t = np.array(g.instances.transforms, np.float64)
    n = len(t)
    rot, about = _each(rotation, n, 3), _each(pivot, n, 3).astype(np.float64)
    x, y, z = np.radians(rot).T
    own = _axis_angle(t[:, :3, 2], z) @ _axis_angle(t[:, :3, 1], y) @ _axis_angle(t[:, :3, 0], x)
    loc = _each(local, n)
    turn = np.where(loc[:, None, None], own, eulers(rot))
    about = np.where(
        loc[:, None], np.einsum("nij,nj->ni", t[:, :3, :3], about) + t[:, :3, 3], about
    )
    a = np.tile(np.eye(4), (n, 1, 1))
    a[:, :3, :3] = turn
    a[:, :3, 3] = about - np.einsum("nij,nj->ni", turn, about)
    return _with(g, _picked(t, a @ t, selection))


def scale_instances(
    g: Geometry, scale: np.ndarray, centre: np.ndarray, local: np.ndarray | bool, selection=None
) -> Geometry:
    """Scale Instances: each scaled by `scale` about `centre`, along its own axes and about
    its own centre when `local`. Each value one for all or each instance's own."""
    if g.instances is None:
        return g
    t = np.array(g.instances.transforms, np.float64)
    n = len(t)
    s, c = _each(scale, n, 3).astype(np.float64), _each(centre, n, 3).astype(np.float64)
    b = np.tile(np.eye(4), (n, 1, 1))
    b[:, [0, 1, 2], [0, 1, 2]] = s
    b[:, :3, 3] = c - s * c
    made = np.where(_each(local, n)[:, None, None], t @ b, b @ t)
    return _with(g, _picked(t, made, selection))
