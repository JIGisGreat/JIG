"""A glTF 2.0 material as a MaterialX document (docs/nodes/materials.md#materials-on-geometry):
MaterialX's own glTF PBR node, as its glTF loader makes one, given the material's factors, its
`KHR_materials_*` extensions' and its textures, each a glTF image node naming its picture
`image:<id>`. A channel other than a texture's first is taken by Extract and scaled by its factor
with Multiply; Occlusion's strength is a Mix, and a normal map's scale MaterialX's Normal Map.
`to_gltf.py` reads these back. OBJ's materials come here as glTF's (`geometry/obj.py`)."""

from __future__ import annotations

import math
import re
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from ..images import PREFIX
from . import document
from . import values as mx
from .definitions import node_defs

SURFACE = "ND_gltf_pbr_surfaceshader"
UNLIT = "ND_surface_unlit"
MATERIAL = "ND_surfacematerial"
FLOAT_IMAGE = "ND_gltf_image_float_float_1_0"
COLOUR_IMAGE = "ND_gltf_image_color3_color3_1_0"
COLOUR4_IMAGE = "ND_gltf_image_color4_color4_1_0"
VECTOR_IMAGE = "ND_gltf_image_vector3_vector3_1_0"
BASE_IMAGE = "ND_gltf_colorimage"
NORMAL_IMAGE = "ND_gltf_normalmap_vector3_1_0"
THICKNESS_IMAGE = "ND_gltf_iridescence_thickness_float_1_0"
ANISOTROPY_IMAGE = "ND_gltf_anisotropy_image"
# glTF's samplers' wrapping, as MaterialX's address modes.
WRAPS = {33071: "clamp", 33648: "mirror", 10497: "periodic"}
NEAREST = 9728
ALPHA_MODES = {"OPAQUE": 0, "MASK": 1, "BLEND": 2}
# A MaterialX name: letters, digits and underscores, not starting with a digit.
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def texture_image(info: Any, nodedef: str, **inputs: Any) -> dict[str, Any] | None:
    """A texture info as a glTF image node, its sampler, texture coordinates and transform its
    inputs; None if it names no picture."""
    if not isinstance(info, dict) or not isinstance(info.get("image"), str):
        return None
    given: dict[str, Any] = {"file": PREFIX + info["image"], **inputs}
    sampler = info.get("sampler") or {}
    for key, axis in (("wrapS", "uaddressmode"), ("wrapT", "vaddressmode")):
        mode = WRAPS.get(sampler.get(key, 10497), "periodic")
        if mode != "periodic":
            given[axis] = mode
    if sampler.get("magFilter") == NEAREST:
        given["filtertype"] = "closest"
    moved = (info.get("extensions") or {}).get("KHR_texture_transform") or {}
    coord = moved.get("texCoord", info.get("texCoord", 0))
    if coord:
        given["texcoord"] = mx.node_value("ND_texcoord_vector2", {"index": int(coord)})
    if "offset" in moved:
        given["offset"] = [float(v) for v in moved["offset"]]
    if "rotation" in moved:
        given["rotate"] = math.degrees(float(moved["rotation"]))
    if "scale" in moved:
        given["scale"] = [float(v) for v in moved["scale"]]
    return mx.node_value(nodedef, given)


def channel(info: Any, index: int, factor: float) -> Any:
    """One channel of a texture scaled by its factor, as glTF's metallic, roughness and the
    rest are: the factor alone where there's no texture."""
    if index == 0:
        found = texture_image(info, FLOAT_IMAGE, **({"factor": factor} if factor != 1 else {}))
        return factor if found is None else found
    wide = index == 3
    found = texture_image(info, COLOUR4_IMAGE if wide else VECTOR_IMAGE)
    if found is None:
        return factor
    picked = "ND_extract_color4" if wide else "ND_extract_vector3"
    out = mx.node_value(picked, {"in": found, "index": index})
    if factor != 1:
        out = mx.node_value("ND_multiply_float", {"in1": out, "in2": factor})
    return out


def _colour(info: Any, factor: list[float]) -> Any:
    found = texture_image(info, COLOUR_IMAGE, factor=factor)
    return factor if found is None else found


