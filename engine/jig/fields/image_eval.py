"""MaterialX's Image and Hex Tiled Image worked out in NumPy
(docs/graph/fields.md#textures-on-geometry): the picture its File names read once a run
(`sources.Sources.image`), sampled at each element's texture coordinates as a GPU's sampler
does, V up from the bottom row, its address modes and filters MaterialX's. A colour's picture is
filtered as it's stored and made linear after, as MaterialX's colour management and Material
Preview both do. Hex Tiled Image is its GLSL (`mx_hextile.glsl`), Mikkelsen's hex tiling."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from .. import image_edits
from ..srgb import to_linear
from . import sources
from .noise import A

Inputs = dict[str, Any]


def pixels(path: Path) -> A:
    """A picture's values from 0 to 1 (an EXR's as stored), (height, width, 4), its bottom row
    first, as MaterialX's V runs up: grey spread to colour, opaque where it has no alpha."""
    image = image_edits.read(path)
    by = dict(zip(image.names, image.planes, strict=True))
    first = image.planes[0]
    top = 1.0 if image.exr else (65535.0 if first.dtype == np.uint16 else 255.0)
    height, width = first.shape
    out = np.ones((height, width, 4), np.float32)
    grey = by.get("Y", first)
    for k, name in enumerate("RGB"):
        out[..., k] = by.get(name, grey) / top
    if "A" in by:
        out[..., 3] = by["A"] / top
    return out[::-1].copy()


def _wrapped(t: A, size: int, mode: str) -> tuple[A, A]:
    """Texel indices for texel coordinates, by an address mode, and whether each is inside."""
    k = np.floor(t).astype(np.int64)
    inside = (k >= 0) & (k < size)
    if mode == "periodic":
        k = np.mod(k, size)
    elif mode == "mirror":
        k = np.mod(k, 2 * size)
        k = np.where(k >= size, 2 * size - 1 - k, k)
    else:
        k = np.clip(k, 0, size - 1)
    return k, inside


