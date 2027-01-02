"""Image resources in packages (docs/library/sharing/packages.md#image-resources): an export carries
those its documents name, a backup every one, and an import keeps each under its id, with its
record, only if it's what its id says."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import zipfile

from helpers import state, unzipped, uploaded
from test_agents import resources
from test_image_resources import photo
from test_import_export import client


def kept(c, data: bytes, name: str, catalogue: str | None = None) -> str:
    """An image resource kept here, its key."""
    ops = state(c).ops
    return asyncio.run(ops.import_image_bytes(data, name, catalogue))["key"]


def canvas(key: str) -> dict:
    picture = {"id": "n1", "kind": "picture", "image": key, "w": 320, "h": 240, "text": ""}
    return {"id": "ws_p", "name": "Board", "canvas": {"windows": [], "notes": [picture]}}


def test_an_export_carries_the_images_it_names(tmp_path):
    """A canvas's picture goes with its image and record, and its catalogue; one in the cache,
    or one nothing names, doesn't. Another install shows it, its name and catalogue kept."""
    c = client(tmp_path / "a")
    cat = state(c).ops.add_catalogue("Photos/Trips")
    key = kept(c, photo(), "Holiday", cat["id"])
    kept(c, photo((40, 20)), "Unused")
    ws = canvas(key)
    ws["canvas"]["notes"].append({"id": "n2", "kind": "picture", "image": "image:" + "b" * 16})
    pkg = unzipped(c.post("/api/export", json={"workspaces": [ws]}))
    found = key.removeprefix("image:")
    assert sorted(pkg["files"]) == [f"images/{found}.json", f"images/{found}.webp"]
    assert [x["path"] for x in pkg["contents"]["catalogues"]] == ["Photos", "Photos/Trips"]

    other = client(tmp_path / "b")
    seen = other.post("/api/import/inspect", json=uploaded(other, pkg["zip"])).json()
    assert seen["images"] == 1
    r = other.post(
        "/api/import", json={"allow_untrusted": True, **uploaded(other, pkg["zip"])}
    ).json()
    assert r["images"] == 1
    entry = state(other).ops.image_resource(key)
    assert entry["name"] == "Holiday" and entry["width"] == 2048
    cats = {x["id"]: x["path"] for x in state(other).ops.library.catalogues()}
    assert cats[entry["catalogue"]] == "Photos/Trips"
    # Here already: left as it is, its name too.
    state(other).ops.update_image(key, {"name": "Mine"})
    r = other.post(
        "/api/import",
        json={"allow_untrusted": True, **uploaded(other, pkg["zip"]), "conflict": "replace"},
    )
    assert r.json()["images"] == 0
    assert state(other).ops.image_resource(key)["name"] == "Mine"


def swapped(pkg: dict, webp: str, data: bytes, into: str | None = None) -> bytes:
    """A package's zip with `webp` holding `data` (at `into` if given), and its manifest made to
    match, as someone might."""
    into = into or webp
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(pkg["zip"])) as z, zipfile.ZipFile(out, "w") as w:
        for item in z.infolist():
            body = data if item.filename == webp else z.read(item)
            if item.filename == "manifest.json":
                manifest = json.loads(body)
                del manifest["entries"][webp]
                digest = hashlib.sha256(data).hexdigest()
                manifest["entries"][into] = {"size": len(data), "sha256": digest}
                body = json.dumps(manifest).encode()
            w.writestr(into if item.filename == webp else item.filename, body)
    return out.getvalue()


def test_an_image_that_isnt_what_its_id_says_isnt_kept(tmp_path):
    c = client(tmp_path / "a")
    key = kept(c, photo(), "Holiday")
    pkg = unzipped(c.post("/api/export", json={"workspaces": [canvas(key)]}))
    found = key.removeprefix("image:")
    webp = f"images/{found}.webp"
    with zipfile.ZipFile(io.BytesIO(pkg["zip"])) as z:
        changed = z.read(webp)[:-1] + b"!"
    other = client(tmp_path / "b")
    r = other.post(
        "/api/import",
        json={"allow_untrusted": True, **uploaded(other, swapped(pkg, webp, changed))},
    )
    assert r.status_code == 200, r.text
    assert r.json()["images"] == 0
    assert not state(other).ops.image_resources.has(found)


def test_an_image_not_kept_as_jig_keeps_one_isnt_kept(tmp_path):
    """A picture under its own content's id, but not cleaned (a JPEG with its camera's EXIF, too
    large), isn't kept: every image resource is a clean WebP."""
    c = client(tmp_path / "a")
    key = kept(c, photo(), "Holiday")
    pkg = unzipped(c.post("/api/export", json={"workspaces": [canvas(key)]}))
    raw = photo()
    raw_id = hashlib.sha256(raw).hexdigest()[: len(key.removeprefix("image:"))]
    webp = f"images/{key.removeprefix('image:')}.webp"
    other = client(tmp_path / "b")
    package = swapped(pkg, webp, raw, f"images/{raw_id}.webp")
    r = other.post("/api/import", json={"allow_untrusted": True, **uploaded(other, package)})
    assert r.status_code == 200, r.text
    assert r.json()["images"] == 0
    assert not state(other).ops.image_resources.has(raw_id)


def test_a_backup_carries_every_image(tmp_path):
    c = client(tmp_path / "a")
    key = kept(c, photo(), "Holiday")
    pkg = unzipped(c.post("/api/backup", json={"chats": False}))
    assert f"images/{key.removeprefix('image:')}.webp" in pkg["files"]


def test_a_page_naming_an_image_is_its_user_and_carries_it(tmp_path):
    """A Page's Image and a Card's background picture hold the resource's reference as it is
    (docs/editors/layout-editor/components/pictures.md#pictures), so the Page is its user and its
    export carries it, renamed or not."""
    c = client(tmp_path / "a")
    key = kept(c, photo(), "Hero")
    back = kept(c, photo((40, 20)), "Paper")
    s = lambda v: {"kind": "static", "value": v}  # noqa: E731
    page = {
        "type": "page",
        "name": "Home",
        "components": [
            {
                "id": "pic",
                "type": "image",
                "props": {"src": s(key), "alt": s("A field"), "blur": s(4)},
            },
            {
                "id": "card",
                "type": "card",
                "props": {"background": s("picture"), "background_picture": s(back)},
            },
        ],
    }
    layout = c.post("/api/layouts", json=page).json()["key"]
    state(c).ops.update_image(key, {"name": "Field"})
    users = {
        k: [(u["kind"], u["name"]) for u in v["users"]]
        for k, v in resources(c).items()
        if k in (key, back)
    }
    assert users == {key: [("layout", "Home")], back: [("layout", "Home")]}
    pkg = unzipped(c.post("/api/export", json={"items": [layout]}))
    found = sorted(f for f in pkg["files"] if f.startswith("images/") and f.endswith(".webp"))
    assert found == sorted(f"images/{k.removeprefix('image:')}.webp" for k in (key, back))
