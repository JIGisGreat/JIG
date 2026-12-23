"""OBJ read (docs/nodes/geometry/files.md#obj), with its `.mtl`, as Blender's importer reads them:
each object (`o`) a part, an instance of its own mesh, its points those its faces, lines (`l`) and
points (`p`) use; texture coordinates and normals on the corners (`UVMap`, `custom_normal`), as
OBJ gives each corner its own, and a point's colour after its position (`v x y z r g b`) on the
points (`Colour`). A face outside a smoothing group (`s 1`) is flat, its `sharp_face` on.
`usemtl` gives a face its slot, and each `.mtl` material is made glTF's, as Blender makes a
Principled BSDF of it: Kd the base colour, d or Tr its alpha, Ns the roughness (unless Pr gives
it), Pm the metallic, Ke the emission, and their maps; a map whose picture isn't there is
left out, as Blender leaves it. That is then a MaterialX document of glTF PBR
(`materials/from_gltf.py`)."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import numpy as np

from ..materials import from_gltf
from ..references import content_id
from . import axes
from .model import Attribute, Geometry, Image, Instances, Mesh, Unreadable, edges_of, unique_edges
from .textures import guess_mime

# A file beside the OBJ's bytes, by its name in it; None when it isn't there.
Beside = Callable[[str], bytes | None]

# Texture options and how many values each takes (`-s 1 1 1`).
_OPTIONS = {"-blendu": 1, "-blendv": 1, "-boost": 1, "-mm": 2, "-o": 3, "-s": 3, "-t": 3,
            "-texres": 1, "-clamp": 1, "-bm": 1, "-imfchan": 1, "-type": 1, "-cc": 1}  # fmt: skip


class _Part:
    def __init__(self, name: str) -> None:
        self.name = name
        self.faces: list[list[tuple[int, int, int]]] = []
        self.face_slot: list[int] = []
        self.face_smooth: list[bool] = []
        self.lines: list[tuple[int, int]] = []
        self.points: list[int] = []
        self.slots: list[str] = []
        self.slot = -1


def _index(text: str, count: int) -> int:
    """An OBJ index, from 1 or from the end, as from 0; -1 when empty."""
    if not text:
        return -1
    i = int(text)
    return i - 1 if i > 0 else count + i


def read(data: bytes, name: str, beside: Beside) -> Geometry:
    """An OBJ file's bytes as a geometry, its `.mtl` and pictures read by `beside`."""
    text = data.decode("utf-8", errors="replace")
    v: list[list[float]] = []
    vt: list[list[float]] = []
    vn: list[list[float]] = []
    parts = [_Part("")]
    libraries: list[str] = []
    smooth = False
    try:
        for line in text.splitlines():
            words = line.split("#", 1)[0].split()
            if not words:
                continue
            key, rest = words[0], words[1:]
            part = parts[-1]
            if key == "v":
                v.append([float(x) for x in rest[:6]])
            elif key == "vt":
                vt.append([float(x) for x in (rest + ["0", "0"])[:2]])
            elif key == "vn":
                vn.append([float(x) for x in rest[:3]])
            elif key == "f" and len(rest) >= 3:
                corner = []
                for w in rest:
                    p, t, n = (w.split("/") + ["", ""])[:3]
                    corner.append((_index(p, len(v)), _index(t, len(vt)), _index(n, len(vn))))
                part.faces.append(corner)
                part.face_slot.append(part.slot)
                part.face_smooth.append(smooth)
            elif key == "s":
                smooth = bool(rest) and rest[0].lower() not in ("off", "0")
            elif key == "l":
                at = [_index(w.split("/")[0], len(v)) for w in rest]
                part.lines += list(zip(at, at[1:], strict=False))
            elif key == "p":
                part.points += [_index(w, len(v)) for w in rest]
            elif key == "o":
                parts.append(_Part(" ".join(rest)))
                parts[-1].slots, parts[-1].slot = list(part.slots), part.slot
            elif key == "usemtl":
                material = " ".join(rest)
                if material not in part.slots:
                    part.slots.append(material)
                part.slot = part.slots.index(material)
            elif key == "mtllib":
                libraries.append(" ".join(rest))
    except ValueError as e:
        raise Unreadable("{name} has a line JIG can't read: {error}", name=name, error=e) from e
    images: dict[str, Image] = {}
    materials: dict[str, dict[str, Any]] = {}
    for library in libraries:
        found = beside(library)
        if found is not None:
            materials.update(_materials(found.decode("utf-8", "replace"), beside, images))
    docs = {key: from_gltf.text(m) for key, m in materials.items()}
    positions = np.array([(p + [0, 0, 0])[:3] for p in v], np.float32).reshape(-1, 3)
    colours = None
    if v and all(len(p) >= 6 for p in v):
        colours = np.ones((len(v), 4), np.float32)
        colours[:, :3] = [p[3:6] for p in v]
    uvs = np.array(vt, np.float32).reshape(-1, 2)
    normals = np.array(vn, np.float32).reshape(-1, 3)
    refs, names = [], []
    for part in parts:
        g = _mesh(part, positions, colours, uvs, normals, docs, name)
        if g is not None:
            refs.append(g)
            names.append(part.name or f"Part {len(names) + 1}")
    n = len(refs)
    out = Instances(
        refs, np.arange(n, dtype=np.int32), np.tile(np.eye(4, dtype=np.float32), (n, 1, 1)), names
    )
    return Geometry(instances=out, images=images)