def _normal(info: Any, key: str = "scale") -> Any:
    if not isinstance(info, dict):
        return None
    scale = float(info.get(key, 1.0))
    if scale == 1:
        return texture_image(info, NORMAL_IMAGE)
    found = texture_image(info, VECTOR_IMAGE)
    return found and mx.node_value("ND_normalmap_float", {"in": found, "scale": scale})


def _factors(material: dict[str, Any]) -> dict[str, Any]:
    """glTF PBR's inputs from a material's own factors and textures."""
    pbr = material.get("pbrMetallicRoughness") or {}
    colour = [float(v) for v in pbr.get("baseColorFactor", [1, 1, 1, 1])]
    base = texture_image(pbr.get("baseColorTexture"), BASE_IMAGE, **{"color": colour})
    found: dict[str, Any] = {
        "base_color": colour[:3] if base is None else {**base, "output": "outcolor"},
        "alpha": colour[3] if base is None else {**base, "output": "outa"},
    }
    texture = pbr.get("metallicRoughnessTexture")
    found["metallic"] = channel(texture, 2, float(pbr.get("metallicFactor", 1.0)))
    found["roughness"] = channel(texture, 1, float(pbr.get("roughnessFactor", 1.0)))
    found["normal"] = _normal(material.get("normalTexture"))
    occlusion = material.get("occlusionTexture")
    if (image := texture_image(occlusion, FLOAT_IMAGE)) is not None:
        assert isinstance(occlusion, dict)
        strength = float(occlusion.get("strength", 1.0))
        found["occlusion"] = (
            image
            if strength == 1
            else mx.node_value("ND_mix_float", {"fg": image, "bg": 1.0, "mix": strength})
        )
    emissive = [float(v) for v in material.get("emissiveFactor", [0, 0, 0])]
    found["emissive"] = _colour(material.get("emissiveTexture"), emissive)
    found["alpha_mode"] = ALPHA_MODES.get(str(material.get("alphaMode", "OPAQUE")), 0)
    found["alpha_cutoff"] = float(material.get("alphaCutoff", 0.5))
    return found


def _extensions(ext: dict[str, Any]) -> dict[str, Any]:
    """glTF PBR's inputs from a material's `KHR_materials_*` extensions."""
    found: dict[str, Any] = {}

    def get(name: str) -> dict[str, Any]:
        given = ext.get(name)
        return given if isinstance(given, dict) else {}

    if "emissiveStrength" in (e := get("KHR_materials_emissive_strength")):
        found["emissive_strength"] = float(e["emissiveStrength"])
    e = get("KHR_materials_transmission")
    found["transmission"] = channel(
        e.get("transmissionTexture"), 0, float(e.get("transmissionFactor", 0.0))
    )
    e = get("KHR_materials_specular")
    found["specular"] = channel(e.get("specularTexture"), 3, float(e.get("specularFactor", 1.0)))
    colour = [float(v) for v in e.get("specularColorFactor", [1, 1, 1])]
    found["specular_color"] = _colour(e.get("specularColorTexture"), colour)
    if "ior" in (e := get("KHR_materials_ior")):
        found["ior"] = float(e["ior"])
    e = get("KHR_materials_clearcoat")
    found["clearcoat"] = channel(e.get("clearcoatTexture"), 0, float(e.get("clearcoatFactor", 0)))
    found["clearcoat_roughness"] = channel(
        e.get("clearcoatRoughnessTexture"), 1, float(e.get("clearcoatRoughnessFactor", 0.0))
    )
    found["clearcoat_normal"] = _normal(e.get("clearcoatNormalTexture"))
    e = get("KHR_materials_sheen")
    colour = [float(v) for v in e.get("sheenColorFactor", [0, 0, 0])]
    found["sheen_color"] = _colour(e.get("sheenColorTexture"), colour)
    found["sheen_roughness"] = channel(
        e.get("sheenRoughnessTexture"), 3, float(e.get("sheenRoughnessFactor", 0.0))
    )
    e = get("KHR_materials_iridescence")
    found["iridescence"] = channel(
        e.get("iridescenceTexture"), 0, float(e.get("iridescenceFactor", 0.0))
    )
    if "iridescenceIor" in e:
        found["iridescence_ior"] = float(e["iridescenceIor"])
    least = float(e.get("iridescenceThicknessMinimum", 100.0))
    most = float(e.get("iridescenceThicknessMaximum", 400.0))
    thickness = texture_image(
        e.get("iridescenceThicknessTexture"), THICKNESS_IMAGE, thicknessMin=least, thicknessMax=most
    )
    if e:
        found["iridescence_thickness"] = most if thickness is None else thickness
    e = get("KHR_materials_volume")
    found["thickness"] = channel(e.get("thicknessTexture"), 1, float(e.get("thicknessFactor", 0)))
    if "attenuationDistance" in e:
        found["attenuation_distance"] = float(e["attenuationDistance"])
    if "attenuationColor" in e:
        found["attenuation_color"] = [float(v) for v in e["attenuationColor"]]
    e = get("KHR_materials_anisotropy")
    strength = float(e.get("anisotropyStrength", 0.0))
    rotation = float(e.get("anisotropyRotation", 0.0))
    image = texture_image(
        e.get("anisotropyTexture"),
        ANISOTROPY_IMAGE,
        anisotropy_strength=strength,
        anisotropy_rotation=rotation,
    )
    found["anisotropy_strength"] = strength if image is None else {
        **image, "output": "anisotropy_strength_out"
    }  # fmt: skip
    found["anisotropy_rotation"] = rotation if image is None else {
        **image, "output": "anisotropy_rotation_out"
    }  # fmt: skip
    if "dispersion" in (e := get("KHR_materials_dispersion")):
        found["dispersion"] = float(e["dispersion"])
    return found


