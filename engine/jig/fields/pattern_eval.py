"""MaterialX's patterns and the nodes they're made of, worked out in NumPy as `evaluate.py`
works out the rest (docs/graph/fields.md#textures-on-geometry): each as MaterialX's GLSL
writes it (`stdlib/genglsl/`), so a field on geometry gives what Material Preview draws at the
same points. Those MaterialX defines as node graphs (Checkerboard, Tiled Circles, Unified
Noise…) are their graphs' nodes (`expanded.py`). Each takes and gives an array of a row an
element; those whose output's type changes what they give (Noise 3D's Vector 4 adds a noise for
W) take it too."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from .noise import A, cell_noise, fractal, perlin
from .worley import worley

Inputs = dict[str, Any]
EPS = 1e-8  # GLSL's M_FLOAT_EPS
# Where a fourth (or second) channel's noise is read from, as MaterialX's GLSL offsets it.
NOISE_W = {2: np.array([19.0, 73.0]), 3: np.array([19.0, 73.0, 29.0])}
FRACTAL_W = {2: np.array([19.0, 193.0]), 3: np.array([19.0, 193.0, 17.0])}


def _place(i: Inputs) -> A:
    return i["texcoord"] if "texcoord" in i else i["position"]


def _noise(i: Inputs, c: Any, out: str) -> A:
    p = _place(i).astype(np.float64)
    if out == "float":
        value = perlin(p)
    elif out == "vector4":
        value = np.concatenate([perlin(p, 3), perlin(p + NOISE_W[p.shape[1]])], axis=1)
    else:
        value = perlin(p, 3)[:, : int(out[-1])]
    return value * i["amplitude"] + i["pivot"]


def _fractal(i: Inputs, c: Any, out: str) -> A:
    p = _place(i).astype(np.float64)
    args = (i["octaves"], i["lacunarity"], i["diminish"])
    if out == "float":
        value = fractal(p, *args)
    elif out == "vector3":
        value = fractal(p, *args, width=3)
    else:  # a second (or fourth) channel from a fractal further off
        other = fractal(p + FRACTAL_W[p.shape[1]], *args)
        first = fractal(p, *args) if out == "vector2" else fractal(p, *args, width=3)
        value = np.concatenate([first, other], axis=1)
    return value * i["amplitude"]


def _worley(i: Inputs, c: Any, out: str) -> A:
    width = 1 if out == "float" else int(out[-1])
    return worley(_place(i).astype(np.float64), i["jitter"], i["style"], width)


def _mixed(a: A, b: A, t: A) -> A:
    return a * (1.0 - t) + b * t


def _step(middle: A, x: A) -> A:
    """MaterialX's `mx_aastep` where there are no pixels to blur it over: 1 from the centre on."""
    return (x >= middle).astype(np.float64)


def _smoothstep(i: Inputs, c: Any) -> A:
    x, low, high = i["in"], i["low"], i["high"]
    with np.errstate(all="ignore"):
        t = np.clip((x - low) / (high - low), 0.0, 1.0)
    smooth = t * t * (3.0 - 2.0 * t)
    return np.where(x >= high, 1.0, np.where(x <= low, 0.0, smooth))


def _rotate2d(i: Inputs, c: Any) -> A:
    a = np.radians(i["amount"])
    s, co = np.sin(a), np.cos(a)
    v = i["in"]
    return np.concatenate([co * v[:, :1] + s * v[:, 1:2], -s * v[:, :1] + co * v[:, 1:2]], axis=1)


def _rotate3d(i: Inputs, c: Any) -> A:
    v, axis = i["in"], i["axis"]
    n = np.linalg.norm(axis, axis=1, keepdims=True)
    axis = np.divide(axis, n, out=np.zeros(np.broadcast(axis, n).shape), where=n > 0)
    a = np.radians(i["amount"])
    s, co = np.sin(a), np.cos(a)
    x, k = np.broadcast_arrays(v, axis)
    along = np.sum(x * k, axis=1, keepdims=True)
    return v * co + np.cross(x, k) * s + axis * along * (1.0 - co)


def _burn(fg: A, bg: A, m: A) -> A:
    with np.errstate(all="ignore"):
        out = m * (1.0 - (1.0 - bg) / fg) + (1.0 - m) * bg
    return np.where(np.abs(fg) < EPS, 0.0, out)


def _dodge(fg: A, bg: A, m: A) -> A:
    with np.errstate(all="ignore"):
        out = m * (bg / (1.0 - fg)) + (1.0 - m) * bg
    return np.where(np.abs(1.0 - fg) < EPS, 0.0, out)


def _blend(f: Callable[[A, A, A], A]) -> Callable[[Inputs, Any], A]:
    return lambda i, c: f(i["fg"], i["bg"], i["mix"])


def _alpha(v: A) -> A:
    return v[:, 3:4]


def _over(fg: A, bg: A, m: A) -> A:
    return (fg + bg * (1.0 - _alpha(fg))) * m + bg * (1.0 - m)


