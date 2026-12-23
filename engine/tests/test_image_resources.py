"""Images as resources (docs/graph/images/image-values.md#images-as-resources): imported cleaned up,
listed with the other resources, changed, filed, deleted and brought back, and their nodes."""

import io

import pytest
from helpers import link, node, sock, state
from PIL import Image
from test_agents import make_agent, resources, save
from test_files import run_root
from test_images import client, picture

from jig import image_resources, images
from jig.document import Asset
from jig.operations import Invalid


def webp(data: bytes) -> Image.Image:
    with Image.open(io.BytesIO(data)) as found:
        found.load()
        return found


def photo(size=(3000, 1000), orientation: int | None = None, icc: bool = False) -> bytes:
    """A JPEG with EXIF (a camera's name, and an orientation if given) and maybe a profile."""
    from PIL import ImageCms

    out = io.BytesIO()
    exif = Image.Exif()
    exif[0x0110] = "Camera"
    if orientation:
        exif[0x0112] = orientation
    extra = {}
    if icc:
        extra["icc_profile"] = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    Image.new("RGB", size, "blue").save(out, "JPEG", exif=exif, **extra)
    return out.getvalue()


def test_a_picture_is_cleaned_up_as_it_is_kept():
    kept = webp(image_resources.clean(photo(orientation=6, icc=True)))
    assert kept.format == "WEBP"
    # Turned a quarter as its EXIF says, then scaled to fit 2,048 on its longer side.
    assert kept.size == (683, 2048)
    assert not any(kept.info.get(k) for k in ("exif", "icc_profile", "xmp"))
    clear = picture((255, 0, 0, 0), size=(40, 20), mode="RGBA")
    small = webp(image_resources.clean(clear))
    assert small.size == (40, 20) and small.mode == "RGBA"
    assert webp(image_resources.clean(picture(size=(40, 20)))).mode == "RGB"


def test_a_clean_picture_is_kept_as_it_is():
    once = image_resources.clean(photo())
    assert image_resources.clean(once) == once


def test_an_image_is_imported_listed_changed_and_filed(tmp_path):
    c = client(tmp_path)
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "holiday.jpg").write_bytes(photo())
    res = c.post("/api/resources/images", json={"value": "holiday.jpg"})
    assert res.status_code == 200, res.text
    found = res.json()
    assert found["name"] == "holiday" and found["type"] == "image" and not found["asset"]
    assert (found["width"], found["height"]) == (2048, 683)
    key = found["key"]
    path = tmp_path / "data" / "images" / f"{images.image_id(key)}.webp"
    assert path.is_file()
    # The same picture again is the one there; a name given renames it.
    again = c.post("/api/resources/images", json={"value": "holiday.jpg"}).json()
    assert again["key"] == key and again["name"] == "holiday"
    again = c.post("/api/resources/images", json={"value": key, "name": "Beach"}).json()
    assert again["key"] == key and again["name"] == "Beach"
    # Listed with every resource, and as images.
    listed = {r["key"]: r for r in c.get("/api/resources").json()["resources"]}
    assert listed[key]["users"] == [] and listed[key]["name"] == "Beach"
    assert [i["key"] for i in c.get("/api/resources/images").json()["images"]] == [key]
    # Its reference is an image an Image socket takes, served as any is.
    assert c.get(f"/api/images/{images.image_id(key)}").status_code == 200
    thumb = c.get(f"/api/resources/images/{images.image_id(key)}/thumbnail")
    assert thumb.status_code == 200 and max(webp(thumb.content).size) == 256
    res = c.patch(f"/api/resources/images/{images.image_id(key)}", json={"description": "Sand"})
    assert res.json()["description"] == "Sand" and res.json()["name"] == "Beach"
    cat = c.post("/api/catalogues", json={"path": "Pictures"}).json()["catalogue"]["id"]
    res = c.put("/api/resources/catalogue", json={"key": key, "catalogue": cat})
    assert res.status_code == 200, res.text
    assert c.get("/api/resources/images").json()["images"][0]["catalogue"] == cat
    # Not an asset, and never nameless.
    with pytest.raises(Invalid, match="isn't an asset"):
        state(c).ops.set_asset(key, Asset())
    res = c.patch(f"/api/resources/images/{images.image_id(key)}", json={"name": " "})
    assert res.status_code == 400


def test_a_dropped_picture_is_imported_and_what_isnt_one_refused(tmp_path):
    c = client(tmp_path)
    res = c.post("/api/resources/images/upload?name=Logo", content=picture(size=(9, 9)))
    assert res.status_code == 200, res.text
    assert res.json()["name"] == "Logo" and res.json()["width"] == 9
    res = c.post("/api/resources/images/upload?name=Notes", content=b"not a picture")
    assert res.status_code == 400
    assert c.delete("/api/resources/images/00000000000000ff").status_code == 404