def _given(nodedef: str, found: dict[str, Any]) -> dict[str, Any]:
    """The inputs that differ from the definition's defaults, so a document says only what the
    material sets."""
    d = node_defs()[nodedef]
    defaults = {p.name: mx.parsed(p.value, p.type) for p in d.inputs}
    out: dict[str, Any] = {}
    for name, value in found.items():
        if value is None:
            continue
        if not mx.is_shader_value(value) and defaults.get(name) is not None:
            same = value == defaults[name] or (
                isinstance(value, list) and [float(v) for v in value] == defaults[name]
            )
            if same:
                continue
        out[name] = value
    return out


def surface(material: dict[str, Any]) -> dict[str, Any]:
    """A glTF material's surface shader as a shader value: glTF PBR, or Surface Unlit for one
    `KHR_materials_unlit` makes unlit, as three draws it."""
    ext = material.get("extensions") or {}
    found = _factors(material)
    if "KHR_materials_unlit" in ext:
        unlit = {"emission_color": found["base_color"], "opacity": found["alpha"]}
        return mx.node_value(UNLIT, _given(UNLIT, unlit))
    found.update(_extensions(ext))
    return mx.node_value(SURFACE, _given(SURFACE, found))


def text(material: Any) -> str:
    """A glTF material, its textures naming their pictures by content id (`textures.py`), as a
    MaterialX document; its material named as it is, or by `uiname` where MaterialX can't."""
    material = material if isinstance(material, dict) else {}
    made = document.written(mx.node_value(MATERIAL, {"surfaceshader": surface(material)}))
    return named(made, str(material.get("name") or ""))


def named(made: bytes, name: str) -> str:
    """A document written (`document.written`), its material named `name` as MaterialX can
    name it, the name kept as its `uiname` where it isn't."""
    if not name:
        return made.decode()
    doc = etree.fromstring(made, document.PARSER)
    taken = {str(el.get("name")) for el in doc}
    element = doc[len(doc) - 1]
    wanted = re.sub(r"[^A-Za-z0-9_]", "_", name)
    wanted = wanted if NAME.fullmatch(wanted) else f"M_{wanted}"
    if wanted in taken:
        wanted = f"M_{wanted}"
    if wanted not in taken:
        element.set("name", wanted)
    if element.get("name") != name:
        element.set("uiname", name)
    return document.text_of(doc).decode()
