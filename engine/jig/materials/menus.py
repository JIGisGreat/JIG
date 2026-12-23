"""Material's headings in the Add menu's 3D domain (docs/nodes/materials.md#in-the-menus): the
nodes made from MaterialX's definitions (`making.py`), but those JIG's own nodes now are
(`merged.py`), grouped and ordered as Blender's Shader Editor has its Add menu rather than by
MaterialX's node groups, glTF's own after a line. A data table, as `nodes/menu.py` is: a node made
but placed in none of these is listed in the menu's Other domain, and a test finds it."""

from __future__ import annotations

from ..registry.base import MenuEntry

SEP = None

MENU: list[MenuEntry] = [
    (
        "Shader",
        [
            "material.open_pbr_surface",
            "material.standard_surface",
            "material.surface_unlit",
            "material.mix_shader",
            "material.surfacematerial",
            SEP,
            "material.gltf_pbr",
        ],
    ),
    (
        "Shader Input",
        [
            "material.constant",
            "material.randomfloat",
            "material.randomcolor",
            SEP,
            "material.position",
            "material.normal",
            "material.tangent",
            "material.bitangent",
            "material.texcoord",
            "material.geomcolor",
            "material.geompropvalue",
            SEP,
            "material.frame",
            "material.time",
        ],
    ),
    (
        "Texture",
        [
            (
                "Image",
                [
                    "material.image",
                    "material.tiledimage",
                    "material.hextiledimage",
                    "material.latlongimage",
                    "material.triplanarprojection",
                    SEP,
                    "material.gltf_image",
                    "material.gltf_colorimage",
                    "material.gltf_normalmap",
                    "material.gltf_anisotropy_image",
                    "material.gltf_iridescence_thickness",
                ],
            ),
            (
                "Noise",
                [
                    "material.noise2d",
                    "material.noise3d",
                    "material.fractal2d",
                    "material.fractal3d",
                    "material.cellnoise2d",
                    "material.cellnoise3d",
                    "material.worleynoise2d",
                    "material.worleynoise3d",
                    "material.unifiednoise2d",
                    "material.unifiednoise3d",
                ],
            ),
            (
                "Pattern",
                [
                    "material.checkerboard",
                    "material.grid",
                    "material.crosshatch",
                    "material.line",
                    "material.circle",
                    "material.hexagon",
                    "material.cloverleaf",
                    "material.tiledcircles",
                    "material.tiledhexagons",
                    "material.tiledcloverleafs",
                    "material.flake2d",
                    "material.flake3d",
                ],
            ),
            (
                "Ramp",
                [
                    "material.ramp",
                    "material.ramp4",
                    "material.ramplr",
                    "material.ramptb",
                    SEP,
                    "material.splitlr",
                    "material.splittb",
                ],
            ),
        ],
    ),
    (
        "Shader Colour",
        [
            "material.colorcorrect",
            "material.contrast",
            "material.saturate",
            "material.hsvadjust",
            "material.luminance",
            "material.range",
            SEP,
            "material.hsvtorgb",
            "material.rgbtohsv",
        ],
    ),
    (
        "Shader Vector",
        [
            "material.bump",
            "material.heighttonormal",
            "material.normalmap",
            "material.hextilednormalmap",
            SEP,
            "material.place2d",
            "material.rotate2d",
            "material.rotate3d",
            SEP,
            "material.transformnormal",
            "material.transformpoint",
            "material.transformvector",
        ],
    ),
    (
        "Compositing",
        [
            "material.over",
            "material.disjointover",
            "material.in",
            "material.out",
            "material.mask",
            "material.matte",
            "material.inside",
            "material.outside",
            SEP,
            "material.burn",
            "material.dodge",
            "material.overlay",
            SEP,
            "material.premult",
            "material.unpremult",
        ],
    ),
    (
        "Shader Utilities",
        [
            "material.safepower",
            "material.trianglewave",
            SEP,
            "material.extract",
            "material.switch",
            SEP,
            "material.blur",
        ],
    ),
]
