"""EXR files (docs/graph/images/image-values.md#exr), read and written through `OpenEXR`, since
Pillow can't.

A file is single-part or multi-part, and a part's channels are grouped into layers by their
names' prefixes (`diffuse.R`, `diffuse.G`): a layer is named by its part's name and its prefix,
joined with a dot, and the channels with no prefix in an unnamed part are the file's own, the
layer with no name. Load Image keeps one layer of a file (`kept`), its channels named without
their prefix, so a reference is always one image.

A layer is shown as Blender's Standard view transform shows it (`picture`): its colour made
sRGB from linear and clipped, its alpha straightened (an EXR's is premultiplied), eight bits a
channel, as a Pillow image the rest of `images` takes as any other. `pixels` gives the viewer
its values as they are, in half floats.

Channels named R, G and B are its colour and A its alpha; Y alone is grey; any others (a
normal's X, Y and Z, a depth's Z) are shown as their first three, or one as grey.
"""

from __future__ import annotations

import io
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO

import numpy as np
import OpenEXR
from PIL import Image

from .messages import Said
from .srgb import to_srgb

MAGIC = b"\x76\x2f\x31\x01"
# Channels in the order a layer lists them: colour, alpha, grey (`ordered`).
_ORDER = {"R": 0, "G": 1, "B": 2, "A": 3, "Y": 4}
_DEPTHS = {np.dtype("float16"): "half", np.dtype("float32"): "float", np.dtype("uint32"): "32"}
# What Save Image writes an EXR as, Blender's choices and labels: the floats' depth and the
# compression (`written`).
DEPTHS = [("half", "Float (Half)"), ("float", "Float (Full)")]
COMPRESSIONS = [
    ("zip", "ZIP (lossless)"),
    ("piz", "PIZ (lossless)"),
    ("dwaa", "DWAA (lossy)"),
    ("none", "None"),
]
_FLOATS = {"half": np.float16, "float": np.float32}
_COMPRESSION = {
    "zip": OpenEXR.ZIP_COMPRESSION,
    "piz": OpenEXR.PIZ_COMPRESSION,
    "dwaa": OpenEXR.DWAA_COMPRESSION,
    "none": OpenEXR.NO_COMPRESSION,
}


class NotAnExr(Said, ValueError):
    pass


@dataclass
class Layer:
    """A layer's name, its channels' short names in order, and their pixels, each (height,
    width)."""

    name: str
    channels: list[str]
    planes: list[np.ndarray]

    @property
    def by_name(self) -> dict[str, np.ndarray]:
        return dict(zip(self.channels, self.planes, strict=True))

    @property
    def depth(self) -> str:
        """half, float or 32 (whole numbers): the widest of its channels'."""
        kinds = {_DEPTHS.get(p.dtype, "float") for p in self.planes}
        return next(d for d in ("float", "half", "32") if d in kinds)


def is_exr(source: Path | bytes) -> bool:
    if isinstance(source, bytes):
        return source[:4] == MAGIC
    try:
        with source.open("rb") as f:
            return f.read(4) == MAGIC
    except OSError:
        return False


def ordered(names: list[str]) -> list[str]:
    """Colour, alpha and grey first, the rest by name: a vector's X, Y and Z in order."""
    order = _ORDER if "X" not in names else {**_ORDER, "Y": 9}
    return sorted(names, key=lambda n: (order.get(n, 9), n))


def limit() -> int:
    """The most pixels a file may have: twice Pillow's limit, past which it refuses any picture."""
    limit = Image.MAX_IMAGE_PIXELS
    return limit * 2 if limit else 1 << 40


def _file(source: Path | bytes, name: str, limit: int, header_only: bool = False) -> Any:
    stream: Any = str(source) if isinstance(source, Path) else io.BytesIO(source)
    try:
        if not header_only:
            _file(source, name, limit, header_only=True)
        found = OpenEXR.File(stream, separate_channels=True, header_only=header_only)
    except NotAnExr:
        raise
    except Exception as e:  # OpenEXR raises RuntimeError and others for a broken file
        raise NotAnExr("{name} isn't an EXR JIG reads", name=name) from e
    if header_only:
        for part in found.parts:
            low, high = part.header["dataWindow"]
            if (int(high[0]) - int(low[0]) + 1) * (int(high[1]) - int(low[1]) + 1) > limit:
                raise NotAnExr("{name} has more pixels than JIG reads", name=name)
    return found


