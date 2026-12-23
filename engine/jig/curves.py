"""The Curve socket's value and Blender's curve mapping (docs/graph/nodes/input-widgets.md#curves):
a curve for each channel of its kind (RGB Curves' C, R, G and B), each two or more points with a
handle type, made into a table and evaluated as Blender's `colortools` does, in NumPy. The editor's
twin is `src/lib/utils/curve_map.ts`, both held to `curve_map_cases.json` beside it.

A value is `{"curves": {"c": [{"x": 0, "y": 0}, {"x": 1, "y": 1, "handle": "vector"}], ...},
"extend": "extrapolated", "tone": "standard", "clip": {"use": true, "min_x": 0, "min_y": 0,
"max_x": 1, "max_y": 1}}`; a point's handle is `auto` when left out."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

import numpy as np

# Each kind's curves, in the order the widget's tabs show them.
CHANNELS: dict[str, tuple[str, ...]] = {"rgb": ("c", "r", "g", "b")}
HANDLES = ("auto", "vector", "auto_clamped")
EXTENDS = ("extrapolated", "horizontal")
TONES = ("standard", "film_like")
TABLE = 256  # Blender's CM_TABLE: the table has one more entry
RESOLUTION = 32  # Blender's CM_RESOL: samples per segment, both ends included
_CLIP = {"use": True, "min_x": 0.0, "min_y": 0.0, "max_x": 1.0, "max_y": 1.0}


def line() -> list[dict[str, Any]]:
    return [{"x": 0.0, "y": 0.0}, {"x": 1.0, "y": 1.0}]


def default(kind: str = "rgb") -> dict[str, Any]:
    """A new curve mapping, as Blender's: each curve a line from (0, 0) to (1, 1), extrapolated,
    clipped to 0 to 1."""
    return {
        "curves": {k: line() for k in CHANNELS[kind]},
        "extend": "extrapolated",
        "tone": "standard",
        "clip": dict(_CLIP),
    }


def _num(v: Any, fallback: float) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return fallback
    return f if math.isfinite(f) else fallback


def _points(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return line()
    out: list[dict[str, Any]] = []
    for p in raw:
        if isinstance(p, dict):
            x, y, handle = p.get("x"), p.get("y"), p.get("handle", "auto")
        elif isinstance(p, list | tuple) and len(p) >= 2:
            x, y, handle = p[0], p[1], p[2] if len(p) > 2 else "auto"
        else:
            continue
        point: dict[str, Any] = {"x": _num(x, 0.0), "y": _num(y, 0.0)}
        if handle in HANDLES and handle != "auto":
            point["handle"] = handle
        out.append(point)
    out.sort(key=lambda p: p["x"])
    return out if len(out) >= 2 else line()


def checked(value: Any, kind: str = "rgb") -> dict[str, Any]:
    """`normalize`, but a value given whole that isn't a curve mapping is refused, rather than
    read as the lines it would become: one with none of a mapping's keys, curves that aren't an
    object of `kind`'s channels, a channel that isn't a list of points, or a point that isn't one.
    What a node is given by hand or by an agent; `normalize` stays lenient for values as saved."""
    if isinstance(value, str):
        value = json.loads(value) if value.strip() else {}
    if isinstance(value, dict) and value:
        if not set(value) & {"curves", "extend", "tone", "clip"}:
            raise ValueError("it has none of curves, extend, tone or clip")
        given = value.get("curves", {})
        if not isinstance(given, dict):
            raise ValueError("its curves are an object of channels, each a list of points")
        unknown = set(given) - set(CHANNELS[kind])
        if unknown:
            raise ValueError(
                f"it has no channel {', '.join(sorted(unknown))}: "
                f"its channels are {', '.join(CHANNELS[kind])}"
            )
        for k, points in given.items():
            if not isinstance(points, list) or not all(
                isinstance(p, dict) or (isinstance(p, list | tuple) and len(p) >= 2) for p in points
            ):
                raise ValueError(f"its {k} curve is a list of points, each an x and a y")
    return normalize(value, kind)


def normalize(value: Any, kind: str | None = None) -> dict[str, Any]:
    """A value made a curve mapping: JSON text read, each curve of `kind` there (a line where
    one is missing or has fewer than two points), points sorted by X, and unknown settings their
    defaults. Without a kind, the curves the value has are kept."""
    if isinstance(value, str):
        value = json.loads(value) if value.strip() else {}
    if not isinstance(value, dict):
        raise TypeError("a curve is an object of curves, each a list of points")
    given, clipping = value.get("curves"), value.get("clip")
    curves: dict[str, Any] = given if isinstance(given, dict) else {}
    keys = CHANNELS[kind] if kind else tuple(curves) or CHANNELS["rgb"]
    clip_in: dict[str, Any] = clipping if isinstance(clipping, dict) else {}
    clip = {
        k: _num(clip_in.get(k), v) if k != "use" else bool(clip_in.get(k, v))
        for k, v in _CLIP.items()
    }
    return {
        "curves": {k: _points(curves.get(k)) for k in keys},
        "extend": value.get("extend") if value.get("extend") in EXTENDS else "extrapolated",
        "tone": value.get("tone") if value.get("tone") in TONES else "standard",
        "clip": clip,
    }


@dataclass(frozen=True)
class Table:
    """One curve's table: TABLE + 1 values from `low` to `high`, and the slopes it's extended
    by past them, Blender's `ext_in` and `ext_out` (unit vectors)."""

    low: float
    high: float
    ys: np.ndarray
    ext_in: tuple[float, float]
    ext_out: tuple[float, float]
    extrapolate: bool

    def evaluate(self, values: np.ndarray) -> np.ndarray:
        """Blender's `BKE_curvemap_evaluateF` for every value, in their precision (an image's
        float32, as Blender's), else float64."""
        v = np.asarray(values)
        kind = np.float32 if v.dtype == np.float32 else np.float64
        v = v.astype(kind, copy=False)
        span = self.high - self.low
        fi = (v - kind(self.low)) * kind(TABLE / span if span > 0 else 0.0)
        with np.errstate(invalid="ignore"):  # NaN stays NaN, through f
            i = np.clip(fi.astype(np.int32), 0, TABLE - 1)
        f = fi - i
        ys = self.ys.astype(kind)
        lo = ys[i]
        out = lo + (ys[i + 1] - lo) * f
        outside = (fi < 0) | (fi > TABLE)
        if outside.any():
            first, last = (self.low, self.ys[0]), (self.high, self.ys[TABLE])
            out = np.where(outside, self._extend(v, first, last).astype(kind), out)
        return out

    def _extend(self, x: np.ndarray, first: tuple, last: tuple) -> np.ndarray:
        """Blender's `curvemap_calc_extend`: flat, or along the end's handle."""
        if not self.extrapolate:
            return np.where(x <= first[0], first[1], last[1])
        (ix, iy), (ox, oy) = self.ext_in, self.ext_out
        start = first[1] + iy * 10000 if ix == 0 else first[1] + iy * (x - first[0]) / ix
        end = last[1] - oy * 10000 if ox == 0 else last[1] + oy * (x - last[0]) / ox
        return np.where(x <= first[0], start, end)


