"""Barcodes (docs/graph/images/image-nodes.md#barcodes): a text made into a code's picture, and the
codes a picture holds read back, on zxing-cpp.

A format's id is its name in snake case (`qr_code`, `code_128`, `ean_13`), written out here so a
new zxing can't rename one, and a code Read Barcode finds in a format Barcode doesn't make (rMQR,
DataBar, MaxiCode) is named the same way from zxing's name. A picture is made as a two-colour PNG,
black on white unless the colours say otherwise, with the quiet zone a reader needs around it, and
one too big for JIG to keep is refused before it's drawn. One read is checked as `images` checks
every picture, a format JIG doesn't read refused, turned as its EXIF says, and its transparent
parts read as white, so a dark code on nothing is found."""

from __future__ import annotations

import io
import math
import re
from pathlib import Path
from typing import Any

import zxingcpp
from PIL import Image, ImageOps

from .images import opened
from .messages import Said
from .types import colour_channels

_F = zxingcpp.BarcodeFormat
# What Barcode makes, in its menu's order, the 2D codes then the linear ones: each one's id, label
# and zxing's format. The ids are saved in workflows, so they never change.
MADE = (
    ("qr_code", "QR Code", _F.QRCode),
    ("micro_qr_code", "Micro QR Code", _F.MicroQRCode),
    ("data_matrix", "Data Matrix", _F.DataMatrix),
    ("aztec", "Aztec", _F.Aztec),
    ("pdf417", "PDF417", _F.PDF417),
    ("code_128", "Code 128", _F.Code128),
    ("code_39", "Code 39", _F.Code39),
    ("code_93", "Code 93", _F.Code93),
    ("ean_13", "EAN-13", _F.EAN13),
    ("ean_8", "EAN-8", _F.EAN8),
    ("upc_a", "UPC-A", _F.UPCA),
    ("upc_e", "UPC-E", _F.UPCE),
    ("itf", "ITF", _F.ITF),
    ("codabar", "Codabar", _F.Codabar),
)
BY_ID = {id: format for id, _, format in MADE}
FORMATS = [(id, label) for id, label, _ in MADE]
_LABEL = dict(FORMATS)
_ID = {format: id for id, _, format in MADE}
# What the formats with error correction take: the share of the code that can be lost and
# still read, about 7, 15, 25 and 30 percent. Micro QR has no H.
ERROR_CORRECTION = [("l", "Low"), ("m", "Medium"), ("q", "Quartile"), ("h", "High")]
CORRECTED = ("qr_code", "micro_qr_code")
# Pixels for each module, at most, as long as the picture fits in what JIG keeps (Pillow's
# limit, about 89 megapixels): a QR code holding all it can fits up to Scale 51, 9,435 pixels
# square, and a long Code 128 at far less.
MAX_SCALE = 64
# The height a linear code's text adds below its bars, for each of its scale.
_TEXT_HEIGHT = 8
# The linear codes, which can show their text below the bars.
LINEAR = (
    "code_128",
    "code_39",
    "code_93",
    "ean_13",
    "ean_8",
    "upc_a",
    "upc_e",
    "itf",
    "codabar",
)


class BarcodeError(Said, ValueError):
    pass


def format_id(format: Any) -> str:
    """A format's id: Barcode's own for one it makes, otherwise zxing's name in snake case (rMQR
    Code is `rmqr_code`)."""
    return _ID.get(format) or re.sub(r"[^a-z0-9]+", "_", str(format).lower()).strip("_")


def _rgba(colour: str, name: str) -> tuple[int, int, int, int]:
    """A colour's channels, as a colour socket takes it."""
    channels = colour_channels(colour)
    if channels is None:
        forms = "#rgb, #rgba, #rrggbb or #rrggbbaa"
        raise BarcodeError(
            "{name} should be a colour, {forms}, not {colour}",
            name=name,
            forms=forms,
            colour=repr(colour),
        )
    return channels