def layers(source: Path | bytes, name: str = "The file") -> list[Layer]:
    """Every layer of a file, in its parts' order, each part's unprefixed channels first. A
    channel sampled at less than every pixel (a luminance-chroma file's) is left out; a file of
    nothing else is refused."""
    found = _file(source, name, limit())
    out: list[Layer] = []
    for part in found.parts:
        groups: dict[str, dict[str, np.ndarray]] = {}
        for full, channel in part.channels.items():
            if channel.xSampling != 1 or channel.ySampling != 1:
                continue
            prefix, _, short = full.rpartition(".")
            groups.setdefault(prefix, {})[short] = channel.pixels
        for prefix in sorted(groups, key=lambda p: (p != "", p)):
            names = ordered(list(groups[prefix]))
            label = ".".join(x for x in (part.name() or "", prefix) if x)
            out.append(Layer(label, names, [groups[prefix][n] for n in names]))
    if not out:
        raise NotAnExr("{name} has no channels JIG reads", name=name)
    return out


def names_in(source: Path | bytes, name: str = "The file") -> list[str]:
    """Every layer's name, the unnamed one's empty, from a file's header alone, without reading
    its pixels; none for a file that isn't an EXR."""
    if not is_exr(source):
        return []
    out: list[str] = []
    for part in _file(source, name, limit(), header_only=True).parts:
        prefixes = {
            c.name.rpartition(".")[0]
            for c in part.header["channels"]
            if c.xSampling == 1 and c.ySampling == 1
        }
        for prefix in sorted(prefixes, key=lambda p: (p != "", p)):
            out.append(".".join(x for x in (part.name() or "", prefix) if x))
    return out


def layer_names(found: list[Layer]) -> list[str]:
    """What Load Image's Layer takes: every layer's name but the file's own, unnamed one."""
    return [x.name for x in found if x.name]


def chosen(found: list[Layer], layer: str, name: str = "The file") -> Layer:
    """A layer by its name; empty is the unnamed one, else the first."""
    for x in found:
        if x.name == layer:
            return x
    if not layer:
        return found[0]
    names = ", ".join(layer_names(found)) or "none but its own"
    raise NotAnExr(
        "{name} has no layer {layer}; its layers are {names}", name=name, layer=layer, names=names
    )


def kept(layer: Layer, extra: Mapping[str, Any] | None = None) -> bytes:
    """A layer as a single-part file of its own, its channels named without a prefix, as its
    pixels were stored (half, float), compressed as ZIP; `extra` attributes in its header (a
    model's mark, `provenance.exr_header`)."""
    return written(layer, extra=extra)


def written(
    layer: Layer,
    depth: str | None = None,
    compression: str = "zip",
    extra: Mapping[str, Any] | None = None,
) -> bytes:
    """A layer as a single-part file of its own, as `kept` keeps one, or as Save Image writes one:
    its floats at `depth` (a key of DEPTHS; whole numbers stay as they are) and compressed by
    `compression` (a key of COMPRESSIONS), with `extra` attributes in its header, written in the
    same pass."""
    if depth is not None and depth not in _FLOATS:
        raise ValueError(f"Depth is one of {', '.join(_FLOATS)}, not {depth!r}")
    if compression not in _COMPRESSION:
        raise ValueError(f"Compression is one of {', '.join(_COMPRESSION)}, not {compression!r}")
    header = {
        **(extra or {}),
        "compression": _COMPRESSION[compression],
        "type": OpenEXR.scanlineimage,
    }
    channels = {
        n: np.ascontiguousarray(
            p if depth is None or p.dtype.kind != "f" else p.astype(_FLOATS[depth])
        )
        for n, p in layer.by_name.items()
    }
    out = io.BytesIO()
    OpenEXR.File(header, channels).write(out)
    return out.getvalue()


