"""OpenPBR's and Standard Surface's materials as glTF's
(docs/nodes/materials.md#saving-with-geometry), as MaterialX's translation graphs make them glTF
PBR (`translation.py`): each of glTF PBR's inputs a factor, with a texture where it's an image
linked to the surface, scaled, for the textures glTF reads as a colour (base colour, emission,
specular and sheen colour) or in their first channel (transmission, clearcoat). Metalness and
roughness share one texture in glTF, so theirs is kept only where it's one image, or the other
is nothing. The normal maps, which the graphs pass over, are read from the surface as glTF
PBR's are; and OpenPBR's dispersion is glTF's from its scale and Abbe number, which the graph
mistakes for Standard Surface's Abbe number."""

from __future__ import annotations

from typing import Any

import numpy as np

from .to_gltf import IMAGES, _Reader, constants, links, texture
from .translation import Scaled, translated

# Each surface's normal and its coat's.
NORMALS = {
    "open_pbr_surface": ("geometry_normal", "geometry_coat_normal"),
    "standard_surface": ("normal", "coat_normal"),
}

DISPERSION = ("transmission_dispersion_scale", "transmission_dispersion_abbe_number")


class _Made:
    """glTF PBR's inputs as translated, and the surface's images they scale."""

    def __init__(self, surface: Any) -> None:
        self.images: dict[str, dict[str, Any]] = {}
        for name, (el, _) in links(surface).items():
            if el.tag in IMAGES and (info := texture(el)) is not None:
                self.images[name] = info
        given = constants(surface)
        self.out = translated(surface.tag, given, self.images)
        if surface.tag == "open_pbr_surface":
            # The graph takes OpenPBR's dispersion scale for Standard Surface's Abbe number;
            # glTF's is 20 over the Abbe number, which the scale divides.
            scale, abbe = (float(given[k]) for k in DISPERSION)
            self.out["dispersion"] = np.float64(20 * scale / abbe if abbe > 0 else 0.0)

    def number(self, name: str) -> float:
        v = self.out[name]
        return float(np.mean(v.factor) if isinstance(v, Scaled) else v)

    def colour(self, name: str) -> list[float]:
        v = self.out[name]
        found = np.resize(v.factor if isinstance(v, Scaled) else v, 3)
        return [round(float(c), 6) for c in found]

    def texture(self, name: str) -> dict[str, Any] | None:
        v = self.out[name]
        return dict(self.images[v.input]) if isinstance(v, Scaled) else None

    def set(self, holder: dict, name: str, key: str, default: Any, tex: str = "") -> None:
        """An input as glTF's factor, with its texture where there's one."""
        value = self.colour(name) if isinstance(default, list) else self.number(name)
        if tex and (info := self.texture(name)) is not None:
            holder[tex] = info
        if value != default or tex in holder:
            holder[key] = value


def _pbr(made: _Made, out: dict[str, Any], pbr: dict[str, Any]) -> None:
    alpha = made.number("alpha")
    pbr["baseColorFactor"] = [*made.colour("base_color"), alpha]
    if (info := made.texture("base_color")) is not None:
        pbr["baseColorTexture"] = info
    metal, rough = made.out["metallic"], made.out["roughness"]
    pbr["metallicFactor"] = made.number("metallic")
    pbr["roughnessFactor"] = made.number("roughness")
    textured = [v.input for v in (metal, rough) if isinstance(v, Scaled)]
    alone = len(textured) == 1 and min(pbr["metallicFactor"], pbr["roughnessFactor"]) == 0
    if (len(textured) == 2 and textured[0] == textured[1]) or alone:
        pbr["metallicRoughnessTexture"] = made.images[textured[0]]
    if made.number("emissive_strength") > 0:
        made.set(out, "emissive", "emissiveFactor", [0.0, 0.0, 0.0], "emissiveTexture")
    if int(made.number("alpha_mode")) == 2 or alpha < 1:
        out["alphaMode"] = "BLEND"


def _extensions(made: _Made) -> dict[str, Any]:
    ext: dict[str, dict[str, Any]] = {}

    def holder(name: str) -> dict[str, Any]:
        return ext.setdefault(name, {})

    if (strength := made.number("emissive_strength")) > 0 and strength != 1:
        holder("KHR_materials_emissive_strength")["emissiveStrength"] = strength
    if made.number("transmission") > 0 or made.texture("transmission"):
        e = holder("KHR_materials_transmission")
        made.set(e, "transmission", "transmissionFactor", 0.0, "transmissionTexture")
        e = holder("KHR_materials_volume")
        made.set(e, "thickness", "thicknessFactor", 0.0)
        if made.number("attenuation_distance") > 0:
            e["attenuationDistance"] = made.number("attenuation_distance")
            made.set(e, "attenuation_color", "attenuationColor", [1.0, 1.0, 1.0])
    e = holder("KHR_materials_specular")
    made.set(e, "specular", "specularFactor", 1.0)
    made.set(e, "specular_color", "specularColorFactor", [1.0] * 3, "specularColorTexture")
    made.set(holder("KHR_materials_ior"), "ior", "ior", 1.5)
    if made.number("clearcoat") > 0 or made.texture("clearcoat"):
        e = holder("KHR_materials_clearcoat")
        made.set(e, "clearcoat", "clearcoatFactor", 0.0, "clearcoatTexture")
        made.set(e, "clearcoat_roughness", "clearcoatRoughnessFactor", 0.0)
    if any(made.colour("sheen_color")) or made.texture("sheen_color"):
        e = holder("KHR_materials_sheen")
        made.set(e, "sheen_color", "sheenColorFactor", [0.0] * 3, "sheenColorTexture")
        made.set(e, "sheen_roughness", "sheenRoughnessFactor", 0.0)
    if made.number("iridescence") > 0:
        e = holder("KHR_materials_iridescence")
        e["iridescenceFactor"] = made.number("iridescence")
        made.set(e, "iridescence_ior", "iridescenceIor", 1.3)
        e["iridescenceThicknessMaximum"] = made.number("iridescence_thickness")
    if made.number("anisotropy_strength") > 0:
        e = holder("KHR_materials_anisotropy")
        e["anisotropyStrength"] = made.number("anisotropy_strength")
        made.set(e, "anisotropy_rotation", "anisotropyRotation", 0.0)
    if made.number("dispersion") > 0:
        holder("KHR_materials_dispersion")["dispersion"] = made.number("dispersion")
    return {name: e for name, e in ext.items() if e}


def material(surface: Any, pbr: dict[str, Any], out: dict[str, Any]) -> None:
    """An OpenPBR or Standard Surface surface's glTF material, into its `pbrMetallicRoughness` and
    the material."""
    made = _Made(surface)
    _pbr(made, out, pbr)
    normal, coat = NORMALS[surface.tag]
    read = _Reader(surface)
    read.normal(out, normal, "normalTexture")
    if ext := _extensions(made):
        out["extensions"] = ext
        if "KHR_materials_clearcoat" in ext:
            read.normal(ext["KHR_materials_clearcoat"], coat, "clearcoatNormalTexture")
