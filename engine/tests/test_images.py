"""Images as references (docs/graph/images/image-values.md#references): kept by their content in the
cache's `images/`, found by reference or path, served, and swept an hour after nothing uses them;
and Load Image, Image Info and Save Image (docs/graph/images/image-nodes.md#nodes)."""

import asyncio
import io
import json
import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import OUT, group, link, make_ops, node, sock, state, workflow
from PIL import Image
from test_files import run_root

from jig import default_registry, images, references, sharing, storage, types
from jig.app import create_app
from jig.cache import ResultCache
from jig.operations import Invalid, NotFound
from jig.paths import Paths


def picture(
    colour: str | tuple = "red", size: tuple[int, int] = (4, 3), kind: str = "PNG", mode="RGB"
) -> bytes:
    out = io.BytesIO()
    Image.new(mode, size, colour).save(out, kind)
    return out.getvalue()


def opened(path: Path) -> Image.Image:
    with Image.open(path) as found:
        found.load()
        return found


def client(tmp_path) -> TestClient:
    return TestClient(
        create_app(static_dir=tmp_path / "none", paths=Paths.under(tmp_path), log_stderr=False)
    )


def file_of(store: images.Images, ref: str) -> Path:
    path = store.find(images.image_id(ref) or "")
    assert path is not None
    return path


def aged(path, seconds: float) -> None:
    then = time.time() - seconds
    os.utime(path, (then, then))


def test_a_picture_is_kept_once_by_its_content(tmp_path):
    store = images.Images(tmp_path / "images", tmp_path / "resources")
    ref = store.put(picture())
    found = images.image_id(ref)
    assert found is not None and len(found) == 16
    assert store.put(picture()) == ref
    assert store.put(picture("blue")) != ref
    path = store.find(found)
    assert path is not None and path.suffix == ".png"
    assert store.put(picture(kind="JPEG")).startswith("image:")
    assert sorted(p.suffix for p in (tmp_path / "images").iterdir()) == [".jpg", ".png", ".png"]


def test_what_isnt_a_picture_is_refused(tmp_path, monkeypatch):
    store = images.Images(tmp_path / "images", tmp_path / "resources")
    with pytest.raises(images.NotAnImage, match="isn't a picture"):
        store.put(b"\x89PNG\r\n\x1a\n\0\0\0broken", "c.png")
    with pytest.raises(images.NotAnImage, match="isn't a picture"):
        store.put(b"plain text")
    # A small file that would unpack to more pixels than Pillow's limit.
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    with pytest.raises(images.NotAnImage, match="more pixels"):
        store.put(picture(size=(20, 10)))
    assert not (tmp_path / "images").exists()


def test_references_are_read_only_as_they_are_written():
    assert images.image_id("image:0123456789abcdef") == "0123456789abcdef"
    # Spaces around one are ignored, as a tensor's and a recipe's are.
    assert images.image_id(" image:0123456789abcdef\n") == "0123456789abcdef"
    for value in ("image:0123", "image:0123456789ABCDEF", "image:../../etc/passwd", "a.png"):
        assert images.image_id(value) is None
    text = '{"a": "image:0123456789abcdef", "b": ["image:fedcba9876543210"], "c": "image:0123"}'
    assert images.ids_in(text) == {"0123456789abcdef", "fedcba9876543210"}
    assert images.ids_in('"image:0123456789abcdef0"') == set()


def test_a_reference_is_found_in_the_cache_then_the_resources_then_a_chat(tmp_path):
    ops = make_ops(tmp_path)
    ref = ops.keep_image(picture())
    assert ops.image_file(ref).parent == tmp_path / "cache" / "images"
    kept = tmp_path / "data" / "images" / "00000000000000aa.webp"
    kept.parent.mkdir(parents=True)
    kept.write_bytes(picture(kind="WEBP"))
    assert ops.image_file("image:00000000000000aa") == kept
    chat = tmp_path / "data" / "chats" / "c1" / "images"
    chat.mkdir(parents=True)
    (chat / "00000000000000bb.png").write_bytes(picture())
    with pytest.raises(NotFound, match="is gone: run the node that made it again"):
        ops.image_file("image:00000000000000bb")
    assert ops.image_file("image:00000000000000bb", [chat]).parent == chat
    with pytest.raises(Invalid, match="isn't an image reference"):
        ops.image_file("image:nope")