def _unit(dx: float, dy: float) -> tuple[float, float]:
    n = math.hypot(dx, dy)
    return (dx / n, dy / n) if n > 0 else (-1.0, 0.0)


def _handles(b: list[list[list[float]]], kinds: list[str], i: int) -> None:
    """Blender's `calchandle_curvemap`: point i's two handles, b[i][0] and b[i][2]."""
    n = len(b)
    p2 = b[i][1]
    prev = b[i - 1][1] if i > 0 else None
    nxt = b[i + 1][1] if i < n - 1 else None
    p1 = prev if prev is not None else [2 * p2[0] - nxt[0], 2 * p2[1] - nxt[1]]  # type: ignore[index]
    p3 = nxt if nxt is not None else [2 * p2[0] - p1[0], 2 * p2[1] - p1[1]]
    da = (p2[0] - p1[0], p2[1] - p1[1])
    db = (p3[0] - p2[0], p3[1] - p2[1])
    la = math.hypot(*da) or 1.0
    lb = math.hypot(*db) or 1.0
    kind = kinds[i]
    if kind in ("auto", "auto_clamped"):
        t = (db[0] / lb + da[0] / la, db[1] / lb + da[1] / la)
        length = math.hypot(*t) * 2.5614
        if length != 0:
            a, c = la / length, lb / length
            b[i][0] = [p2[0] - t[0] * a, p2[1] - t[1] * a]
            b[i][2] = [p2[0] + t[0] * c, p2[1] + t[1] * c]
            if kind == "auto_clamped" and prev is not None and nxt is not None:
                for h, other in ((0, prev), (2, nxt)):
                    y1, y2 = prev[1] - p2[1], nxt[1] - p2[1]
                    if (y1 <= 0 and y2 <= 0) or (y1 >= 0 and y2 >= 0):
                        b[i][h][1] = p2[1]  # an extreme stays flat
                    elif (other[1] - p2[1]) <= 0:
                        b[i][h][1] = max(other[1], b[i][h][1])
                    else:
                        b[i][h][1] = min(other[1], b[i][h][1])
    if kind == "vector":
        b[i][0] = [p2[0] - da[0] / 3, p2[1] - da[1] / 3]
        b[i][2] = [p2[0] + db[0] / 3, p2[1] + db[1] / 3]


