"""MaterialX's translation graphs (`libraries/bxdf/translation/`) worked out on a surface's
constants (docs/nodes/materials.md#saving-with-geometry): OpenPBR Surface's inputs made Standard
Surface's, and Standard Surface's glTF PBR's, as MaterialX's own translation makes them. A graph
is worked out with NumPy, each of the few nodes the graphs use as MaterialX defines it. An input
linked to an image is tried at a few values, to find each output that's the image scaled
(`Scaled`), which glTF keeps as a texture and its factor: exactly, or, where the scale changes
with the image (the coat's darkening of the base colour), as it is at the input's default. An
output that's anything else of it, or of several images, is worked out with the input at its
default, as an input linked to anything but an image is."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cache
from typing import Any

import numpy as np
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from . import values as mx
from .definitions import LIBRARIES, definition_of

# Each surface's graphs, in turn, to glTF PBR's inputs.
TO_GLTF = {
    "open_pbr_surface": ("open_pbr_to_standard_surface", "standard_surface_to_gltf_pbr"),
    "standard_surface": ("standard_surface_to_gltf_pbr",),
}
# How near a value tried must be to the image's scaled to count as it.
RTOL, ATOL = 1e-3, 1e-4
# MaterialX's smallest roughness squared (`mx_roughness_anisotropy`).
EPSILON = 1e-8

Values = dict[str, np.ndarray]


@dataclass
class Scaled:
    """An output that's the image linked to the surface's `input`, scaled by `factor`."""

    input: str
    factor: np.ndarray


@dataclass(frozen=True)
class Graph:
    """A translation's nodegraph: its definition's inputs' defaults, its nodes by name, and each
    output's node and that node's output."""

    defaults: dict[str, np.ndarray]
    nodes: dict[str, Any]
    outputs: dict[str, tuple[str, str]]


def _near(a: Any, b: Any) -> bool:
    return bool(np.allclose(a, b, rtol=RTOL, atol=ATOL))


def _array(value: Any) -> np.ndarray:
    return np.asarray(value, np.float64)


@cache
def graph(name: str) -> Graph:
    root = etree.parse(str(LIBRARIES / "bxdf" / "translation" / f"{name}.mtlx")).getroot()
    d = next(root.iter("nodedef"))
    defaults = {
        str(p.get("name")): _array(mx.parsed(p.get("value"), str(p.get("type"))))
        for p in d.iter("input")
        if _numeric(str(p.get("type")), p.get("value"))
    }
    found = next(g for g in root.iter("nodegraph") if g.get("nodedef") == d.get("name"))
    nodes: dict[str, Any] = {}
    outputs: dict[str, tuple[str, str]] = {}
    for el in found:
        if not isinstance(el.tag, str):
            continue
        if el.tag == "output":
            outputs[str(el.get("name"))] = (str(el.get("nodename")), str(el.get("output") or "out"))
        else:
            nodes[str(el.get("name"))] = el
    return Graph(defaults, nodes, outputs)


def _divided(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = np.broadcast_arrays(a, b)
    return np.divide(a, b, out=np.zeros(a.shape), where=b != 0)


def _anisotropic(i: Values) -> np.ndarray:
    """MaterialX's `roughness_anisotropy`: GGX's alphas along and across."""
    rough = np.clip(i["roughness"] ** 2, EPSILON, 1.0)
    if float(i["anisotropy"]) > 0:
        aspect = np.sqrt(1 - np.clip(i["anisotropy"], 0.0, 0.98))
        return np.array([min(float(rough / aspect), 1.0), float(rough * aspect)])
    return np.array([float(rough), float(rough)])


OPS: dict[str, Callable[[Values], np.ndarray]] = {
    "add": lambda i: i["in1"] + i["in2"],
    "subtract": lambda i: i["in1"] - i["in2"],
    "multiply": lambda i: i["in1"] * i["in2"],
    "divide": lambda i: _divided(i["in1"], i["in2"]),
    "power": lambda i: np.power(np.maximum(i["in1"], 0.0), i["in2"]),
    "sqrt": lambda i: np.sqrt(np.maximum(i["in"], 0.0)),
    "dot": lambda i: i["in"],
    "constant": lambda i: i["value"],
    "mix": lambda i: i["fg"] * i["mix"] + i["bg"] * (1 - i["mix"]),
    "ifgreater": lambda i: i["in1"] if float(i["value1"]) > float(i["value2"]) else i["in2"],
    "ifgreatereq": lambda i: i["in1"] if float(i["value1"]) >= float(i["value2"]) else i["in2"],
    "ifequal": lambda i: i["in1"] if float(i["value1"]) == float(i["value2"]) else i["in2"],
    "dotproduct": lambda i: _array(np.sum(i["in1"] * i["in2"])),
    "extract": lambda i: _array(np.atleast_1d(i["in"])[int(i["index"])]),
    "luminance": lambda i: np.full(3, float(np.sum(i["in"] * i["lumacoeffs"]))),
    "roughness_anisotropy": _anisotropic,
}


def _numeric(kind: str, value: str | None) -> bool:
    return value is not None and (kind in mx.SIZES or kind in ("float", "integer", "boolean"))


def _size(kind: str) -> int:
    return mx.SIZES.get(kind, 1)


def _inputs(el: Any, given: Values, done: dict[tuple[str, str], np.ndarray]) -> Values:
    """A node's inputs: its definition's defaults, its constants, the graph's interface and what's
    linked in."""
    d = definition_of(el)
    ports = d.inputs if d else ()
    out = {p.name: _array(mx.parsed(p.value, p.type)) for p in ports if _numeric(p.type, p.value)}
    for i in el.iter("input"):
        name = str(i.get("name"))
        if (up := i.get("nodename")) is not None:
            out[name] = done[(str(up), str(i.get("output") or "out"))]
        elif (face := i.get("interfacename")) is not None:
            if face in given:
                out[name] = given[str(face)]
        elif i.get("value") is not None:
            out[name] = _array(mx.parsed(i.get("value"), str(i.get("type"))))
    return out


def _node(el: Any, inputs: Values) -> dict[str, np.ndarray]:
    """A node's outputs."""
    kind = str(el.get("type"))
    if el.tag == "separate2":
        return {"outx": inputs["in"][0], "outy": inputs["in"][1]}
    if el.tag == "convert":
        value = inputs["in"]
        n = _size(kind)
        return {"out": _array(float(value)) if n == 1 else np.resize(value, n).astype(np.float64)}
    value = OPS[el.tag](inputs)
    if _size(kind) > 1 and value.ndim == 0:
        value = np.full(_size(kind), float(value))
    return {"out": value}


