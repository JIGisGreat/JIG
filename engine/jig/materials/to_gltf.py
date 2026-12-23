"""A material's MaterialX document as a glTF 2.0 material
(docs/nodes/materials.md#materials-on-geometry), for the 3D Viewer's binary glTF and Save
Geometry's glTF. glTF PBR is read back as `from_gltf.py` writes it, its factors, `KHR_materials_*`
and textures as they came; Surface Unlit is `KHR_materials_unlit`; another surface (OpenPBR,
Standard Surface) is made glTF PBR as MaterialX's translation graphs make it
(`gltf_translated.py`). Each texture names its picture by content id, as a geometry keeps them
(`geometry/textures.py`). A MaterialX material has no side, so it's double-sided, as Blender's
are until Backface Culling is on."""

from __future__ import annotations

import math
from typing import Any

from ..images import PREFIX
from . import values as mx
from .definitions import definition_of
from .from_gltf import ALPHA_MODES, NEAREST

# The surfaces MaterialX translates to glTF PBR (`gltf_translated.py`).
TRANSLATED = frozenset({"open_pbr_surface", "standard_surface"})
IMAGES = frozenset(
    {"image", "tiledimage", "gltf_image", "gltf_colorimage", "gltf_normalmap"}
    | {"gltf_iridescence_thickness", "gltf_anisotropy_image"}
)
MODES = {v: k for k, v in ALPHA_MODES.items()}
ADDRESSES = {"clamp": 33071, "constant": 33071, "mirror": 33648}
Link = tuple[Any, str]


def constants(el: Any) -> dict[str, Any]:
    """A node's inputs as its definition has them, with the constants it's given."""
    d = definition_of(el)
    found = {p.name: mx.parsed(p.value, p.type) for p in d.inputs} if d else {}
    for i in el.iter("input"):
        if i.get("value") is not None:
            found[str(i.get("name"))] = mx.parsed(i.get("value"), str(i.get("type")))
    return found


def _named(scope: Any) -> dict[str, Any]:
    return {str(n.get("name")): n for n in scope if isinstance(n.tag, str)}


def link(inp: Any) -> Link | None:
    """What an input is linked to, a node and its output: a sibling's, or a nodegraph's
    output's."""
    node = inp.getparent()
    scope = node.getparent()
    if (name := inp.get("nodename")) is not None:
        found = _named(scope).get(str(name))
        return None if found is None else (found, str(inp.get("output") or "out"))
    graph = _named(node.getroottree().getroot()).get(str(inp.get("nodegraph")))
    if graph is None:
        return None
    outs = [o for o in graph.iter("output") if o.get("name") == inp.get("output")]
    outs = outs or list(graph.iter("output"))[:1]
    if not outs:
        return None
    found = _named(graph).get(str(outs[0].get("nodename")))
    return None if found is None else (found, str(outs[0].get("output") or "out"))


def links(el: Any) -> dict[str, Link]:
    out: dict[str, Link] = {}
    for i in el.iter("input"):
        linked = i.get("nodename") is not None or i.get("nodegraph") is not None
        if linked and (found := link(i)) is not None:
            out[str(i.get("name"))] = found
    return out


def surface_of(doc: Any) -> tuple[Any, Any] | None:
    """A document's first material and its surface shader."""
    for n in doc.iter():
        if n.get("type") != "material" or n.tag == "output":
            continue
        for i in n.iter("input"):
            if i.get("type") == "surfaceshader" and (found := link(i)) is not None:
                return n, found[0]
    return None


def texture(el: Any) -> dict[str, Any] | None:
    """An image node as a texture info: its picture's id, its sampler and its texture
    coordinates and transform; None if it names no picture kept in the cache."""
    given = constants(el)
    file = given.get("file")
    if not isinstance(file, str) or not file.startswith(PREFIX):
        return None
    sampler: dict[str, Any] = {}
    for axis, key in (("uaddressmode", "wrapS"), ("vaddressmode", "wrapT")):
        if (mode := ADDRESSES.get(str(given.get(axis)))) is not None:
            sampler[key] = mode
    if given.get("filtertype") == "closest":
        sampler["magFilter"] = NEAREST
    info: dict[str, Any] = {"image": file.removeprefix(PREFIX), "sampler": sampler}
    coord = links(el).get("texcoord")
    index = int(constants(coord[0]).get("index") or 0) if coord is not None else 0
    if coord is not None and coord[0].tag == "texcoord" and index:
        info["texCoord"] = index
    moved: dict[str, Any] = {}
    if given.get("offset") not in (None, [0.0, 0.0]):
        moved["offset"] = given["offset"]
    if given.get("rotate"):
        moved["rotation"] = math.radians(float(given["rotate"]))
    if given.get("scale") not in (None, [1.0, 1.0]):
        moved["scale"] = given["scale"]
    if moved:
        info["extensions"] = {"KHR_texture_transform": moved}
    return info


