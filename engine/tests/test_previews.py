"""Assets' preview pictures (docs/library/assets.md#previews): kept small and named by content,
named in an asset's metadata, Set Asset Preview, carried in packages and swept when unused."""

from __future__ import annotations

import base64
import hashlib
import io
import json

from helpers import OUT, link, node, sock, state, unzipped, uploaded
from PIL import Image
from test_agents import client
from test_assets import ADD_TEN, doc, grp, run, save
from test_images import picture

from jig.paths import Paths
from jig.sharing.kinds import JSON_VERSION


def ok(res):
    assert res.status_code == 200, res.text
    return res.json()


def listed(c, key: str) -> dict:
    return next(r for r in ok(c.get("/api/resources"))["resources"] if r["key"] == key)


def test_a_preview_is_kept_small_and_named_in_the_metadata(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("add", {"root": ADD_TEN}, "Add Ten"))
        (tmp_path / "files").mkdir(exist_ok=True)
        (tmp_path / "files" / "big.png").write_bytes(picture("blue", (2000, 1000)))
        name = ok(c.post("/api/previews", json={"path": "big.png"}))["preview"]
        assert name.startswith("preview-") and name.endswith(".webp")
        got = c.get(f"/api/previews/{name}")
        assert got.status_code == 200 and got.headers["content-type"] == "image/webp"
        with Image.open(io.BytesIO(got.content)) as shown:
            assert shown.size == (512, 256)
        # Generate Preview's drawing comes as bytes; the same picture is the same name.
        again = ok(c.post("/api/previews/upload", content=picture("blue", (2000, 1000))))
        assert again["preview"] == name
        assert c.post("/api/previews/upload", content=b"not a picture").status_code == 400
        assert c.get("/api/previews/..%2Fworkflows%2Fadd.json").status_code == 404

        # The metadata names it, and every listing shows it.
        meta = c.get("/api/workflows/add").json()["groups"]["root"]["asset"]
        ok(c.patch("/api/workflows/add/groups/root", json={"asset": {**meta, "preview": name}}))
        assert listed(c, "lib:add:root")["preview"] == name
        assets = ok(c.get("/api/assets"))["assets"]
        assert next(a for a in assets if a["key"] == "lib:add:root")["preview"] == name


def setting(c, key: str, path: str) -> dict:
    """Set Asset Preview run on `key`."""
    setter = grp(
        [node("s", "assets.set_preview", values={"asset": key, "path": path}), OUT],
        [link("s", "key", "out", "key")],
        outputs=[sock("key", "string", "Key")],
    )
    return run(c, doc("r", {"root": setter}))


def test_set_asset_preview_for_every_kind(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("add", {"root": ADD_TEN}, "Add Ten"))
        save(c, doc("plain", {"root": {**ADD_TEN, "asset": None}}, "Plain"))
        (tmp_path / "files").mkdir(exist_ok=True)
        (tmp_path / "files" / "p.png").write_bytes(picture("green", (40, 30)))
        skill = ok(c.post("/api/skills", json={"name": "Tidy", "instructions": "Sort."}))
        prompt = ok(c.post("/api/prompts", json={"name": "Greet", "template": "Hi."}))
        for key in ("lib:add:root", skill["key"], prompt["key"]):
            done = setting(c, key, "p.png")
            assert done["status"] == "succeeded", done
            assert listed(c, key)["preview"].startswith("preview-")
        # Description and the rest stay as they were.
        assert listed(c, "lib:add:root")["description"] == "Adds ten"
        assert listed(c, skill["key"])["description"] == ""

        # Empty takes it away; something that isn't an asset is refused.
        assert setting(c, prompt["key"], "")["status"] == "succeeded"
        assert listed(c, prompt["key"])["preview"] == ""
        done = setting(c, "lib:plain:root", "p.png")
        assert done["status"] == "failed" and "isn't an asset" in json.dumps(done)


