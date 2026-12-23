"""Barcode and Read Barcode (docs/graph/images/image-nodes.md#barcodes)."""

from ...barcodes import CORRECTED, ERROR_CORRECTION, FORMATS, LINEAR, MAX_SCALE
from ...node import Input, Node, Output, node
from .read import IMAGE


@node(
    "image.barcode",
    label="Barcode",
    category="Image",
    icon="lucide:qr-code",
    search=("qr code", "qr", "data matrix", "aztec", "pdf417", "ean", "upc", "code 128"),
)
class Barcode(Node):
    """A text as a barcode's picture: a QR code by default, or Micro QR, Data Matrix, Aztec,
    PDF417, Code 128, Code 39, Code 93, EAN-13, EAN-8, UPC-A, UPC-E, ITF or Codabar. Each format
    takes what it can hold: a QR code any text up to about 2,900 characters, EAN-13 12 or 13
    digits (the 13th its check digit, worked out when it's left off)."""

    text = Input(str, multiline=True, description="What the code holds: a link, a number, any text")
    format = Input(
        "enum",
        options=FORMATS,
        default="qr_code",
        description="The kind of code; most phones read QR codes",
    )
    error_correction = Input(
        "enum",
        options=ERROR_CORRECTION,
        default="m",
        description="How much of the code can be lost or covered and still read: Low about 7%, "
        "Medium 15%, Quartile 25%, High 30% (not Micro QR's); more makes it bigger",
        usage_by_menu=("format", list(CORRECTED)),
    )
    scale = Input(
        int,
        default=8,
        min=1,
        max=MAX_SCALE,
        description="Pixels for each module, the code's smallest square or bar; a linear "
        "code is 50 times as tall",
    )
    quiet_zone = Input(
        bool,
        default=True,
        description="The margin of background around the code that readers need to find it",
    )
    show_text = Input(
        bool,
        default=False,
        description="The text below the bars, as printed on products, from Scale 2",
        usage_by_menu=("format", list(LINEAR)),
    )
    colour = Input("colour", default="#000000ff", description="The code's colour")
    background = Input(
        "colour",
        default="#ffffffff",
        description="Behind the code; transparent leaves it out, for a PNG over something else",
    )
    image = Output("image")

    async def run(
        self,
        text: str,
        format: str,
        error_correction: str,
        scale: int,
        quiet_zone: bool,
        show_text: bool,
        colour: str,
        background: str,
    ) -> dict:
        ref = await self.ctx.ops.make_barcode(
            text,
            format,
            error_correction=error_correction,
            scale=scale,
            quiet_zone=quiet_zone,
            show_text=show_text,
            colour=colour,
            background=background,
        )
        return {"image": ref}


@node(
    "image.read_barcode",
    label="Read Barcode",
    category="Image",
    cache=False,
    icon="lucide:scan-barcode",
    search=("scan", "qr code", "decode", "ean", "upc", "data matrix"),
)
class ReadBarcode(Node):
    """The barcodes in a picture, in any direction, light on dark too. Text and Format are the
    first one's, empty when there's none; Codes is each one as an object: its text, its format
    (as Barcode's Format names it, or zxing's name in snake case for one Barcode doesn't make,
    such as rmqr_code or databar) and its box, x, y, width and height in pixels. A UPC-A's text
    has a 0 in front, the EAN-13 it is, and with Any its format is ean_13; a UPC-E's is given
    expanded, as its UPC-A."""

    image = Input("image", description=IMAGE)
    format = Input(
        "enum",
        options=[("any", "Any"), *FORMATS],
        default="any",
        description="Only codes of this format, or any",
    )
    text = Output(str, description="The first code's text")
    format_out = Output(str, id="format_found", name="Format", description="The first code's")
    codes = Output("json", description="Every code found: text, format and box")
    count = Output(int, description="How many were found")

    async def run(self, image: str, format: str) -> dict:
        found = await self.ctx.ops.read_barcodes(image, format, cause=self.ctx.cause)
        first = found[0] if found else {"text": "", "format": ""}
        return {
            "text": first["text"],
            "format_found": first["format"],
            "codes": found,
            "count": len(found),
        }