def make(
    text: str,
    format: str = "qr_code",
    *,
    error_correction: str = "m",
    scale: int = 8,
    quiet_zone: bool = True,
    show_text: bool = False,
    colour: str = "#000000ff",
    background: str = "#ffffffff",
) -> bytes:
    """A code holding `text`, as a PNG's bytes: each module (its smallest square or bar)
    `scale` pixels, a linear code 50 pixels tall at scale 1 and its text below it with
    `show_text`."""
    kind = BY_ID.get(format)
    if kind is None:
        raise BarcodeError(
            "Format is one of {formats}, not {format}",
            formats=", ".join(BY_ID),
            format=repr(format),
        )
    if not text:
        raise BarcodeError("There's no text to make a code of")
    if not 1 <= scale <= MAX_SCALE:
        raise BarcodeError("Scale is 1 to {most}, not {scale}", most=MAX_SCALE, scale=scale)
    options: dict[str, Any] = {}
    if format in CORRECTED:
        if error_correction not in dict(ERROR_CORRECTION):
            levels = ", ".join(dict(ERROR_CORRECTION))
            raise BarcodeError(
                "Error Correction is one of {levels}, not {error_correction}",
                levels=levels,
                error_correction=repr(error_correction),
            )
        options["ec_level"] = error_correction.upper()
    ink, paper = _rgba(colour, "Colour"), _rgba(background, "Background")
    label = show_text and format in LINEAR
    try:
        code = zxingcpp.create_barcode(text, kind, **options)
    except (ValueError, RuntimeError) as e:  # zxing says what the text or format can't take
        raise BarcodeError(
            "{kind} can't hold that: {said}", kind=_LABEL[format], said=_said(e)
        ) from e
    _fits(code, format, scale, quiet_zone, label)
    drawn = code.to_image(scale=scale, add_hrt=label, add_quiet_zones=quiet_zone)
    grey = Image.fromarray(drawn)
    # zxing draws only black and white, so the picture is two colours: a palette's 0 the code's
    # and 1 the background's, a byte a pixel where RGBA would take four.
    picture = grey.point([0] * 128 + [1] * 128)
    if ink[3] == 255 and paper[3] == 255:
        picture.putpalette([*ink[:3], *paper[:3]], "RGB")
    else:
        picture.putpalette([*ink, *paper], "RGBA")
    out = io.BytesIO()
    picture.save(out, "PNG", optimize=True)
    return out.getvalue()


def _fits(code: Any, format: str, scale: int, quiet_zone: bool, label: bool) -> None:
    """Refuses a code whose picture at `scale` would have more pixels than JIG keeps, before
    it's drawn, saying the Scale that fits: its size is its size at Scale 1 times the scale."""
    limit = Image.MAX_IMAGE_PIXELS
    if not limit:
        return
    height, width = code.to_image(scale=1, add_hrt=False, add_quiet_zones=quiet_zone).shape
    height += _TEXT_HEIGHT if label else 0
    if width * height * scale * scale <= limit:
        return
    fits = math.isqrt(limit // (width * height))
    said = f"try {fits} or less" if fits else "make it hold less"
    raise BarcodeError(
        "{kind} is too big to keep at Scale {scale}: {said}",
        kind=_LABEL[format],
        scale=scale,
        said=said,
    )


def _said(e: Exception) -> str:
    """zxing's message without its error number: `Error 566: … (retval: 8)`."""
    said = re.sub(r"^Error \d+:\s*", "", str(e)).strip()
    return re.sub(r"\s*\(retval: \d+\)$", "", said) or "it gave no reason"


def read(path: Path, format: str = "any") -> list[dict[str, Any]]:
    """The codes in a picture, in the order zxing finds them: each one's text, its format's id,
    and the box around it in pixels (left, top, width and height)."""
    formats = _F.All if format == "any" else BY_ID.get(format)
    if formats is None:
        raise BarcodeError(
            "Format is any or one of {formats}, not {format}",
            formats=", ".join(BY_ID),
            format=repr(format),
        )
    with opened(path, path.name) as picture:
        flat = _flattened(ImageOps.exif_transpose(picture))
    found = zxingcpp.read_barcodes(flat, formats=zxingcpp.BarcodeFormats(formats))
    return [_code(c) for c in found]


def _flattened(picture: Image.Image) -> Image.Image:
    """A picture as greys, its transparent parts white: its greys pasted on white through its
    alpha, a byte a pixel each, where RGBA copies would take four."""
    clear = ("RGBA", "LA", "PA")
    if picture.mode not in clear and "transparency" in picture.info:
        picture = picture.convert("LA")
    if picture.mode not in clear:
        return picture.convert("L")
    flat = Image.new("L", picture.size, 255)
    flat.paste(picture.convert("L"), mask=picture.getchannel("A"))
    return flat


def _code(found: Any) -> dict[str, Any]:
    p = found.position
    xs = [p.top_left.x, p.top_right.x, p.bottom_right.x, p.bottom_left.x]
    ys = [p.top_left.y, p.top_right.y, p.bottom_right.y, p.bottom_left.y]
    return {
        "text": found.text,
        "format": format_id(found.format),
        "box": {
            "x": min(xs),
            "y": min(ys),
            "width": max(xs) - min(xs) + 1,
            "height": max(ys) - min(ys) + 1,
        },
    }