def channel(found: Link | None) -> tuple[dict[str, Any], int, float] | None:
    """A texture's channel scaled by a factor, as `from_gltf.channel` writes one: the texture,
    the channel and the factor."""
    if found is None:
        return None
    el, factor = found[0], 1.0
    if el.tag == "multiply":
        given, linked = constants(el), links(el)
        pair = next((p for p in (("in1", "in2"), ("in2", "in1")) if p[0] in linked), None)
        if pair is None or pair[1] in linked:
            return None
        el, factor = linked[pair[0]][0], float(given[pair[1]])
    index = 0
    if el.tag == "extract":
        index = int(constants(el).get("index") or 0)
        if (up := links(el).get("in")) is None:
            return None
        el = up[0]
    if el.tag not in IMAGES or (info := texture(el)) is None:
        return None
    own = constants(el).get("factor")
    return info, index, factor * float(own) if isinstance(own, int | float) else factor


class _Reader:
    """glTF PBR's inputs read into a glTF material's fields."""

    def __init__(self, surface: Any) -> None:
        self.given = constants(surface)
        self.links = links(surface)

    def scalar(self, holder: dict, name: str, key: str, default: float, tex: str = "") -> None:
        found = channel(self.links.get(name)) if tex else None
        if found is not None:
            holder[tex], value = found[0], found[2]
        elif name in self.links:
            value = default
        else:
            value = float(self.given.get(name, default))
        if value != default:
            holder[key] = value

    def colour(self, holder: dict, name: str, key: str, default: list, tex: str) -> None:
        up = self.links.get(name)
        info = texture(up[0]) if tex and up is not None and up[0].tag in IMAGES else None
        if info is not None:
            holder[tex] = info
            assert up is not None
            factor = constants(up[0]).get("factor")
            value = list(factor)[:3] if isinstance(factor, list) else [1.0, 1.0, 1.0]
        else:
            value = default if up is not None else list(self.given.get(name) or default)[:3]
        if value != default:
            holder[key] = value

    def normal(self, holder: dict, name: str, key: str) -> None:
        up = self.links.get(name)
        if up is None:
            return
        el, scale = up[0], 1.0
        if el.tag == "normalmap":
            scale = float(constants(el).get("scale") or 1.0)
            if (inner := links(el).get("in")) is None:
                return
            el = inner[0]
        if el.tag in IMAGES and (info := texture(el)) is not None:
            holder[key] = {**info, **({"scale": scale} if scale != 1 else {})}


def _base(read: _Reader, out: dict[str, Any], pbr: dict[str, Any]) -> None:
    alpha = 1.0 if "alpha" in read.links else float(read.given.get("alpha", 1.0))
    colour = [*list(read.given.get("base_color") or [1.0, 1.0, 1.0])[:3], alpha]
    up = read.links.get("base_color")
    if up is not None and up[0].tag in IMAGES and (info := texture(up[0])) is not None:
        pbr["baseColorTexture"] = info
        given = constants(up[0]).get("color")
        colour = list(given or []) if up[0].tag == "gltf_colorimage" else [1.0, 1.0, 1.0, alpha]
    if colour != [1.0, 1.0, 1.0, 1.0]:
        pbr["baseColorFactor"] = colour
    found = channel(read.links.get("metallic")) or channel(read.links.get("roughness"))
    if found is not None:
        pbr["metallicRoughnessTexture"] = found[0]
    read.scalar(pbr, "metallic", "metallicFactor", 1.0)
    read.scalar(pbr, "roughness", "roughnessFactor", 1.0)
    for name, key in (("metallic", "metallicFactor"), ("roughness", "roughnessFactor")):
        if (got := channel(read.links.get(name))) is not None and got[2] != 1:
            pbr[key] = got[2]
    read.normal(out, "normal", "normalTexture")
    up = read.links.get("occlusion")
    if up is not None:
        el, strength = up[0], 1.0
        if el.tag == "mix" and (fg := links(el).get("fg")) is not None:
            el, strength = fg[0], float(constants(el).get("mix") or 1.0)
        if el.tag in IMAGES and (info := texture(el)) is not None:
            out["occlusionTexture"] = {**info, **({"strength": strength} if strength != 1 else {})}
    read.colour(out, "emissive", "emissiveFactor", [0.0, 0.0, 0.0], "emissiveTexture")
    mode = MODES.get(int(read.given.get("alpha_mode") or 0), "OPAQUE")
    if mode != "OPAQUE":
        out["alphaMode"] = mode
    if mode == "MASK" and float(read.given.get("alpha_cutoff", 0.5)) != 0.5:
        out["alphaCutoff"] = float(read.given["alpha_cutoff"])


