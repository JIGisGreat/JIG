"""USD's UsdPreviewSurface (docs/nodes/geometry/files.md#usd), what reads USD without MaterialX
draws, to and from glTF's model of a material (`materials/to_gltf.py`, `from_gltf.py`), as Blender's
importer and exporter turn it to and from a Principled BSDF:

- **Its inputs** are glTF's factors: diffuse colour and opacity the base colour, metallic,
  roughness, emissive colour (its strength in glTF's emissive strength where it's over 1),
  occlusion, normal, clearcoat and its roughness, and IOR; opacity under 1 is blended, and an
  opacity threshold a mask's cutoff.
- **Each texture** is a UsdUVTexture of the picture, reading `st` (`UVMap`), its factor its
  `scale` and its sampler's wrapping its own; colour pictures are sRGB, the rest raw. glTF's
  metallic and roughness are one picture's blue and green, as glTF has them; a normal map's
  numbers are made -1 to 1 by its scale and bias.

What UsdPreviewSurface has no place for (glTF's other extensions, a texture's transform) is
written only in the MaterialX network beside it, and read from a file that has only this as
glTF's defaults. pxr has no stubs, so its modules are `Any` here."""

from __future__ import annotations

import importlib
import json
from collections.abc import Callable
from typing import Any

# glTF's wrapping as UsdUVTexture's, and back.
WRAPS = {33071: "clamp", 33648: "mirror", 10497: "repeat"}
WRAPPED = {"clamp": 33071, "black": 33071, "mirror": 33648, "repeat": 10497}
# UsdPreviewSurface's defaults for what it reads.
DEFAULTS: dict[str, Any] = {
    "diffuseColor": [0.18, 0.18, 0.18], "metallic": 0.0, "roughness": 0.5, "opacity": 1.0,
    "opacityThreshold": 0.0, "emissiveColor": [0.0, 0.0, 0.0], "clearcoat": 0.0,
    "clearcoatRoughness": 0.01, "ior": 1.5,
}  # fmt: skip
NAME = "UsdPreviewSurface"


def _pxr(name: str) -> Any:
    return importlib.import_module(f"pxr.{name}")


