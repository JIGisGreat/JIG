"""Barcode and Read Barcode (docs/graph/images/image-nodes.md#barcodes): every format made and read
back, what a format can't hold said, and codes found in a picture as a camera would take one."""

import asyncio
import io

import pytest
from helpers import link, make_ops, node, sock
from PIL import Image
from test_files import run_root

from jig import barcodes, default_registry
from jig.operations import Invalid

# A text each format holds.
HELD = {
    "qr_code": "https://example.com/café",
    "micro_qr_code": "12345",
    "data_matrix": "Hello",
    "aztec": "Hello",
    "pdf417": "Hello",
    "code_128": "Hello 123",
    "code_39": "HELLO",
    "code_93": "HELLO",
    "ean_13": "5901234123457",
    "ean_8": "96385074",
    "upc_a": "036000291452",
    "upc_e": "01234565",
    "itf": "1234",
    "codabar": "A1234B",
}


def made(ops, text: str, format: str = "qr_code", **options) -> Image.Image:
    ref = asyncio.run(ops.make_barcode(text, format, **options))
    with Image.open(ops.image_file(ref)) as found:
        found.load()
        return found


def read(ops, picture: Image.Image, format: str = "any") -> list[dict]:
    out = io.BytesIO()
    picture.save(out, "PNG")
    return asyncio.run(ops.read_barcodes(ops.keep_image(out.getvalue()), format))


def test_every_format_is_made_and_read_back(tmp_path):
    ops = make_ops(tmp_path)
    assert [f for f, _ in barcodes.FORMATS] == list(HELD)
    for format, text in HELD.items():
        [code] = read(ops, made(ops, text, format), format)
        assert code["format"] == format
        # A UPC-A is read as the EAN-13 it is with a 0 in front, and a UPC-E expanded.
        expected = {"upc_a": "0" + text, "upc_e": "0012345000065"}.get(format, text)
        assert code["text"] == expected, format
    # Read as any format, a UPC-A is that EAN-13.
    assert read(ops, made(ops, HELD["upc_a"], "upc_a"))[0]["format"] == "ean_13"


def test_the_options_change_the_picture(tmp_path):
    ops = make_ops(tmp_path)
    # Two colours, as a palette.
    plain = made(ops, "Hello", scale=4)
    assert plain.mode == "P" and plain.convert("RGB").getpixel((0, 0)) == (255, 255, 255)
    assert made(ops, "Hello", scale=8).width == plain.width * 2
    assert made(ops, "Hello", scale=4, quiet_zone=False).width < plain.width
    longer = "https://example.com/a-longer-link"
    assert made(ops, longer, error_correction="h").width > made(ops, longer).width
    # A linear code 50 pixels tall for each of its scale, its text below it when asked (from
    # scale 2: at 1 it would be too small to read).
    assert made(ops, "Hello", "code_128", scale=1).height == 50
    assert made(ops, "Hello", "code_128", scale=2, show_text=True).height > 100
    # Colours, and a background left out.
    clear = made(ops, "Hello", colour="#204080ff", background="#00000000").convert("RGBA")
    assert clear.getpixel((0, 0)) == (0, 0, 0, 0)
    assert {c for _, c in clear.getcolors() or []} == {(0, 0, 0, 0), (32, 64, 128, 255)}
    assert read(ops, clear)[0]["text"] == "Hello"
    # A colour socket's short forms.
    short = made(ops, "Hello", colour="#f00", background="#fff8").convert("RGBA")
    assert {c for _, c in short.getcolors() or []} == {(255, 0, 0, 255), (255, 255, 255, 136)}


def test_what_a_format_cant_hold_is_said(tmp_path):
    ops = make_ops(tmp_path)
    for text, format, said in (
        ("abc", "ean_13", "EAN-13 can't hold that: Invalid character"),
        ("x" * 100, "micro_qr_code", "Micro QR Code can't hold that: Input length 100"),
        ("", "qr_code", "no text"),
        ("hi", "maxicode", "Format is one of qr_code"),
    ):
        with pytest.raises(Invalid, match=said):
            asyncio.run(ops.make_barcode(text, format))
    with pytest.raises(Invalid, match="Scale is 1 to 64, not 65"):
        asyncio.run(ops.make_barcode("hi", scale=65))
    with pytest.raises(Invalid, match="Error Correction is one of l, m, q, h, not 'x'"):
        asyncio.run(ops.make_barcode("hi", error_correction="x"))
    with pytest.raises(Invalid, match="level H not available$"):
        asyncio.run(ops.make_barcode("12345", "micro_qr_code", error_correction="h"))
    with pytest.raises(Invalid, match="Colour should be a colour"):
        asyncio.run(ops.make_barcode("hi", colour="black"))
    forms = "#rgb, #rgba, #rrggbb or #rrggbbaa"
    with pytest.raises(Invalid, match=f"^Background should be a colour, {forms}, not '#ff'$"):
        asyncio.run(ops.make_barcode("hi", background="#ff"))
    # Too big for JIG to keep at its Scale, refused before it's drawn, with the Scale that fits.
    full = "x" * 2900
    with pytest.raises(Invalid, match="^QR Code is too big to keep at Scale 64: try 51 or less$"):
        asyncio.run(ops.make_barcode(full, error_correction="l", scale=64))
    assert made(ops, full, error_correction="l", scale=51).width == 9435
    with pytest.raises(Invalid, match="^Code 128 is too big to keep at Scale 40: try 36 or less$"):
        asyncio.run(ops.make_barcode("x" * 100, "code_128", scale=40, show_text=True))