def _end_handle(b: list[list[list[float]]], end: int, toward: list[float], h: int) -> None:
    """The first or last point's auto handle aimed at its neighbour's nearer handle rather than
    its centre, its X kept on its own side, at its length."""
    p = b[end][1]
    length = math.hypot(b[end][h][0] - p[0], b[end][h][1] - p[1])
    x = max(toward[0], p[0]) if h == 2 else min(toward[0], p[0])
    v = (x - p[0], toward[1] - p[1])
    n = math.hypot(*v)
    if n > np.finfo(np.float32).eps:
        v = (v[0] * length / n, v[1] * length / n)
        b[end][h] = [p[0] + v[0], p[1] + v[1]]
        b[end][2 - h] = [p[0] - v[0], p[1] - v[1]]


def _correct(v1: list[float], v2: list[float], v3: list[float], v4: list[float]) -> None:
    """Blender's `correct_bezpart`: handles that overlap in X shortened in proportion."""
    h1 = (v1[0] - v2[0], v1[1] - v2[1])
    h2 = (v4[0] - v3[0], v4[1] - v3[1])
    span, l1, l2 = v4[0] - v1[0], abs(h1[0]), abs(h2[0])
    if l1 + l2 == 0 or l1 + l2 <= span:
        return
    fac = span / (l1 + l2)
    v2[:] = [v1[0] - fac * h1[0], v1[1] - fac * h1[1]]
    v3[:] = [v4[0] - fac * h2[0], v4[1] - fac * h2[1]]


def _bezier(q0: float, q1: float, q2: float, q3: float) -> np.ndarray:
    t = np.linspace(0.0, 1.0, RESOLUTION)
    u = 1 - t
    return u**3 * q0 + 3 * u * u * t * q1 + 3 * u * t * t * q2 + t**3 * q3


def table(points: list[dict[str, Any]], clip: dict[str, Any], extrapolate: bool) -> Table:
    """Blender's `curvemap_make_table`: the Bézier through the points sampled, then read at
    TABLE + 1 even steps over the clipping's X and the points'."""
    xs = [p["x"] for p in points]
    low, high = min(clip["min_x"], *xs), max(clip["max_x"], *xs)
    b = [[[p["x"], p["y"]], [p["x"], p["y"]], [p["x"], p["y"]]] for p in points]
    kinds = [p.get("handle", "auto") for p in points]
    for i in range(len(b)):
        _handles(b, kinds, i)
    n = len(b)
    if n > 2:
        if kinds[0] == "auto":
            _end_handle(b, 0, b[1][0], 2)
        if kinds[-1] == "auto":
            _end_handle(b, n - 1, b[n - 2][2], 0)
    samples = []
    for i in range(n - 1):
        v1, v2, v3, v4 = b[i][1], list(b[i][2]), list(b[i + 1][0]), b[i + 1][1]
        _correct(v1, v2, v3, v4)
        samples.append(
            np.stack([_bezier(v1[0], v2[0], v3[0], v4[0]), _bezier(v1[1], v2[1], v3[1], v4[1])], 1)
        )
    pts = np.concatenate(samples)
    ext_in = _unit(b[0][0][0] - b[0][1][0], b[0][0][1] - b[0][1][1])
    ext_out = _unit(b[-1][1][0] - b[-1][2][0], b[-1][1][1] - b[-1][2][1])
    shape = Table(low, high, np.zeros(TABLE + 1), ext_in, ext_out, extrapolate)
    first, last = (pts[0, 0], pts[0, 1]), (pts[-1, 0], pts[-1, 1])
    ys = np.empty(TABLE + 1)
    k = 0
    for a in range(TABLE + 1):
        x = low + (high - low) / TABLE * a
        while k < len(pts) - 1 and x >= pts[k, 0]:
            k += 1
        if k == 0 or (k == len(pts) - 1 and x >= pts[k, 0]):
            ys[a] = (
                pts[k, 1] if abs(x - pts[k, 0]) < 1e-6 else shape._extend(np.array(x), first, last)
            )
        else:
            span = pts[k, 0] - pts[k - 1, 0]
            fac = (pts[k, 0] - x) / span if span > np.finfo(np.float32).eps else 0.0
            ys[a] = fac * pts[k - 1, 1] + (1 - fac) * pts[k, 1]
    return Table(low, high, ys, ext_in, ext_out, extrapolate)


def tables(mapping: dict[str, Any]) -> dict[str, Table]:
    extrapolate = mapping["extend"] == "extrapolated"
    return {k: table(p, mapping["clip"], extrapolate) for k, p in mapping["curves"].items()}


def premultiplied(channel: Table, combined: Table) -> Table:
    """Blender's `BKE_curvemapping_premultiply`: a channel's table put through the combined
    curve, so the channel's curve comes first, its ends' slopes multiplied."""
    return Table(
        channel.low,
        channel.high,
        combined.evaluate(channel.ys),
        (channel.ext_in[0] * combined.ext_in[0], channel.ext_in[1] * combined.ext_in[1]),
        (channel.ext_out[0] * combined.ext_out[0], channel.ext_out[1] * combined.ext_out[1]),
        channel.extrapolate,
    )