class Writer:
    """A material's UsdPreviewSurface, under its Material prim; `asset` gives a picture's path
    by its content id, None for one the geometry hasn't."""

    def __init__(self, stage: Any, material: Any, asset: Callable[[str], Any]) -> None:
        self.stage, self.material, self.asset = stage, material, asset
        self.Sdf, self.UsdShade = _pxr("Sdf"), _pxr("UsdShade")
        self.textures: dict[str, Any] = {}
        self.st: Any = None
        self.shader = self.UsdShade.Shader.Define(stage, self._free(NAME))
        self.shader.CreateIdAttr(NAME)
        out = self.shader.CreateOutput("surface", self.Sdf.ValueTypeNames.Token)
        material.CreateSurfaceOutput().ConnectToSource(out)

    def _free(self, name: str) -> Any:
        """A child of the Material's named `name`, numbered if a MaterialX node has it."""
        path, n = self.material.GetPath().AppendChild(name), 1
        while self.stage.GetPrimAtPath(path).IsValid():
            path, n = self.material.GetPath().AppendChild(f"{name}_{n}"), n + 1
        return path

    def set(self, name: str, value: Any) -> None:
        kinds = self.Sdf.ValueTypeNames
        if isinstance(value, list):
            kind = kinds.Normal3f if name == "normal" else kinds.Color3f
            self.shader.CreateInput(name, kind).Set(tuple(float(v) for v in value[:3]))
        else:
            self.shader.CreateInput(name, kinds.Float).Set(float(value))

    def link(self, name: str, texture: Any, channel: str) -> None:
        kinds = self.Sdf.ValueTypeNames
        wide = len(channel) > 1
        out = texture.CreateOutput(channel, kinds.Float3 if wide else kinds.Float)
        kind = (kinds.Normal3f if name == "normal" else kinds.Color3f) if wide else kinds.Float
        self.shader.CreateInput(name, kind).ConnectToSource(out)

    def texture(self, info: Any, scale: list[float], colour: bool, bias: Any = None) -> Any:
        """A texture as a UsdUVTexture, each once; None if it names no picture."""
        if not isinstance(info, dict) or (path := self.asset(str(info.get("image")))) is None:
            return None
        key = json.dumps([info.get("image"), info.get("sampler"), scale, bias], sort_keys=True)
        if key in self.textures:
            return self.textures[key]
        kinds = self.Sdf.ValueTypeNames
        t = self.UsdShade.Shader.Define(self.stage, self._free(f"texture{len(self.textures) + 1}"))
        t.CreateIdAttr("UsdUVTexture")
        t.CreateInput("file", kinds.Asset).Set(path)
        t.CreateInput("st", kinds.Float2).ConnectToSource(self._st())
        sampler = info.get("sampler") or {}
        for key_, axis in (("wrapS", "wrapS"), ("wrapT", "wrapT")):
            t.CreateInput(axis, kinds.Token).Set(WRAPS.get(sampler.get(key_, 10497), "repeat"))
        t.CreateInput("sourceColorSpace", kinds.Token).Set("sRGB" if colour else "raw")
        if scale != [1.0, 1.0, 1.0, 1.0]:
            t.CreateInput("scale", kinds.Float4).Set(tuple(scale))
        if bias is not None:
            t.CreateInput("bias", kinds.Float4).Set(tuple(bias))
        self.textures[key] = t
        return t

    def _st(self) -> Any:
        if self.st is None:
            kinds = self.Sdf.ValueTypeNames
            reader = self.UsdShade.Shader.Define(self.stage, self._free("uvmap"))
            reader.CreateIdAttr("UsdPrimvarReader_float2")
            reader.CreateInput("varname", kinds.String).Set("st")
            self.st = reader.CreateOutput("result", kinds.Float2)
        return self.st

    def write(self, gltf: dict[str, Any]) -> None:
        pbr = gltf.get("pbrMetallicRoughness") or {}
        ext = gltf.get("extensions") or {}
        base = [float(v) for v in pbr.get("baseColorFactor", [1, 1, 1, 1])]
        mode = gltf.get("alphaMode", "OPAQUE")
        t = self.texture(pbr.get("baseColorTexture"), base, True)
        if t is not None:
            self.link("diffuseColor", t, "rgb")
            if mode != "OPAQUE":
                self.link("opacity", t, "a")
        else:
            self.set("diffuseColor", base)
            if mode != "OPAQUE":
                self.set("opacity", base[3])
        if mode == "MASK":
            self.set("opacityThreshold", float(gltf.get("alphaCutoff", 0.5)))
        metal, rough = float(pbr.get("metallicFactor", 1)), float(pbr.get("roughnessFactor", 1))
        t = self.texture(pbr.get("metallicRoughnessTexture"), [1.0, rough, metal, 1.0], False)
        for name, value, channel in (("metallic", metal, "b"), ("roughness", rough, "g")):
            if t is not None:
                self.link(name, t, channel)
            else:
                self.set(name, value)
        strength = float(
            (ext.get("KHR_materials_emissive_strength") or {}).get("emissiveStrength", 1)
        )
        emissive = [float(v) * strength for v in gltf.get("emissiveFactor", [0, 0, 0])]
        t = self.texture(gltf.get("emissiveTexture"), [*emissive, 1.0], True)
        if t is not None:
            self.link("emissiveColor", t, "rgb")
        elif any(emissive):
            self.set("emissiveColor", emissive)
        info = gltf.get("normalTexture")
        s = float(info.get("scale", 1)) if isinstance(info, dict) else 1.0
        t = self.texture(info, [2 * s, 2 * s, 2.0, 1.0], False, [-s, -s, -1.0, 0.0])
        if t is not None:
            self.link("normal", t, "rgb")
        info = gltf.get("occlusionTexture")
        s = float(info.get("strength", 1)) if isinstance(info, dict) else 1.0
        t = self.texture(info, [s, s, s, 1.0], False, None if s == 1 else [1 - s] * 3 + [0.0])
        if t is not None:
            self.link("occlusion", t, "r")
        coat = ext.get("KHR_materials_clearcoat") or {}
        if float(coat.get("clearcoatFactor", 0)) > 0:
            self.set("clearcoat", float(coat["clearcoatFactor"]))
            self.set("clearcoatRoughness", float(coat.get("clearcoatRoughnessFactor", 0)))
        if "ior" in (ior := ext.get("KHR_materials_ior") or {}):
            self.set("ior", float(ior["ior"]))