def evaluate(g: Graph, given: Values) -> Values:
    """A graph's outputs, its inputs given or at their defaults; its nodes worked out each after
    what it's given, by a stack."""
    given = {**g.defaults, **given}
    done: dict[tuple[str, str], np.ndarray] = {}
    stack = [name for name, _ in g.outputs.values()]
    seen: set[str] = set()
    while stack:
        name = stack[-1]
        el = g.nodes[name]
        ups = [str(i.get("nodename")) for i in el.iter("input") if i.get("nodename") is not None]
        waiting = [u for u in ups if u not in seen]
        if waiting:
            stack += waiting
            continue
        stack.pop()
        if name in seen:
            continue
        seen.add(name)
        for out, value in _node(el, _inputs(el, given, done)).items():
            done[(name, out)] = value
    return {name: done[at] for name, at in g.outputs.items()}


def run(surface: str, given: Values) -> Values:
    """A surface's inputs through its graphs to glTF PBR's, each graph's outputs the next's."""
    for name in TO_GLTF[surface]:
        given = evaluate(graph(name), given)
        given = {k.removesuffix("_out"): v for k, v in given.items()}
    return given


def _scaled(f: Callable[[np.ndarray], np.ndarray], default: np.ndarray, out: np.ndarray) -> Any:
    """The factor an output is of an input (`f`, the output given the input, at `default` as the
    document has it), or None if it isn't nothing where the input is: the input scaled, or, where
    the scale itself changes with it (the coat's darkening of the base colour), scaled as it is
    at its default."""
    size = default.size
    if (size > 1 and out.size == 1) or (out.size > 1 and size > 1 and size != out.size):
        return None
    if not _near(f(np.zeros_like(default)), 0):
        return None
    factor = f(np.ones_like(default))
    for tried in (np.resize([0.2, 0.5, 0.9, 0.6], default.shape), np.full_like(default, 0.7)):
        if not _near(f(tried), factor * tried):
            return _divided(f(default), default) if np.all(default != 0) else None
    return factor


def translated(surface: str, given: dict[str, Any], images: Iterable[str]) -> dict[str, Any]:
    """glTF PBR's inputs of a surface's (`given`, its constants, an input linked at its default),
    each a constant, or `Scaled` where it's the image linked to one of `images` scaled."""
    base = {k: _array(v) for k, v in given.items() if isinstance(v, int | float | list)}
    out: dict[str, Any] = run(surface, base)
    found: dict[str, list[str]] = {}
    for name in images:
        if name not in base:
            continue
        for value in (np.zeros_like(base[name]), np.ones_like(base[name])):
            changed = run(surface, {**base, name: value})
            for key, v in changed.items():
                if not _near(v, out[key]) and name not in found.get(key, []):
                    found.setdefault(key, []).append(name)
    for key, names in found.items():
        if len(names) != 1:
            continue
        name = names[0]
        factor = _scaled(
            lambda v, n=name, k=key: run(surface, {**base, n: v})[k], base[name], out[key]
        )
        if factor is not None:
            out[key] = Scaled(name, factor)
    return out