def _matte(fg: A, bg: A, m: A) -> A:
    a = _alpha(fg)
    rgb = fg[:, :3] * a + bg[:, :3] * (1.0 - a)
    return np.concatenate([rgb, a + _alpha(bg) * (1.0 - a)], axis=1) * m + bg * (1.0 - m)


def _disjoint_over(fg: A, bg: A, m: A) -> A:
    fa, ba = _alpha(fg), _alpha(bg)
    total = fa + ba
    with np.errstate(all="ignore"):
        scaled = fg[:, :3] + bg[:, :3] * ((1.0 - fa) / ba)
    rgb = np.where(total <= 1.0, fg[:, :3] + bg[:, :3], np.where(np.abs(ba) < EPS, 0.0, scaled))
    out = np.concatenate([rgb, np.minimum(total, 1.0)], axis=1)
    return out * m + (1.0 - m) * bg


def _luminance(i: Inputs, c: Any) -> A:
    v = i["in"]
    y = np.sum(v[:, :3] * i["lumacoeffs"], axis=1, keepdims=True)
    return np.concatenate([np.repeat(y, 3, axis=1), v[:, 3:]], axis=1)


def _unpremult(i: Inputs, c: Any) -> A:
    v = i["in"]
    with np.errstate(all="ignore"):
        rgb = v[:, :3] / _alpha(v)
    return np.concatenate([rgb, _alpha(v)], axis=1)


def _remap(i: Inputs, c: Any) -> A:
    with np.errstate(all="ignore"):
        span = (i["outhigh"] - i["outlow"]) / (i["inhigh"] - i["inlow"])
        return i["outlow"] + (i["in"] - i["inlow"]) * span


def _transformed(i: Inputs, c: Any) -> A:
    """A point or vector from one space to another: the same on geometry, whose object space
    is the only one it has."""
    return i["in"]


def _normalized(i: Inputs, c: Any) -> A:
    v = i["in"]
    n = np.linalg.norm(v, axis=1, keepdims=True)
    return np.divide(v, n, out=np.zeros(np.broadcast(v, n).shape), where=n > 0)


TYPED: dict[str, Callable[[Inputs, Any, str], A]] = {
    "noise2d": _noise,
    "noise3d": _noise,
    "fractal2d": _fractal,
    "fractal3d": _fractal,
    "worleynoise2d": _worley,
    "worleynoise3d": _worley,
}

CATEGORIES: dict[str, Callable[[Inputs, Any], A]] = {
    "cellnoise2d": lambda i, c: cell_noise(i["texcoord"].astype(np.float64)),
    "cellnoise3d": lambda i, c: cell_noise(i["position"].astype(np.float64)),
    "ramplr": lambda i, c: _mixed(i["valuel"], i["valuer"], np.clip(i["texcoord"][:, :1], 0, 1)),
    "ramptb": lambda i, c: _mixed(i["valueb"], i["valuet"], np.clip(i["texcoord"][:, 1:2], 0, 1)),
    "splitlr": lambda i, c: _mixed(
        i["valuel"], i["valuer"], _step(i["center"], i["texcoord"][:, :1])
    ),
    "splittb": lambda i, c: _mixed(
        i["valueb"], i["valuet"], _step(i["center"], i["texcoord"][:, 1:2])
    ),
    "smoothstep": _smoothstep,
    "rotate2d": _rotate2d,
    "rotate3d": _rotate3d,
    "remap": _remap,
    "invert": lambda i, c: i["amount"] - i["in"],
    "luminance": _luminance,
    "premult": lambda i, c: np.concatenate([i["in"][:, :3] * _alpha(i["in"]), _alpha(i["in"])], 1),
    "unpremult": _unpremult,
    "plus": _blend(lambda fg, bg, m: m * (bg + fg) + (1.0 - m) * bg),
    "minus": _blend(lambda fg, bg, m: m * (bg - fg) + (1.0 - m) * bg),
    "difference": _blend(lambda fg, bg, m: m * np.abs(bg - fg) + (1.0 - m) * bg),
    "screen": _blend(lambda fg, bg, m: m * (1.0 - (1.0 - fg) * (1.0 - bg)) + (1.0 - m) * bg),
    "burn": _blend(_burn),
    "dodge": _blend(_dodge),
    "over": _blend(_over),
    "matte": _blend(_matte),
    "disjointover": _blend(_disjoint_over),
    "in": _blend(lambda fg, bg, m: fg * _alpha(bg) * m + bg * (1.0 - m)),
    "out": _blend(lambda fg, bg, m: fg * (1.0 - _alpha(bg)) * m + bg * (1.0 - m)),
    "mask": _blend(lambda fg, bg, m: bg * _alpha(fg) * m + bg * (1.0 - m)),
    "inside": lambda i, c: i["in"] * i["mask"],
    "outside": lambda i, c: i["in"] * (1.0 - i["mask"]),
    "constant": lambda i, c: i["value"],
    "dot": lambda i, c: i["in"],
    "transformpoint": _transformed,
    "transformvector": _transformed,
    "transformnormal": _normalized,
}