def test_a_path_is_an_image(tmp_path):
    ops = make_ops(tmp_path)
    (tmp_path / "files").mkdir()
    (tmp_path / "files" / "a.png").write_bytes(picture())
    assert ops.image_file("a.png") == tmp_path / "files" / "a.png"
    ref = asyncio.run(ops.image_reference("a.png"))
    # Read into the cache, so a run's result doesn't change when the file does.
    (tmp_path / "files" / "a.png").write_bytes(picture("blue"))
    assert ops.image_file(ref).read_bytes() == picture()
    assert asyncio.run(ops.image_reference(ref)) == ref
    with pytest.raises(NotFound):
        ops.image_file("missing.png")
    (tmp_path / "files" / "b.txt").write_text("not a picture")
    with pytest.raises(Invalid, match="b.txt isn't a picture"):
        asyncio.run(ops.image_reference("b.txt"))
    assert types.can_convert("string", "image")


def test_the_sweep_keeps_what_is_used_and_what_is_new(tmp_path):
    store = images.Images(tmp_path / "images", tmp_path / "resources")
    old, used, new = (store.put(picture(c)) for c in ("red", "green", "blue"))
    paths = {ref: file_of(store, ref) for ref in (old, used, new)}
    for ref in (old, used):
        aged(paths[ref], images.KEEP_SECONDS + 60)
    # Writes left unfinished, as `files.writing` names them and as they were named before.
    for name in (".0123456789abcdef.png.x1y2.jig-tmp", "0123456789abcdef.png.1234abcd.tmp"):
        (tmp_path / "images" / name).write_bytes(b"unfinished")
        aged(tmp_path / "images" / name, images.KEEP_SECONDS + 60)
    assert store.sweep({images.image_id(used) or "", "0123456789abcdef"}) == 3
    assert sorted(p for p in (tmp_path / "images").iterdir()) == sorted([paths[used], paths[new]])
    # Used, it counts from now.
    assert paths[used].stat().st_mtime > time.time() - 60


def test_what_is_used_is_taken_as_the_sweep_deletes(tmp_path, monkeypatch):
    # F2br: a run that names an old image while the folder is read keeps it.
    store = images.Images(tmp_path / "images", tmp_path / "resources")
    named, left = (store.put(picture(c)) for c in ("red", "green"))
    for ref in (named, left):
        aged(file_of(store, ref), images.KEEP_SECONDS + 60)
    used: set[str] = set()
    scan = store._scan

    def scan_then_a_run_starts(cutoff):
        found = scan(cutoff)
        used.add(images.image_id(named) or "")
        return found

    monkeypatch.setattr(store, "_scan", scan_then_a_run_starts)
    assert asyncio.run(store.sweep_unused(lambda: used)) == 1
    assert [p.name for p in (tmp_path / "images").iterdir()] == [file_of(store, named).name]
    assert file_of(store, named).stat().st_mtime > time.time() - 60


def test_the_cache_and_the_kept_runs_keep_their_images(tmp_path, monkeypatch):
    cache = ResultCache()
    ref = "image:0123456789abcdef"
    cache.put("k", {"image": ref}, {})
    cache.put("other", {"value": 1}, {})
    assert cache.named("image:") == {"0123456789abcdef"}
    cache.discard("k")
    assert cache.named("image:") == set()

    c = client(tmp_path)
    ops = state(c).ops
    # The start-up sweep's loop would race the test's own sweeps: only the test sweeps here.
    sweep = ops.sweep_images

    async def idle() -> int:
        return 0

    monkeypatch.setattr(ops, "sweep_images", idle)
    made = ops.keep_image(picture())
    wf = workflow(
        {
            "root": group(
                [node("s", "input.string", values={"string": made}), OUT],
                [link("s", "string", "out", "r")],
                outputs=[sock("r", "image")],
            )
        }
    ).dump()
    with c:
        started = c.post("/api/run", json={"workflow": wf}).json()
        assert started["ok"], started
        run = ops.runs.get(started["run"])
        assert run is not None
        while not run.finished:
            time.sleep(0.01)
        found = images.image_id(made) or ""
        assert found in ops.images_in_use()
        path = ops.image_file(made)
        aged(path, images.KEEP_SECONDS + 60)
        assert c.portal is not None
        c.portal.call(sweep)
        assert path.is_file()
        # Used, its hour starts again; once the run is gone, nothing uses it.
        assert path.stat().st_mtime > time.time() - 60
        aged(path, images.KEEP_SECONDS + 60)
        ops.runs.clear_finished()
        c.portal.call(sweep)
        assert not path.exists()


