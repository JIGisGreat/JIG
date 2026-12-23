"""MaterialX's Worley noise in NumPy, as its GLSL writes it (`mx_worley_noise_float`, `_vec2`,
`_vec3` in `mx_noise.glsl`): a point in each cell, moved from its middle by the cell's noise as
far as Jitter says, and the distance from each element to the nearest (and the second and third
nearest), or with the Solid style the nearest's own cell noise. MaterialX's nodes use the
Euclidean distance (metric 0)."""

from __future__ import annotations

import itertools

import numpy as np

from .noise import A, cell_noise, cell_noise_vec3

FAR = 1e6  # GLSL's start, bigger than any distance a jitter up to 1 gives


def worley(p: A, jitter: A, style: A, width: int = 1) -> A:
    """The `width` nearest distances (or, Solid, the nearest's noise) of a row of 2 or 3
    coordinates an element."""
    dims = p.shape[1]
    cell = np.floor(p)
    local = p - cell
    near = [np.full(p.shape[0], FAR) for _ in range(width)]
    nearest = np.zeros_like(p)
    for offset in itertools.product((-1, 0, 1), repeat=dims):
        o = np.array(offset, np.float64)
        noise = cell_noise_vec3(cell + o)[:, :dims]
        diff = o + ((noise - 0.5) * jitter + 0.5) - local
        d = np.sum(diff * diff, axis=1)
        # GLSL's order: a nearer one moves each kept distance after it down one.
        rest = np.ones(d.shape, np.bool_)
        found = []
        for k in range(width):
            found.append(rest & (d < near[k]))
            rest &= ~found[k]
        nearest = np.where(found[0][:, None], diff, nearest)
        earlier = np.zeros(d.shape, np.bool_)
        moved = []
        for k in range(width):
            moved.append(np.where(earlier, near[k - 1], np.where(found[k], d, near[k])))
            earlier |= found[k]
        near = moved
    distances = np.sqrt(np.stack(near, axis=1))
    solid_at = nearest + p
    solid = cell_noise(solid_at) if width == 1 else cell_noise_vec3(solid_at)[:, :width]
    return np.where(style.reshape(-1, 1) == 1, solid, distances)
