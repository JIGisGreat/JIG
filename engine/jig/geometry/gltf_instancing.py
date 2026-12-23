"""A mesh's many placings as one glTF node with `EXT_mesh_gpu_instancing`, for the 3D Viewer
(docs/editors/3d-viewer.md#what-it-shows), which draws them as one instanced mesh: written as a
node each, a million instances took 5 s, most of it their JSON. Only what the extension can hold
goes together: a mesh of faces alone (three.js instances no lines or points), placed with no
shear, its placings that share a name; the rest are nodes of their own (`gltf_write.py`)."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from .model import Instances

EXTENSION = "EXT_mesh_gpu_instancing"


def _quaternions(r: np.ndarray) -> np.ndarray:
    """Rotation matrices (n, 3, 3) as quaternions (x, y, z, w), each worked out from its
    largest term, so none divides by a small one."""
    m = {(i, j): r[:, i, j] for i in range(3) for j in range(3)}
    terms = np.stack([m[0, 0], m[1, 1], m[2, 2], m[0, 0] + m[1, 1] + m[2, 2]])
    best = np.argmax(terms, axis=0)
    out = np.zeros((len(r), 4))
    xy, xz, yz = m[0, 1] + m[1, 0], m[0, 2] + m[2, 0], m[1, 2] + m[2, 1]
    zy, xz_, yx = m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]
    cases = (
        (1 + m[0, 0] - m[1, 1] - m[2, 2], lambda s: (s / 4, xy / s, xz / s, zy / s)),
        (1 - m[0, 0] + m[1, 1] - m[2, 2], lambda s: (xy / s, s / 4, yz / s, xz_ / s)),
        (1 - m[0, 0] - m[1, 1] + m[2, 2], lambda s: (xz / s, yz / s, s / 4, yx / s)),
        (1 + m[0, 0] + m[1, 1] + m[2, 2], lambda s: (zy / s, xz_ / s, yx / s, s / 4)),
    )
    for k, (big, terms_of) in enumerate(cases):
        s = np.sqrt(np.maximum(big, 1e-30)) * 2
        out[best == k] = np.stack(terms_of(s), axis=1)[best == k]
    out[out[:, 3] < 0] *= -1
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def _matrices(q: np.ndarray) -> np.ndarray:
    x, y, z, w = q.T
    return np.stack(
        [
            np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
            np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
            np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1),
        ],
        1,
    )


def trs(matrices: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Transforms (n, 4, 4) as translations, rotations (quaternions) and scales, and whether
    each is exactly one: not sheared, nor flattened to nothing along an axis."""
    m = matrices.astype(np.float64)
    basis = m[:, :3, :3]
    scale = np.sqrt(np.einsum("nij,nij->nj", basis, basis))
    columns = basis.transpose(0, 2, 1)
    flipped = np.einsum("ij,ij->i", columns[:, 0], np.cross(columns[:, 1], columns[:, 2])) < 0
    scale[flipped, 0] *= -1
    with np.errstate(divide="ignore", invalid="ignore"):
        rotation = basis / scale[:, None, :]
        q = _quaternions(np.nan_to_num(rotation))
        made = _matrices(q) * scale[:, None, :]
    error = np.abs(made - basis).reshape(len(m), -1).max(axis=1, initial=0.0)
    size = np.abs(basis).reshape(len(m), -1).max(axis=1, initial=0.0)
    affine = np.isclose(m[:, 3], [0, 0, 0, 1]).all(axis=1)
    ok = (error <= 1e-5 * np.maximum(size, 1)) & (np.abs(scale) > 1e-12).all(axis=1) & affine
    return m[:, :3, 3], q, scale, ok


def node(
    name: str,
    mesh: int,
    placings: tuple[np.ndarray, np.ndarray, np.ndarray],
    accessor: Callable[[np.ndarray], int],
) -> dict:
    """One node placing a mesh at each of `placings`, their translations, rotations and scales
    (`trs`); a rotation or scale that changes nothing is left out, as the extension allows."""
    t, q, s = placings
    attributes = {"TRANSLATION": accessor(t.astype(np.float32))}
    if not np.allclose(q, [0, 0, 0, 1]):
        attributes["ROTATION"] = accessor(q.astype(np.float32))
    if not np.allclose(s, 1):
        attributes["SCALE"] = accessor(s.astype(np.float32))
    found: dict = {"mesh": mesh, "extensions": {EXTENSION: {"attributes": attributes}}}
    return {"name": name, **found} if name else found


def together(keys: np.ndarray, allowed: np.ndarray) -> tuple[np.ndarray, list[np.ndarray]]:
    """The placings that go one node each, and the groups that go together: those `allowed`
    that share a key, two or more, each group's in their order; the groups in the order of their
    first, where the group's node goes among the others."""
    picked = np.flatnonzero(allowed)
    alone = ~allowed
    alone[picked] = len(picked) < 2
    groups: list[np.ndarray] = []
    if len(picked) > 1:
        _, which, counts = np.unique(keys[picked], return_inverse=True, return_counts=True)
        which = which.ravel()
        many = counts[which] > 1
        alone[picked[~many]] = True
        kept, by = picked[many], which[many]
        order = np.argsort(by, kind="stable")
        bounds = np.flatnonzero(np.diff(by[order])) + 1
        if len(kept):
            groups = sorted(np.split(kept[order], bounds), key=lambda g: int(g[0]))
    return alone, groups


def choose(
    n: Instances,
    matrices: np.ndarray,
    found: list[int | None],
    nested: list[bool],
    names: list[str],
    instanced: set[int] | None,
) -> tuple[np.ndarray, list[np.ndarray], tuple[np.ndarray, ...]]:
    """Which of a list's placings are nodes of their own, and which go one node a group: given
    the `instanced` meshes (of faces alone), each one's placings with nothing nested in it,
    unsheared, with one name. And the placings that could, with their `trs`."""
    none = (np.zeros(0, np.int64),) * 4
    if instanced is None or not len(n):
        return np.ones(len(n), bool), [], none
    able = np.array(
        [f is not None and f in instanced and not d for f, d in zip(found, nested, strict=True)]
    )
    allowed = able[n.reference_index]
    if not allowed.any():
        return np.ones(len(n), bool), [], none
    picked = np.flatnonzero(allowed)
    t, q, s, ok = trs(matrices[picked])
    allowed[picked] = ok
    keys = n.reference_index.astype(np.int64)
    if any(names):
        lookup: dict[str, int] = {}
        named = np.array([lookup.setdefault(x, len(lookup)) for x in names], np.int64)
        keys = keys * len(lookup) + named
    alone, groups = together(keys, allowed)
    return alone, groups, (picked, t, q, s)