def header(source: bytes | BinaryIO) -> dict[str, Any]:
    """A file's first part's header, its attributes by name, the pixels not read: of a stream,
    only its header is read."""
    stream = io.BytesIO(source) if isinstance(source, bytes) else source
    found = OpenEXR.File(stream, header_only=True)
    return dict(found.parts[0].header) if found.parts else {}


def with_header(data: bytes, extra: dict[str, str]) -> bytes:
    """A single-part file with `extra`'s attributes added to its header (generated media's mark,
    `provenance`); one of several parts is as it was."""
    found = _file(data, "The file", limit())
    if len(found.parts) != 1:
        return data
    part = found.parts[0]
    out = io.BytesIO()
    OpenEXR.File({**part.header, **extra}, part.channels).write(out)
    return out.getvalue()


def _shown(layer: Layer) -> tuple[list[np.ndarray], np.ndarray | None]:
    """The planes shown as colour (three, or one for grey) and the alpha, by their names."""
    by = layer.by_name
    alpha = by.get("A")
    if all(c in by for c in "RGB"):
        return [by["R"], by["G"], by["B"]], alpha
    if "Y" in by:
        return [by["Y"]], alpha
    rest = [p for n, p in by.items() if n != "A"] or layer.planes
    return (rest[:3] if len(rest) >= 3 else rest[:1]), alpha


def rgba(layer: Layer) -> np.ndarray:
    """A layer's values as shown, (height, width, 4) in float32, grey spread to colour and
    alpha 1 where it has none: premultiplied, as stored."""
    colour, alpha = _shown(layer)
    height, width = colour[0].shape
    out = np.empty((height, width, 4), np.float32)
    for i in range(3):
        out[..., i] = colour[i if len(colour) == 3 else 0]
    out[..., 3] = 1.0 if alpha is None else alpha
    return out


def transparent(layer: Layer) -> bool:
    alpha = layer.by_name.get("A")
    return alpha is not None and bool(np.nanmin(alpha) < 1)


def _srgb_table() -> np.ndarray:
    """Every half float's sRGB value in eight bits, Standard's transform, NaN as 0."""
    v = np.arange(1 << 16, dtype=np.uint16).view(np.float16).astype(np.float32)
    v = np.nan_to_num(np.clip(v, 0.0, 1.0), nan=0.0)
    return np.round(to_srgb(v) * 255).astype(np.uint8)


_SRGB = _srgb_table()


def standard(values: np.ndarray) -> np.ndarray:
    """Linear values as Standard shows them, sRGB in eight bits, clipped, NaN black."""
    v = np.clip(values.astype(np.float32), 0.0, 1.0)  # past 1 is 255, and a half ends at 65504
    return _SRGB[v.astype(np.float16).view(np.uint16)]


def picture(layer: Layer) -> Image.Image:
    """A layer as Standard shows it, eight bits a channel: RGB, or RGBA when it's transparent,
    or L for grey with no alpha. Its `format` is EXR, so `images` knows what it came from."""
    colour, alpha = _shown(layer)
    clear = transparent(layer)
    a = None if alpha is None else np.clip(alpha.astype(np.float32), 0.0, 1.0)
    planes = []
    for p in colour:
        v = p.astype(np.float32)
        if clear and a is not None:
            v = np.divide(v, a, out=np.zeros_like(v), where=a > 0)
        planes.append(standard(v))
    if clear and a is not None:
        planes = planes * 3 if len(planes) == 1 else planes
        planes.append(np.round(a * 255).astype(np.uint8))
        made = Image.fromarray(np.dstack(planes), "RGBA")
    elif len(planes) == 1:
        made = Image.fromarray(planes[0], "L")
    else:
        made = Image.fromarray(np.dstack(planes), "RGB")
    made.format = "EXR"
    return made


def pixels(path: Path) -> tuple[int, int, bytes]:
    """A file's width, height and its first layer's values as the viewer reads them: RGBA half
    floats, little-endian, row by row from the top, premultiplied as stored."""
    if not is_exr(path):
        raise NotAnExr("{name} isn't an EXR", name=path.name)
    layer = chosen(layers(path, path.name), "")
    height, width = layer.planes[0].shape
    return width, height, rgba(layer).astype("<f2").tobytes()