def sampled(image: A, uv: A, umode: str, vmode: str, filtertype: str, default: A) -> A:
    """The picture at each element's (u, v), (n, 4): the nearest texel for Closest, else the four
    nearest blended, as a sampler's linear filter is (a GPU has no cubic); Constant gives the
    Default outside the picture."""
    height, width = image.shape[:2]
    x = uv[:, 0] * width
    y = uv[:, 1] * height
    if filtertype == "closest":
        xs, ys, weights = [x], [y], [np.ones_like(x)]
    else:
        x0, y0 = np.floor(x - 0.5), np.floor(y - 0.5)
        fx, fy = x - 0.5 - x0, y - 0.5 - y0
        xs = [x0, x0 + 1, x0, x0 + 1]
        ys = [y0, y0, y0 + 1, y0 + 1]
        weights = [(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy]
    out = np.zeros((len(x), 4))
    for tx, ty, w in zip(xs, ys, weights, strict=True):
        i, inside_u = _wrapped(tx, width, umode)
        j, inside_v = _wrapped(ty, height, vmode)
        value = image[j, i].astype(np.float64)
        outside = np.zeros(len(x), np.bool_)
        if umode == "constant":
            outside |= ~inside_u
        if vmode == "constant":
            outside |= ~inside_v
        out += w[:, None] * np.where(outside[:, None], default, value)
    return out


def _width(out: str) -> int:
    return 1 if out == "float" else int(out[-1])


def _padded(default: A) -> A:
    """A Default of any width as four channels, as the sampled picture's are."""
    d = np.zeros((default.shape[0], 4))
    d[:, : default.shape[1]] = default
    if default.shape[1] == 3:
        d[:, 3] = 1.0
    return d


def _shown(rgba: A, out: str) -> A:
    """Four sampled channels as the output's: a colour's made linear, its alpha as it is
    (MaterialX's `srgb_texture`, `mx_srgb_texture_to_lin_rec709`, sRGB's own curve)."""
    if out.startswith("color"):
        rgba = np.concatenate([to_linear(rgba[:, :3]), rgba[:, 3:]], axis=1)
    return rgba[:, : _width(out)]


def image(i: Inputs, c: Any, out: str) -> A:
    file = str(i.get("file") or "").strip()
    default = np.broadcast_to(i["default"], (c.size, i["default"].shape[1]))
    if not file:
        return default
    picture = sources.current().image(file)
    uv = np.broadcast_to(i["texcoord"], (c.size, 2))
    modes = (str(i["uaddressmode"]), str(i["vaddressmode"]), str(i["filtertype"]))
    found = sampled(picture, uv, *modes, _padded(default))
    if out.startswith("color"):
        found = _shown(found, out)
        # Outside a Constant picture the Default is given as it is, already linear.
        return np.where(_outside(uv, modes), default, found)
    return found[:, : _width(out)]


def _outside(uv: A, modes: tuple[str, str, str]) -> A:
    u_out = (uv[:, 0] < 0) | (uv[:, 0] >= 1)
    v_out = (uv[:, 1] < 0) | (uv[:, 1] >= 1)
    return (((modes[0] == "constant") & u_out) | ((modes[1] == "constant") & v_out))[:, None]


def _hash(p: A) -> A:
    """`mx_hextile_hash`: Dave Hoskins' hash of a 2D point, two numbers from 0 to 1."""
    p3 = np.stack([p[:, 0], p[:, 1], p[:, 0]], axis=1) * np.array([0.1031, 0.1030, 0.0973])
    p3 = p3 - np.floor(p3)
    p3 = p3 + np.sum(p3 * (p3[:, [1, 2, 0]] + 33.33), axis=1, keepdims=True)
    r = (p3[:, [0, 0]] + p3[:, [1, 2]]) * p3[:, [2, 1]]
    return r - np.floor(r)


def _gain(x: A, r: A) -> A:
    """Schlick's gain (`mx_schlick_gain`)."""
    rr = np.clip(r, 0.001, 0.999)
    a = (1.0 / rr - 2.0) * (1.0 - 2.0 * x)
    return np.where(x < 0.5, x / (a + 1.0), (a - x) / (a - 1.0))


def _weights(lum: A, tile: A, falloff: A) -> A:
    w = lum * tile**7
    w = w / np.sum(w, axis=1, keepdims=True)
    gained = _gain(w, falloff)
    gained = gained / np.sum(gained, axis=1, keepdims=True)
    return np.where(falloff != 0.5, gained, w)


def _tiles(coord: A, i: Inputs) -> tuple[list[A], A]:
    """`mx_hextile_coord`: each element's three tiles' coordinates and their weights."""
    k = np.sqrt(3.0) * 2.0
    st = coord * k
    skewed = np.stack([st[:, 0] - 0.57735027 * st[:, 1], 1.15470054 * st[:, 1]], axis=1)
    frac = skewed - np.floor(skewed)
    z = 1.0 - frac[:, 0] - frac[:, 1]
    s = (-z >= 0).astype(np.float64)
    s2 = 2.0 * s - 1.0
    weights = np.stack([-z * s2, s - frac[:, 1] * s2, s - frac[:, 0] * s2], axis=1)
    base = np.floor(skewed)
    si = s[:, None]
    ids = [base + np.concatenate(o, axis=1) for o in ((si, si), (si, 1 - si), (1 - si, si))]
    rr = np.radians(i["rotationrange"])
    coords = []
    for vid in ids:
        v = vid / k
        centre = np.stack([v[:, 0] + 0.5 * v[:, 1], v[:, 1] / 1.15470054], axis=1)
        rand = _hash(vid + 0.12345)
        angle = rr[:, :1] + (rr[:, 1:2] - rr[:, :1]) * (rand[:, :1] * i["rotation"])
        sr = i["scalerange"]
        size = sr[:, :1] + (sr[:, 1:2] - sr[:, :1]) * rand[:, 1:2]
        scale = 1.0 + (size - 1.0) * i["scale"]
        off = i["offsetrange"]
        offset = off[:, :1] + (off[:, 1:2] - off[:, :1]) * (rand * i["offset"])
        d = coord - centre
        cs, sn = np.cos(angle), np.sin(angle)
        turned = np.concatenate([d[:, :1] * cs - d[:, 1:2] * sn, d[:, :1] * sn + d[:, 1:2] * cs], 1)
        coords.append(turned / scale + centre + offset)
    return coords, weights


def hextiled(i: Inputs, c: Any, out: str) -> A:
    file = str(i.get("file") or "").strip()
    default = np.broadcast_to(i["default"], (c.size, i["default"].shape[1]))
    if not file:
        return default
    picture = sources.current().image(file)
    coord = np.broadcast_to(i["texcoord"] * i["tiling"], (c.size, 2))
    coords, tile = _tiles(coord, i)
    found = [
        sampled(picture, uv, "periodic", "periodic", "linear", _padded(default)) for uv in coords
    ]
    # Blended as stored, the colour made linear after, as MaterialX manages a node's output.
    lum = np.stack([np.sum(f[:, :3] * i["lumacoeffs"], axis=1) for f in found], axis=1)
    lum = 1.0 + (lum - 1.0) * i["falloffcontrast"]
    w = _weights(lum, tile, i["falloff"])
    aw = _weights(np.ones_like(lum), tile, i["falloff"])
    rgb = sum(w[:, k : k + 1] * found[k][:, :3] for k in range(3))
    alpha = sum(aw[:, k : k + 1] * found[k][:, 3:] for k in range(3))
    return _shown(np.concatenate([rgb, alpha], axis=1), out)
