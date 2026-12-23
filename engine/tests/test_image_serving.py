"""Images served to the editor (docs/graph/images/image-values.md#references): a reference's picture
by its id, and a thumbnail of it at a size for a grid, with what it is
(docs/editors/image-viewer.md)."""

import io
import time

from helpers import state
from PIL import Image
from test_images import aged, client, picture

from jig import images


def test_an_image_is_served_by_its_id(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    ref = ops.keep_image(picture())
    path = ops.image_file(ref)
    aged(path, 600)
    res = c.get(f"/api/images/{images.image_id(ref)}")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/png"
    assert "immutable" in res.headers["cache-control"]
    assert res.content == picture()
    # Shown, it's used.
    assert path.stat().st_mtime > time.time() - 60
    assert c.get("/api/images/00000000000000ff").status_code == 404
    # A chat that isn't there, or can't be, has no copy: the cache's is shown, or it's gone.
    for chat in ("c9", "..%2Fx", "a b"):
        assert c.get(f"/api/images/{images.image_id(ref)}?chat={chat}").status_code == 200
        assert c.get(f"/api/images/00000000000000ff?chat={chat}").status_code == 404
    assert c.get("/api/images/..%2F..%2Fdata").status_code in (400, 404)


def test_a_thumbnail_is_served_at_a_size(tmp_path):
    """A grid's tiles (the Image Viewer, F36a): the longer side at the size asked for, turned as
    its EXIF says, never enlarged; its info is Image Info's."""
    c = client(tmp_path)
    ops = state(c).ops
    out = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.new("RGB", (800, 400), "red").save(out, "JPEG", exif=exif)
    found = images.image_id(ops.keep_image(out.getvalue()))
    res = c.get(f"/api/images/{found}?size=128")
    assert res.status_code == 200 and res.headers["content-type"] == "image/webp"
    assert "immutable" in res.headers["cache-control"]
    with Image.open(io.BytesIO(res.content)) as small:
        assert small.size == (64, 128)
    tiny = images.image_id(ops.keep_image(picture((0, 0, 0, 0), mode="RGBA")))
    with Image.open(io.BytesIO(c.get(f"/api/images/{tiny}?size=512").content)) as small:
        assert small.size == (4, 3) and small.mode == "RGBA"
    assert c.get(f"/api/images/{found}?size=100").status_code == 400
    assert c.get("/api/images/00000000000000ff?size=64").status_code == 404
    info = c.get(f"/api/images/{found}/info").json()
    assert (info["width"], info["height"], info["format"]) == (400, 800, "jpg")