def _mesh(
    part: _Part,
    positions: np.ndarray,
    colours: np.ndarray | None,
    uvs: np.ndarray,
    normals: np.ndarray,
    materials: dict[str, str],
    name: str,
) -> Geometry | None:
    corners = [c for f in part.faces for c in f]
    used = [c[0] for c in corners] + [i for e in part.lines for i in e] + part.points
    if not used:
        return None
    every = np.array(used, np.int64)
    if every.min() < 0 or every.max() >= len(positions):
        raise Unreadable("{name} names a point it hasn't", name=name)
    kept, index = np.unique(every, return_inverse=True)
    m = Mesh()
    m.attributes["position"] = Attribute("point", axes.vectors(positions[kept]))
    if colours is not None:
        m.attributes["Colour"] = Attribute("point", colours[kept])
    n = len(corners)
    m.corner_verts = index[:n].astype(np.int32)
    sizes = [len(f) for f in part.faces]
    m.face_offsets = np.concatenate([[0], np.cumsum(sizes)]).astype(np.int32)
    lines = index[n : n + 2 * len(part.lines)].reshape(-1, 2)
    m.edges = unique_edges(np.vstack([edges_of(m.face_offsets, m.corner_verts), lines]))
    for at, values, attr, turn in ((1, uvs, "UVMap", False), (2, normals, "custom_normal", True)):
        picks = np.array([c[at] for c in corners], np.int64)
        if not n or (picks < 0).all():
            continue
        if picks.max() >= len(values):
            raise Unreadable("{name} names a point it hasn't", name=name)
        found = np.where(picks[:, None] >= 0, values[np.maximum(picks, 0)], 0).astype(np.float32)
        m.attributes[attr] = Attribute("corner", axes.vectors(found) if turn else found)
    if part.faces and not all(part.face_smooth):
        m.attributes["sharp_face"] = Attribute("face", ~np.array(part.face_smooth, bool))
    if part.slots and part.faces:
        for s in part.slots:
            if s not in materials:
                materials[s] = from_gltf.text({"name": s})
        m.materials = [materials[s] for s in part.slots]
        slot = np.maximum(np.array(part.face_slot, np.int32), 0)
        m.attributes["material_index"] = Attribute("face", slot)
    return Geometry(mesh=m, name=part.name)


def _map(words: list[str]) -> str:
    """A map's picture's name, its options passed over."""
    i = 0
    while i < len(words) and words[i] in _OPTIONS:
        i += 1 + _OPTIONS[words[i]]
    return " ".join(words[i:])


def _materials(text: str, beside: Beside, images: dict[str, Image]) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, float | list[float] | str]] = {}
    current: dict[str, Any] | None = None
    for line in text.splitlines():
        words = line.split("#", 1)[0].split()
        if not words:
            continue
        key, rest = words[0], words[1:]
        if key == "newmtl":
            current = found.setdefault(" ".join(rest), {})
        elif current is None:
            continue
        elif key.lower().startswith("map_") or key.lower() in ("bump", "norm", "disp", "refl"):
            current[key.lower()] = _map(rest)
        else:
            try:
                current[key] = [float(x) for x in rest] if len(rest) > 1 else float(rest[0])
            except (ValueError, IndexError):
                continue

    def texture(file: str) -> dict[str, Any] | None:
        data = beside(file) if file else None
        if not data:
            return None
        key = content_id(data)
        images[key] = Image(guess_mime(data), data)
        return {"image": key, "sampler": {}}

    return {name: _material(name, given, texture) for name, given in found.items()}


def _material(
    name: str, given: dict[str, Any], texture: Callable[[str], dict[str, Any] | None]
) -> dict[str, Any]:
    def number(key: str, default: float) -> float:
        value = given.get(key, default)
        return float(value[0] if isinstance(value, list) else value)

    kd = given.get("Kd", [0.8, 0.8, 0.8])
    kd = (kd if isinstance(kd, list) else [kd] * 3)[:3]
    alpha = number("d", 1.0 - number("Tr", 0.0))
    roughness = number("Pr", 1.0 - math.sqrt(min(max(number("Ns", 250.0), 0), 1000) / 1000))
    pbr: dict[str, Any] = {
        "baseColorFactor": [*kd, alpha],
        "metallicFactor": number("Pm", 0.0),
        "roughnessFactor": roughness,
    }
    out: dict[str, Any] = {"name": name, "pbrMetallicRoughness": pbr}
    if base := texture(given.get("map_kd", "")):
        pbr["baseColorTexture"] = base
    ke = given.get("Ke")
    if isinstance(ke, list) and any(ke[:3]):
        out["emissiveFactor"] = ke[:3]
    if emission := texture(given.get("map_ke", "")):
        out["emissiveTexture"] = emission
        out.setdefault("emissiveFactor", [1.0, 1.0, 1.0])
    if normal := texture(given.get("norm") or given.get("map_bump") or given.get("bump") or ""):
        out["normalTexture"] = normal
    if alpha < 1.0 or given.get("map_d"):
        out["alphaMode"] = "BLEND"
    return out
