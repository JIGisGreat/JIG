"""Pictures browsers don't show (TIFF): a chat's composer keeps one as a PNG of it
(docs/editors/chat/composer.md#pictures), while Load Image keeps the file as it is, and one that's
kept is served as a PNG of it (docs/graph/images/image-values.md#references)."""

import asyncio
import io

from helpers import state
from PIL import Image
from test_images import client, opened, picture

from jig import images


def tiff(picture: Image.Image, **options) -> bytes:
    out = io.BytesIO()
    picture.save(out, "TIFF", **options)
    return out.getvalue()


def test_a_chat_keeps_a_picture_browsers_dont_show_as_a_png(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops

    def kept(data: bytes, shown: bool = True) -> tuple[dict, Image.Image]:
        res = c.post(f"/api/images?name=a.tiff&shown={str(shown).lower()}", content=data)
        assert res.status_code == 200, res.text
        got = res.json()
        return got, opened(ops.image_file(got["ref"]))

    got, png = kept(tiff(Image.new("RGB", (4, 3), "red")))
    assert got["format"] == "png" and png.format == "PNG"
    assert png.mode == "RGB" and png.getpixel((0, 0)) == (255, 0, 0)
    # CMYK as RGB; transparency kept; 16-bit grey scaled to 8 bits rather than clipped to white.
    _, png = kept(tiff(Image.new("CMYK", (2, 2), (0, 255, 255, 0))))
    assert png.mode == "RGB" and png.getpixel((0, 0)) == (255, 0, 0)
    got, png = kept(tiff(Image.new("RGBA", (2, 2), (0, 0, 255, 0))))
    assert png.mode == "RGBA" and got["has_transparency"]
    grey = Image.new("I;16", (2, 1))
    grey.putpixel((0, 0), 32768)
    _, png = kept(tiff(grey))
    assert png.mode == "L" and png.getpixel((0, 0)) == 128
    # Turned as it says, and only its first page.
    _, png = kept(tiff(Image.new("RGB", (6, 4), "red"), tiffinfo={0x0112: 6}))
    assert png.size == (4, 6)
    pages = [Image.new("RGB", (2, 2), colour) for colour in ("red", "blue")]
    _, png = kept(tiff(pages[0], save_all=True, append_images=pages[1:]))
    assert png.getpixel((0, 0)) == (255, 0, 0)
    # A picture browsers show is kept as it is, and without `shown` a TIFF is too.
    assert kept(picture())[0]["ref"] == ops.keep_image(picture())
    got, kept_tiff = kept(tiff(Image.new("RGB", (4, 3), "red")), shown=False)
    assert got["format"] == "tiff" and kept_tiff.format == "TIFF"


def test_a_tiff_attached_from_the_files_is_a_png_but_load_image_keeps_it(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "scan.tif").write_bytes(tiff(Image.new("RGB", (4, 3), "red")))
    res = c.post("/api/images/load", json={"path": "scan.tif", "shown": True})
    assert res.status_code == 200, res.text
    assert res.json()["format"] == "png"
    assert ops.image_file(res.json()["ref"]).suffix == ".png"
    ref, info = asyncio.run(ops.load_image("scan.tif"))
    assert info["format"] == "tiff" and ops.image_file(ref).suffix == ".tiff"
    assert images.image_id(ref) != images.image_id(res.json()["ref"])


def test_a_tiff_is_served_as_a_png_of_it(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    ref = ops.keep_image(tiff(Image.new("RGB", (6, 4), "red"), tiffinfo={0x0112: 6}))
    assert ops.image_file(ref).suffix == ".tiff"
    res = c.get(f"/api/images/{images.image_id(ref)}")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/png"
    assert "immutable" in res.headers["cache-control"]
    with Image.open(io.BytesIO(res.content)) as shown:
        assert shown.format == "PNG" and shown.size == (4, 6)
    # The file is still the TIFF, as Save As and a model read it.
    assert ops.image_file(ref).suffix == ".tiff"
    # One that isn't a picture after all is an error, not a broken PNG.
    ops.image_file(ref).write_bytes(b"not a picture")
    assert c.get(f"/api/images/{images.image_id(ref)}").status_code == 400
