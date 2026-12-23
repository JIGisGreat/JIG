"""MaterialX's noise in NumPy, as its GLSL writes it (`stdlib/genglsl/lib/mx_noise.glsl`, itself
Open Shading Language's): Bob Jenkins' lookup3 hash of a lattice cell (`mx_hash_int`), cell
noise of it, Perlin's gradient noise and the fractal sum of it, element by element, so a field
on geometry gives what a material does at the same points
(docs/graph/fields.md#textures-on-geometry). Each takes an array of a row an element; GLSL's
32-bit unsigned arithmetic is NumPy's `uint32`, which wraps as it does."""

from __future__ import annotations

import numpy as np

A = np.ndarray
U = np.uint32


def _seed(n: int) -> np.uint32:
    return U((0xDEADBEEF + (n << 2) + 13) & 0xFFFFFFFF)


def _rotl(x: A, k: int) -> A:
    return (x << U(k)) | (x >> U(32 - k))


def _mix(a: A, b: A, c: A) -> tuple[A, A, A]:
    """`mx_bjmix`."""
    a = (a - c) ^ _rotl(c, 4)
    c = c + b
    b = (b - a) ^ _rotl(a, 6)
    a = a + c
    c = (c - b) ^ _rotl(b, 8)
    b = b + a
    a = (a - c) ^ _rotl(c, 16)
    c = c + b
    b = (b - a) ^ _rotl(a, 19)
    a = a + c
    c = (c - b) ^ _rotl(b, 4)
    b = b + a
    return a, b, c


def _final(a: A, b: A, c: A) -> A:
    """`mx_bjfinal`: the three mixed into one."""
    c = (c ^ b) - _rotl(b, 14)
    a = (a ^ c) - _rotl(c, 11)
    b = (b ^ a) - _rotl(a, 25)
    c = (c ^ b) - _rotl(b, 16)
    a = (a ^ c) - _rotl(c, 4)
    b = (b ^ a) - _rotl(a, 14)
    return (c ^ b) - _rotl(b, 24)


def lattice(v: A) -> A:
    """GLSL's `uint(int(floor(v)))`: the whole cell a coordinate is in, as its bits."""
    return np.floor(v).astype(np.int64).astype(U)


def hash_int(*xs: A | int) -> A:
    """`mx_hash_int` of one to five cells' coordinates (as `lattice` gives them, or a number)."""
    with np.errstate(over="ignore"):
        parts = np.broadcast_arrays(*(np.asarray(x).astype(U) for x in xs))
        start = _seed(len(parts))
        a, b, c = (np.full(parts[0].shape, start, U) for _ in range(3))
        a = a + parts[0]
        if len(parts) > 1:
            b = b + parts[1]
        if len(parts) > 2:
            c = c + parts[2]
        if len(parts) > 3:
            a, b, c = _mix(a, b, c)
            a = a + parts[3]
        if len(parts) > 4:
            b = b + parts[4]
        return _final(a, b, c)


def to_01(bits: A) -> A:
    """`mx_bits_to_01`: a hash as a number from 0 to 1."""
    return bits.astype(np.float64) / float(0xFFFFFFFF)


def cell_noise(p: A) -> A:
    """`mx_cell_noise_float` of a row of 1 to 4 coordinates an element: (n, 1)."""
    return to_01(hash_int(*(lattice(p[:, k]) for k in range(p.shape[1]))))[:, None]


def cell_noise_vec3(p: A) -> A:
    """`mx_cell_noise_vec3` of 1 to 4 coordinates an element: (n, 3)."""
    cells = [lattice(p[:, k]) for k in range(p.shape[1])]
    with np.errstate(over="ignore"):
        if len(cells) <= 2:
            out = [hash_int(*cells, k) for k in range(3)]
        else:
            start = _seed(len(cells) + 1)
            a, b, c = (start + cells[k] for k in range(3))
            a, b, c = _mix(a, b, c)
            if len(cells) == 3:
                out = [_final(a + U(k), b, c) for k in range(3)]
            else:
                a = a + cells[3]
                out = [_final(a, b + U(k), c) for k in range(3)]
    return np.stack([to_01(o) for o in out], axis=1)


def _fade(t: A) -> A:
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _gradient(h: A, f: list[A]) -> A:
    """`mx_gradient_float`: a corner's hash made one of its directions, dotted with the place."""
    x, y = f[0], f[1]
    if len(f) == 2:
        h = h & U(7)
        low = h < 4
        u, v = np.where(low, x, y), 2.0 * np.where(low, y, x)
    else:
        z = f[2]
        h = h & U(15)
        u = np.where(h < 8, x, y)
        v = np.where(h < 4, y, np.where((h == 12) | (h == 14), x, z))
    return np.where(h & U(1), -u, u) + np.where(h & U(2), -v, v)


# The gradients' scales, so the noise spans about -1 to 1 (`mx_gradient_scale2d`, `3d`).
SCALES = {2: 0.6616, 3: 0.9820}


def perlin(p: A, width: int = 1) -> A:
    """`mx_perlin_noise_float` (`width` 1) or `_vec3` (3) of a row of 2 or 3 coordinates an
    element: each corner of its cell's gradient, blended by the fade of where it is in it."""
    dims = p.shape[1]
    cells = [lattice(p[:, k]) for k in range(dims)]
    frac = [p[:, k] - np.floor(p[:, k]) for k in range(dims)]
    fades = [_fade(f) for f in frac]
    corners: list[A] = []
    for corner in range(1 << dims):
        offsets = [(corner >> k) & 1 for k in range(dims)]
        with np.errstate(over="ignore"):
            h = hash_int(*(c + U(o) for c, o in zip(cells, offsets, strict=True)))
        local = [f - o for f, o in zip(frac, offsets, strict=True)]
        if width == 1:
            corners.append(_gradient(h, local)[:, None])
        else:  # each channel a byte of the hash (`mx_hash_vec3`)
            bytes_ = [(h >> U(8 * k)) & U(0xFF) for k in range(3)]
            corners.append(np.stack([_gradient(b, local) for b in bytes_], axis=1))
    # Blended along each axis in turn, x first (`mx_bilerp`, `mx_trilerp`).
    for k in range(dims):
        t = fades[k][:, None]
        corners = [corners[i] * (1.0 - t) + corners[i + 1] * t for i in range(0, len(corners), 2)]
    return SCALES[dims] * corners[0]


def fractal(p: A, octaves: A, lacunarity: A, diminish: A, width: int = 1) -> A:
    """`mx_fractal2d_noise_float` or `_vec3` (and `3d`): Perlin noise summed over the octaves,
    each finer by Lacunarity and fainter by Diminish; an element's own octaves where they vary."""
    count = octaves.reshape(-1).astype(np.int64)
    out = np.zeros((p.shape[0], width))
    amplitude = np.ones((1, 1))
    for i in range(int(count.max(initial=0))):
        step = amplitude * perlin(p, width)
        out = out + (np.where((i < count)[:, None], step, 0.0) if count.size > 1 else step)
        amplitude = amplitude * diminish
        p = p * lacunarity
    return out