def _extensions(read: _Reader) -> dict[str, Any]:
    ext: dict[str, dict[str, Any]] = {name: {} for name in EXTENSIONS}
    read.scalar(ext["KHR_materials_emissive_strength"], "emissive_strength", "emissiveStrength", 1)
    read.scalar(
        ext["KHR_materials_transmission"], "transmission", "transmissionFactor", 0.0,
        "transmissionTexture",
    )  # fmt: skip
    e = ext["KHR_materials_specular"]
    read.scalar(e, "specular", "specularFactor", 1.0, "specularTexture")
    read.colour(e, "specular_color", "specularColorFactor", [1.0] * 3, "specularColorTexture")
    read.scalar(ext["KHR_materials_ior"], "ior", "ior", 1.5)
    e = ext["KHR_materials_clearcoat"]
    read.scalar(e, "clearcoat", "clearcoatFactor", 0.0, "clearcoatTexture")
    read.scalar(
        e, "clearcoat_roughness", "clearcoatRoughnessFactor", 0.0, "clearcoatRoughnessTexture"
    )
    read.normal(e, "clearcoat_normal", "clearcoatNormalTexture")
    e = ext["KHR_materials_sheen"]
    read.colour(e, "sheen_color", "sheenColorFactor", [0.0] * 3, "sheenColorTexture")
    read.scalar(e, "sheen_roughness", "sheenRoughnessFactor", 0.0, "sheenRoughnessTexture")
    e = ext["KHR_materials_iridescence"]
    read.scalar(e, "iridescence", "iridescenceFactor", 0.0, "iridescenceTexture")
    if e:
        read.scalar(e, "iridescence_ior", "iridescenceIor", 1.3)
        up = read.links.get("iridescence_thickness")
        if up is not None and (info := texture(up[0])) is not None:
            given = constants(up[0])
            e["iridescenceThicknessTexture"] = info
            e["iridescenceThicknessMinimum"] = float(given.get("thicknessMin", 100))
            e["iridescenceThicknessMaximum"] = float(given.get("thicknessMax", 400))
        else:
            e["iridescenceThicknessMaximum"] = float(read.given.get("iridescence_thickness", 400))
    e = ext["KHR_materials_volume"]
    read.scalar(e, "thickness", "thicknessFactor", 0.0, "thicknessTexture")
    if read.given.get("attenuation_distance") is not None:
        e["attenuationDistance"] = float(read.given["attenuation_distance"])
    read.colour(e, "attenuation_color", "attenuationColor", [1.0] * 3, "")
    e = ext["KHR_materials_anisotropy"]
    up = read.links.get("anisotropy_strength")
    if up is not None and up[0].tag == "gltf_anisotropy_image":
        given = constants(up[0])
        if (info := texture(up[0])) is not None:
            e["anisotropyTexture"] = info
        e["anisotropyStrength"] = float(given.get("anisotropy_strength", 0))
        e["anisotropyRotation"] = float(given.get("anisotropy_rotation", 0))
    else:
        read.scalar(e, "anisotropy_strength", "anisotropyStrength", 0.0)
        read.scalar(e, "anisotropy_rotation", "anisotropyRotation", 0.0)
    read.scalar(ext["KHR_materials_dispersion"], "dispersion", "dispersion", 0.0)
    return {name: e for name, e in ext.items() if e}


EXTENSIONS = (
    "KHR_materials_emissive_strength",
    "KHR_materials_transmission",
    "KHR_materials_specular",
    "KHR_materials_ior",
    "KHR_materials_clearcoat",
    "KHR_materials_sheen",
    "KHR_materials_iridescence",
    "KHR_materials_volume",
    "KHR_materials_anisotropy",
    "KHR_materials_dispersion",
)


def _approximated(surface: Any, pbr: dict[str, Any], out: dict[str, Any]) -> None:
    """glTF's model of another surface: Surface Unlit's colour, or OpenPBR's and Standard
    Surface's as MaterialX translates them."""
    given = constants(surface)
    if surface.tag == "surface_unlit":
        colour = list(given.get("emission_color") or [1.0, 1.0, 1.0])[:3]
        strength = float(given.get("emission", 1.0))
        pbr["baseColorFactor"] = [*(c * strength for c in colour), float(given.get("opacity", 1))]
        up = links(surface).get("emission_color")
        if up is not None and up[0].tag in IMAGES and (info := texture(up[0])) is not None:
            pbr["baseColorTexture"] = info
            if up[0].tag == "gltf_colorimage":
                pbr["baseColorFactor"] = list(constants(up[0]).get("color") or [1, 1, 1, 1])
        out["extensions"] = {"KHR_materials_unlit": {}}
        return
    if surface.tag in TRANSLATED:
        # Imported here: the translation reads textures and normals as this module does.
        from .gltf_translated import material as translated

        translated(surface, pbr, out)


def material(doc: Any) -> dict[str, Any]:
    """A document's first material as glTF's; empty if it has none."""
    found = surface_of(doc)
    if found is None:
        return {}
    element, surface = found
    pbr: dict[str, Any] = {}
    out: dict[str, Any] = {"name": str(element.get("uiname") or element.get("name"))}
    if surface.tag == "gltf_pbr":
        read = _Reader(surface)
        _base(read, out, pbr)
        if ext := _extensions(read):
            out["extensions"] = ext
    else:
        _approximated(surface, pbr, out)
    if pbr:
        out["pbrMetallicRoughness"] = pbr
    out["doubleSided"] = True
    return out