def no_states(ops, monkeypatch) -> None:
    """The cache's sweep with no database: no zone state names anything
    (`test_zone_state.py` has one that does)."""

    async def none(prefix: str) -> set[str]:
        return set()

    monkeypatch.setattr(ops.zone_state, "naming", none)


def test_a_draft_keeps_its_pictures_in_the_layout_or_on_a_dashboard(tmp_path, monkeypatch):
    # A chat composer's pictures are kept with its area until they're sent (F2bp).
    ops = make_ops(tmp_path)
    no_states(ops, monkeypatch)
    drafted, widget, loose = (ops.keep_image(picture(c)) for c in ("red", "green", "blue"))
    chat = {"type": "chat", "spaces": {"chat": {"draft": "Look", "pictures": [drafted]}}}
    ops.paths.layout.parent.mkdir(parents=True, exist_ok=True)
    ops.paths.layout.write_text(json.dumps({"workspaces": [{"root": chat}]}))
    ops.paths.dashboards.mkdir(parents=True, exist_ok=True)
    board = {
        "placements": [{"source": "area", "area": {"spaces": {"chat": {"pictures": [widget]}}}}]
    }
    (ops.paths.dashboards / "d1.json").write_text(json.dumps(board))
    files = {ref: ops.image_file(ref) for ref in (drafted, widget, loose)}
    for path in files.values():
        aged(path, images.KEEP_SECONDS + 60)
    assert asyncio.run(ops.sweep_images()) == 1
    assert files[drafted].is_file() and files[widget].is_file()
    assert not files[loose].exists()
    # Sent or taken out, the draft names it no longer, and it goes an hour later.
    ops.paths.layout.write_text(json.dumps({"workspaces": [{"root": {"type": "chat"}}]}))
    aged(files[drafted], images.KEEP_SECONDS + 60)
    assert asyncio.run(ops.sweep_images()) == 1
    assert not files[drafted].exists() and files[widget].is_file()


def test_image_info_says_what_an_image_is(tmp_path):
    ops = make_ops(tmp_path)
    ref = ops.keep_image(picture(size=(5, 2)))
    assert asyncio.run(ops.image_info(ref)) == {
        "width": 5,
        "height": 2,
        "format": "png",
        "size": len(picture(size=(5, 2))),
        "has_transparency": False,
        "channels": "RGB",
        "depth": "8",
        "layers": [],
    }
    clear = ops.keep_image(picture((0, 0, 0, 0), mode="RGBA"))
    solid = ops.keep_image(picture((1, 2, 3, 255), mode="RGBA", kind="WEBP"))
    assert asyncio.run(ops.image_info(clear))["has_transparency"]
    got = asyncio.run(ops.image_info(solid))
    assert got["format"] == "webp" and not got["has_transparency"]
    assert asyncio.run(ops.image_info(clear))["channels"] == "RGBA"
    deep = asyncio.run(ops.image_info(ops.keep_image(picture((7,), mode="I;16"))))
    assert (deep["channels"], deep["depth"]) == ("Y", "16")
    # A photo taken on its side is as tall as it's shown.
    out = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.new("RGB", (6, 4), "red").save(out, "JPEG", exif=exif)
    turned = ops.keep_image(out.getvalue())
    got = asyncio.run(ops.image_info(turned))
    assert (got["width"], got["height"]) == (4, 6)
    path = asyncio.run(ops.save_image(turned, name="turned", format="png"))
    assert opened(path).size == (4, 6)