def test_previews_travel_in_packages_and_unused_ones_are_swept(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("add", {"root": ADD_TEN}, "Add Ten"))
        a = ok(c.post("/api/previews/upload", content=picture("red", (40, 30))))["preview"]
        b = ok(c.post("/api/previews/upload", content=picture("navy", (40, 30))))["preview"]
        meta = c.get("/api/workflows/add").json()["groups"]["root"]["asset"]
        ok(c.patch("/api/workflows/add/groups/root", json={"asset": {**meta, "preview": a}}))
        pkg = unzipped(c.post("/api/export", json={"workflows": ["add"]}))
        assert set(pkg["files"]) == {f"library/previews/{a}"}

    previews = Paths.under(tmp_path).previews
    assert (previews / b).exists()
    # Starting again clears the one nothing names (kept only for undo).
    with client(tmp_path) as c:
        assert (previews / a).exists() and not (previews / b).exists()

    other = tmp_path / "other"
    with client(other) as c:
        ok(c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, pkg["zip"])}))
        assert (Paths.under(other).previews / a).exists()
        assert listed(c, "lib:add:root")["preview"] == a
        assert json.loads((Paths.under(other).workflows / "add.json").read_text())


def test_a_packages_pictures_never_replace_yours_and_are_what_their_names_say(tmp_path):
    """Pictures named by their content: one whose name is here is left as it is (the sign-in
    screen's background too), and one whose bytes don't hash to its name or aren't a picture
    isn't kept."""

    def named(slot: str, data: bytes, ext: str) -> str:
        return f"{slot}-{hashlib.sha256(data).hexdigest()[:16]}.{ext}"

    mine, theirs = picture("blue", (8, 8)), picture("red", (8, 8))
    webp = io.BytesIO()
    Image.new("RGB", (4, 4), "green").save(webp, "WEBP")
    not_a_picture = b"<svg onload=alert(1)>"
    # A camera's JPEG with more than one picture in it is Pillow's MPO, and a .jpg all the same.
    camera = io.BytesIO()
    first = Image.new("RGB", (8, 8), "orange")
    first.save(camera, "MPO", save_all=True, append_images=[Image.new("RGB", (8, 8), "pink")])
    with client(tmp_path) as c:
        p = state(c).ops.paths
        backgrounds, previews = p.backgrounds, p.previews
        backgrounds.mkdir(parents=True, exist_ok=True)
        previews.mkdir(parents=True, exist_ok=True)
        here = named("background", mine, "png")
        (backgrounds / here).write_bytes(mine)
        here_preview = named("preview", webp.getvalue(), "webp")
        (previews / here_preview).write_bytes(webp.getvalue())
        new = named("background", theirs, "png")
        files = {
            f"window/backgrounds/{here}": theirs,
            f"library/previews/{here_preview}": theirs,
            f"window/backgrounds/{new}": theirs,
            f"window/backgrounds/{named('background', b'other', 'png')}": mine,
            f"window/backgrounds/{named('background', not_a_picture, 'png')}": not_a_picture,
            f"window/backgrounds/{named('background', camera.getvalue(), 'jpg')}": (
                camera.getvalue()
            ),
        }
        pkg = {
            "format": "jig.package",
            "version": JSON_VERSION,
            "contents": {},
            "files": {k: base64.b64encode(v).decode() for k, v in files.items()},
        }
        done = ok(c.post("/api/import", json={"allow_untrusted": True, "data": pkg}))
        # The ones refused are said, not the one here already.
        said = {x["name"] for x in done["skipped"]}
        assert said == {
            named("background", b"other", "png"),
            named("background", not_a_picture, "png"),
        }
        assert (backgrounds / here).read_bytes() == mine
        assert (previews / here_preview).read_bytes() == webp.getvalue()
        jpg = named("background", camera.getvalue(), "jpg")
        assert sorted(f.name for f in backgrounds.iterdir()) == sorted([here, new, jpg])