def test_codes_are_found_in_a_picture_as_a_camera_takes_one(tmp_path):
    ops = make_ops(tmp_path)
    # Two codes on a grey page, one turned on its side, light on dark.
    page = Image.new("RGB", (900, 700), (200, 200, 200))
    page.paste(made(ops, "first", scale=6).convert("RGB"), (40, 60))
    turned = made(ops, "second", "data_matrix", scale=6).convert("RGB").rotate(90, expand=True)
    page.paste(Image.eval(turned, lambda v: 255 - v), (500, 300))
    found = {c["text"]: c for c in read(ops, page)}
    assert set(found) == {"first", "second"}
    assert found["second"]["format"] == "data_matrix"
    box = found["first"]["box"]
    assert 40 < box["x"] < 120 and 60 < box["y"] < 140 and box["width"] > 100
    # Only the format asked for.
    assert [c["text"] for c in read(ops, page, "qr_code")] == ["first"]
    # None at all is no error.
    assert read(ops, Image.new("L", (50, 50), 128)) == []
    with pytest.raises(Invalid, match="Format is any or one of"):
        read(ops, page, "maxicode")
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "notes.txt").write_text("not a picture")
    with pytest.raises(Invalid, match="isn't a picture"):
        asyncio.run(ops.read_barcodes("notes.txt"))
    # A picture Pillow opens but JIG doesn't read (an EPS would run Ghostscript) is refused.
    eps = "%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 10 10\n%%EndComments\nshowpage\n"
    (tmp_path / "files" / "code.eps").write_text(eps)
    with pytest.raises(Invalid, match="code.eps is EPS, which JIG doesn't read"):
        asyncio.run(ops.read_barcodes("code.eps"))


def test_a_transparent_picture_is_read_on_white(tmp_path):
    ops = make_ops(tmp_path)
    code = made(ops, "on nothing", scale=4).convert("L")
    # Dark modules on nothing at all: a palette's transparent entry, and alpha.
    ink = Image.eval(code, lambda v: 0 if v < 128 else 1)
    palette = ink.convert("P")
    palette.putpalette([0, 0, 0, 0, 0, 0])
    palette.info["transparency"] = 1
    alpha = Image.merge("LA", (Image.new("L", code.size, 0), Image.eval(code, lambda v: 255 - v)))
    # Half see-through ink on a fully clear page: the ink still darker than the white under it.
    half = Image.new("RGBA", code.size, (0, 0, 0, 0))
    half.paste((0, 0, 0, 128), mask=Image.eval(code, lambda v: 255 - v))
    for picture in (palette, alpha, half):
        assert [c["text"] for c in read(ops, picture)] == ["on nothing"]
    assert barcodes._flattened(half).getextrema() == (127, 255)


def test_a_photo_is_read_as_its_exif_turns_it(tmp_path):
    ops = make_ops(tmp_path)
    # A code at the top left of a wide picture, stored turned: its EXIF says to turn it back.
    page = Image.new("L", (600, 300), 255)
    page.paste(made(ops, "turned", scale=4).convert("L"), (10, 10))
    stored = page.transpose(Image.Transpose.ROTATE_90)
    exif = Image.Exif()
    exif[0x0112] = 6  # turn 90 degrees clockwise to show
    out = io.BytesIO()
    stored.save(out, "JPEG", exif=exif.tobytes(), quality=95)
    [code] = asyncio.run(ops.read_barcodes(ops.keep_image(out.getvalue())))
    assert code["text"] == "turned" and code["box"]["x"] < 60 and code["box"]["y"] < 60


def test_the_nodes_make_a_code_and_read_it(tmp_path):
    (tmp_path / "files").mkdir()
    out, _ = run_root(
        [
            node("make", "image.barcode", values={"text": "JIG", "format": "aztec"}),
            node("read", "image.read_barcode"),
            node("none", "image.read_barcode", values={"format": "ean_13"}),
        ],
        [
            link("make", "image", "read", "image"),
            link("make", "image", "none", "image"),
            link("read", "text", "out", "text"),
            link("read", "format_found", "out", "format"),
            link("read", "count", "out", "count"),
            link("none", "count", "out", "none"),
            link("none", "text", "out", "nothing"),
        ],
        [
            sock("text", "string"),
            sock("format", "string"),
            sock("count", "int"),
            sock("none", "int"),
            sock("nothing", "string"),
        ],
        tmp_path,
    )
    assert out == {"text": "JIG", "format": "aztec", "count": 1, "none": 0, "nothing": ""}
    nodes = default_registry().nodes
    assert nodes["image.barcode"].cache and not nodes["image.read_barcode"].cache