class Reader:
    """A UsdPreviewSurface as glTF's material; `image` gives a texture's file's picture's content
    id, None for one that can't be read."""

    def __init__(self, shader: Any, image: Callable[[Any], str | None]) -> None:
        self.shader, self.image = shader, image
        self.UsdShade = _pxr("UsdShade")

    def value(self, name: str) -> Any:
        inp = self.shader.GetInput(name)
        found = inp.Get() if inp else None
        if found is None:
            return DEFAULTS[name]
        return [float(v) for v in found] if isinstance(DEFAULTS[name], list) else float(found)

    def texture(self, name: str) -> tuple[dict[str, Any], list[float], str] | None:
        """What an input is linked to: a texture info, its scale and its output's channel."""
        inp = self.shader.GetInput(name)
        if not inp:
            return None
        for attr in inp.GetValueProducingAttributes():
            base, kind = self.UsdShade.Utils.GetBaseNameAndType(attr.GetName())
            if kind != self.UsdShade.AttributeType.Output:
                continue
            t = self.UsdShade.Shader(attr.GetPrim())
            if t.GetShaderId() != "UsdUVTexture" or not t.GetInput("file"):
                return None
            found = self.image(t.GetInput("file").Get())
            if found is None:
                return None
            sampler: dict[str, Any] = {}
            for axis in ("wrapS", "wrapT"):
                mode = WRAPPED.get(str(t.GetInput(axis).Get()) if t.GetInput(axis) else "", 10497)
                if mode != 10497:
                    sampler[axis] = mode
            scale = t.GetInput("scale").Get() if t.GetInput("scale") else None
            scale = [float(v) for v in scale] if scale is not None else [1.0] * 4
            return {"image": found, "sampler": sampler}, scale, str(base)
        return None

    def read(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        pbr: dict[str, Any] = {}
        ext: dict[str, Any] = {}
        alpha = self.value("opacity")
        base = self.texture("diffuseColor")
        if base is not None:
            pbr["baseColorTexture"] = base[0]
            pbr["baseColorFactor"] = [
                *base[1][:3],
                base[1][3] if self.texture("opacity") else alpha,
            ]
        else:
            pbr["baseColorFactor"] = [*self.value("diffuseColor"), alpha]
        if (cutoff := self.value("opacityThreshold")) > 0:
            out["alphaMode"], out["alphaCutoff"] = "MASK", cutoff
        elif alpha < 1 or self.texture("opacity") is not None:
            out["alphaMode"] = "BLEND"
        metal, rough = self.texture("metallic"), self.texture("roughness")
        pbr["metallicFactor"] = metal[1][2] if metal else self.value("metallic")
        pbr["roughnessFactor"] = rough[1][1] if rough else self.value("roughness")
        found = [t for t, c in ((metal, "b"), (rough, "g")) if t is not None and t[2] == c]
        if found and len({json.dumps(t[0], sort_keys=True) for t in found}) == 1:
            pbr["metallicRoughnessTexture"] = found[0][0]
        emissive = self.texture("emissiveColor")
        if emissive is not None:
            out["emissiveTexture"], out["emissiveFactor"] = emissive[0], emissive[1][:3]
        elif any(colour := self.value("emissiveColor")):
            most = max(colour)
            out["emissiveFactor"] = [c / max(most, 1.0) for c in colour]
            if most > 1:
                ext["KHR_materials_emissive_strength"] = {"emissiveStrength": most}
        if (normal := self.texture("normal")) is not None:
            scale = normal[1][0] / 2
            out["normalTexture"] = {**normal[0], **({"scale": scale} if scale != 1 else {})}
        if (occlusion := self.texture("occlusion")) is not None:
            strength = occlusion[1][0]
            out["occlusionTexture"] = {
                **occlusion[0], **({"strength": strength} if strength != 1 else {})
            }  # fmt: skip
        if (coat := self.value("clearcoat")) > 0:
            roughness = self.value("clearcoatRoughness")
            ext["KHR_materials_clearcoat"] = {
                "clearcoatFactor": coat, "clearcoatRoughnessFactor": roughness
            }  # fmt: skip
        if (ior := self.value("ior")) != 1.5:
            ext["KHR_materials_ior"] = {"ior": ior}
        out["pbrMetallicRoughness"] = pbr
        if ext:
            out["extensions"] = ext
        return out