def test_save_image_writes_each_format(tmp_path):
    ops = make_ops(tmp_path)
    ref = ops.keep_image(picture((255, 0, 0, 0), mode="RGBA"))
    png = asyncio.run(ops.save_image(ref, "out", "shot.jpg"))
    assert png == tmp_path / "files" / "out" / "shot.png"
    assert png.read_bytes() == file_of(ops.images, ref).read_bytes()
    jpg = asyncio.run(ops.save_image(ref, "out", "shot", format="jpg", quality=95))
    assert jpg.name == "shot.jpg" and opened(jpg).mode == "RGB"
    # Transparent, against white.
    assert all(c > 240 for c in opened(jpg).getpixel((1, 1)))  # type: ignore[union-attr]
    webp = asyncio.run(ops.save_image(ref, "out", "shot.v2", format="webp"))
    assert webp.name == "shot.v2.webp" and opened(webp).mode == "RGBA"
    numbered = asyncio.run(ops.save_image(ref, "out", "shot", if_exists="number"))
    assert numbered.name == "shot.001.png"
    with pytest.raises(Invalid, match="If Exists is Error"):
        asyncio.run(ops.save_image(ref, "out", "shot", if_exists="error"))
    with pytest.raises(Invalid, match="Format is one of png, jpg, webp"):
        asyncio.run(ops.save_image(ref, "out", "shot", format="gif"))
    with pytest.raises(NotFound, match="is gone"):
        asyncio.run(ops.save_image("image:00000000000000cc", "out", "x"))


def test_the_image_nodes_load_describe_and_save(tmp_path):
    (tmp_path / "files").mkdir()
    (tmp_path / "files" / "a.bmp").write_bytes(picture(size=(7, 3), kind="BMP"))
    saved = {"image": "image", "path": "string", "width": "int", "format": "string"}
    out, _ = run_root(
        [
            node("load", "image.load", values={"path": "a.bmp"}),
            node("info", "image.info"),
            node("save", "image.save", values={"file": "b", "format": "webp"}),
        ],
        [
            link("load", "image", "info", "image"),
            link("load", "image", "save", "image"),
            link("save", "image", "out", "image"),
            link("save", "path", "out", "path"),
            link("load", "width", "out", "width"),
            link("info", "format", "out", "format"),
        ],
        [sock(k, t) for k, t in saved.items()],
        tmp_path,
    )
    assert images.image_id(out["image"]) is not None
    assert out["path"] == str(tmp_path / "files" / "b.webp")
    assert (out["width"], out["format"]) == (7, "bmp")
    nodes = default_registry().nodes
    assert not nodes["image.load"].cache and not nodes["image.info"].cache
    assert nodes["image.save"].side_effects


def test_save_as_saves_an_image_where_the_file_dialog_says(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    ref = ops.keep_image(picture())
    found = images.image_id(ref)
    target = tmp_path / "files" / "out" / "shot.png"
    res = c.post(
        f"/api/images/{found}/save", json={"path": str(target), "format": "jpg", "quality": 80}
    )
    assert res.status_code == 200, res.text
    assert res.json()["path"] == str(target.with_suffix(".jpg"))
    assert opened(target.with_suffix(".jpg")).format == "JPEG"
    res = c.post(f"/api/images/{found}/save", json={"path": "out/a", "format": "gif"})
    assert res.status_code == 400 and "Format is one of" in res.text
    assert c.post("/api/images/00000000000000ff/save", json={"path": "b"}).status_code == 404


def test_a_picture_copied_into_a_place_is_named_as_a_reference_is(tmp_path):
    # An agent's, a dashboard's, a chat's or the window's (`storage.copy_picture`): by its
    # content's id, written atomically; one copied before, with 12 characters, is still found.
    (tmp_path / "sky.png").write_bytes(picture("blue"))
    name = storage.copy_picture(tmp_path / "place", "background", tmp_path / "sky.png")
    assert name == f"background-{references.content_id(picture('blue'))}.png"
    assert [p.name for p in (tmp_path / "place").iterdir()] == [name]
    assert sharing.is_background(name)
    (tmp_path / "place" / "background-0123456789ab.png").write_bytes(picture())
    assert storage.picture_in(tmp_path / "place", "background-0123456789ab.png")
    assert sharing.is_background("background-0123456789ab.png")