def test_a_deleted_image_comes_back_with_its_key(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    key = c.post("/api/resources/images/upload?name=Logo", content=photo()).json()["key"]
    found = images.image_id(key)
    assert c.delete(f"/api/resources/images/{found}").json()["key"] == key
    assert c.get("/api/resources/images").json()["images"] == []
    # Its picture is in the cache a while, so its reference works and undo imports it again.
    assert ops.images.find(found or "") == ops.images.folder / f"{found}.webp"
    back = c.post("/api/resources/images", json={"value": key, "name": "Logo"}).json()
    assert back["key"] == key and back["name"] == "Logo"


def test_the_image_resource_nodes(tmp_path):
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "a.png").write_bytes(picture(size=(5, 4)))
    out, _ = run_root(
        [
            node("imp", "library.import_image", values={"image": "a.png", "name": "Dot"}),
            node("upd", "library.update_image", values={"description": "A dot"}),
            node("info", "image.info"),
        ],
        [
            link("imp", "kept", "upd", "image"),
            link("imp", "kept", "info", "image"),
            link("upd", "key", "out", "key"),
            link("info", "width", "out", "width"),
        ],
        [sock("key", "string"), sock("width", "int")],
        tmp_path,
    )
    assert out["width"] == 5 and images.image_id(out["key"]) is not None
    out, _ = run_root(
        [node("del", "library.delete_image", values={"image": out["key"]})],
        [link("del", "key", "out", "key")],
        [sock("key", "string")],
        tmp_path,
    )
    assert not list((tmp_path / "data" / "images").glob("*.json"))


def test_a_resource_is_a_picture_anywhere_one_is_picked(tmp_path):
    c = client(tmp_path)
    key = c.post("/api/resources/images/upload?name=Logo", content=photo()).json()["key"]
    found = images.image_id(key)
    aid = make_agent(c)["id"]
    res = c.put(f"/api/agents/{aid}/pictures/avatar", json={"path": key})
    assert res.status_code == 200, res.text
    avatar = res.json()["avatar"]
    assert avatar.startswith("avatar-") and avatar.endswith(".webp")
    board = c.post("/api/dashboards", json={"name": "Home"}).json()["key"]
    res = c.put(f"/api/dashboards/{board}/picture", json={"path": key})
    assert res.status_code == 200, res.text
    assert res.json()["background"]["picture"].endswith(".webp")
    window = c.post("/api/backgrounds", json={"path": key}).json()["picture"]
    # Copied, so deleting the resource leaves them as they are.
    c.delete(f"/api/resources/images/{found}")
    assert c.get(f"/api/agents/{aid}/pictures/{avatar}").status_code == 200
    assert c.get(f"/api/backgrounds/{window}").status_code == 200
    gone = c.put(f"/api/agents/{aid}/pictures/avatar", json={"path": "image:00000000000000ff"})
    assert gone.status_code == 404


def test_a_workflow_naming_an_image_is_its_user(tmp_path):
    """An Image socket holds the reference as it is, so deleting the image would break it."""
    c = client(tmp_path)
    key = c.post("/api/resources/images/upload?name=Logo", content=photo()).json()["key"]
    aid = make_agent(c)["id"]
    c.put(f"/api/agents/{aid}/pictures/avatar", json={"path": key})
    doc = {
        "id": "shows",
        "name": "Shows",
        "root": "root",
        "groups": {
            "root": {"name": "Shows", "nodes": [node("i", "image.info", values={"image": key})]}
        },
    }
    save(c, doc)
    # The agent's picture is a copy, so it isn't a user.
    assert [(u["kind"], u["name"]) for u in resources(c)[key]["users"]] == [("workflow", "Shows")]


def test_load_image_takes_an_image_resource(tmp_path):
    """As dropping one on a node editor places it, or its path's dialog picks it."""
    c = client(tmp_path)
    key = c.post("/api/resources/images/upload?name=Logo", content=photo()).json()["key"]
    out, _ = run_root(
        [node("load", "image.load", values={"path": key})],
        [link("load", "image", "out", "image"), link("load", "width", "out", "width")],
        [sock("image", "image"), sock("width", "int")],
        tmp_path,
    )
    assert (out["image"], out["width"]) == (key, 2048)


def test_the_picture_nodes_take_an_image(tmp_path):
    c = client(tmp_path)
    key = c.post("/api/resources/images/upload?name=Logo", content=photo()).json()["key"]
    aid = make_agent(c)["id"]
    out, _ = run_root(
        [node("set", "agents.set_picture", values={"agent": aid, "path": key})],
        [link("set", "agent", "out", "agent")],
        [sock("agent", "string")],
        tmp_path,
    )
    assert out["agent"].endswith(aid)
    assert c.get(f"/api/agents/{aid}").json()["avatar"].endswith(".webp")
