"""Fonts (docs/library/fonts.md): files added to their family's font, read for their weight and
style, as assets, used by themes by name, and in packages."""

import struct

import pytest
from helpers import OUT, link, node, sock, state, unzipped, uploaded
from test_agents import client
from test_assets import doc, grp, run

from jig import sharing


def aileron() -> bytes:
    """Pillow's own font, a TrueType file: Aileron Regular."""
    from PIL import ImageFont

    data = ImageFont.load_default(12).font_bytes  # type: ignore[union-attr]
    assert isinstance(data, bytes)
    return data


def face(weight: int = 400, italic: bool = False) -> bytes:
    """Aileron with its OS/2 table saying another weight, or italic."""
    data = bytearray(aileron())
    (count,) = struct.unpack_from(">H", data, 4)
    for i in range(count):
        tag, _, offset, _ = struct.unpack_from(">4sIII", data, 12 + 16 * i)
        if tag == b"OS/2":
            struct.pack_into(">H", data, offset + 4, weight)
            sel = struct.unpack_from(">H", data, offset + 62)[0]
            struct.pack_into(">H", data, offset + 62, (sel | 1) if italic else (sel & ~1))
    return bytes(data)


def upload(c, data: bytes, name: str, **params) -> dict:
    res = c.post("/api/fonts/upload", params={"name": name, **params}, content=data)
    assert res.status_code == 200, res.text
    return res.json()


def test_a_file_makes_its_familys_font_and_others_join_it(tmp_path):
    with client(tmp_path) as c:
        f = upload(c, face(), "Aileron-Regular.ttf")
        named = ("Aileron", f"font:{f['id']}", "Aileron-Regular.ttf")
        assert (f["name"], f["key"], f["added"]) == named
        assert [(x["weight"], x["style"]) for x in f["files"]] == [("400", "normal")]
        folder = tmp_path / "data" / "fonts"
        assert (folder / f"{f['id']}.json").is_file()
        assert (folder / f["id"] / "Aileron-Regular.ttf").read_bytes() == face()
        # Another weight and an italic join it, by its family; the same weight replaces one.
        upload(c, face(700), "Aileron-Bold.ttf")
        upload(c, face(400, italic=True), "Aileron Italic!.ttf")
        got = upload(c, face(700), "Aileron-Heavy.ttf")
        assert [(x["file"], x["weight"], x["style"]) for x in got["files"]] == [
            ("Aileron-Regular.ttf", "400", "normal"),
            ("Aileron-Heavy.ttf", "700", "normal"),
            ("Aileron Italic.ttf", "400", "italic"),
        ]
        assert not (folder / f["id"] / "Aileron-Bold.ttf").exists()
        assert [x["id"] for x in c.get("/api/fonts").json()["fonts"]] == [f["id"]]
        served = c.get(f"/api/fonts/{f['id']}/files/Aileron-Heavy.ttf")
        assert served.status_code == 200 and served.content == face(700)
        assert served.headers["content-type"] == "font/ttf"
        assert c.get(f"/api/fonts/{f['id']}/files/..%2Fx.ttf").status_code == 404
        # A name must start with a letter or a digit; what's before one is dropped.
        got = upload(c, face(400, italic=True), "_(Aileron) Light.ttf")
        assert "Aileron) Light.ttf" in [x["file"] for x in got["files"]]


@pytest.mark.parametrize(
    ("data", "name", "says"),
    [
        (b"not a font at all", "Broken.ttf", "isn't a font JIG can read"),
        (b"x", "notes.txt", "isn't a TTF, OTF, WOFF or WOFF2 file"),
    ],
)
def test_what_isnt_a_font_is_refused(tmp_path, data, name, says):
    with client(tmp_path) as c:
        res = c.post("/api/fonts/upload", params={"name": name}, content=data)
        assert res.status_code == 400 and says in res.json()["detail"]


def test_fonts_are_assets_renamed_filed_and_deleted(tmp_path):
    with client(tmp_path) as c:
        f = upload(c, face(), "a.ttf")
        listed = {a["key"]: a for a in c.get("/api/assets").json()["assets"]}
        assert listed[f["key"]]["type"] == "font"
        resources = {r["key"]: r for r in c.get("/api/resources").json()["resources"]}
        assert resources[f["key"]]["asset"] is True
        url = f"/api/fonts/{f['id']}"
        got = c.patch(url, json={"name": "House {Sans}", "licence": "OFL-1.1"}).json()
        assert (got["name"], got["licence"]) == ("House Sans", "OFL-1.1")
        assert c.patch(url, json={"colour": 1}).status_code == 400
        cat = c.post("/api/catalogues", json={"path": "Type"}).json()["catalogue"]["id"]
        res = c.put("/api/resources/catalogue", json={"key": f["key"], "catalogue": cat})
        assert res.status_code == 200, res.text
        # Renamed, a file of its family is a new font's unless it's added to this one.
        other = upload(c, face(700), "b.ttf")
        assert other["id"] != f["id"]
        into = upload(c, face(700), "b.ttf", font=f["key"])
        assert into["id"] == f["id"] and len(into["files"]) == 2
        done = c.delete(f"{url}/files/a.ttf").json()
        assert [x["file"] for x in done["files"]] == ["b.ttf"]
        assert c.delete(f"{url}/files/a.ttf").status_code == 404
        assert c.delete(url).json() == {"key": f["key"]}
        assert not (tmp_path / "data" / "fonts" / f["id"]).exists()
        assert c.get(url).status_code == 404


def test_a_theme_uses_its_fonts_by_name_and_a_package_carries_them(tmp_path):
    with client(tmp_path / "a") as c:
        f = upload(c, face(), "Aileron-Regular.ttf")
        upload(c, face(700), "Aileron-Bold.ttf")
        res = c.post(
            "/api/themes",
            json={"name": "Airy", "tokens": {"font-family-body": ["Aileron", "Tahoma"]}},
        )
        theme = res.json()
        users = {r["key"]: r for r in c.get("/api/resources").json()["resources"]}[f["key"]]
        assert [u["key"] for u in users["users"]] == [theme["key"]]
        c.patch(f"/api/fonts/{f['id']}", json={"author": "Ada", "licence": "OFL-1.1"})
        pkg = unzipped(c.post("/api/export", json={"items": [theme["key"]]}))
        assert list(pkg["contents"]["fonts"]) == [f["id"]]
        seen = c.post("/api/import/inspect", json=uploaded(c, pkg["zip"])).json()["items"]
        got = {i["kind"]: (i["author"], i["licence"]) for i in seen}
        assert got["font"] == ("Ada", "OFL-1.1")
        assert sorted(pkg["files"]) == [
            f"fonts/{f['id']}/Aileron-Bold.ttf",
            f"fonts/{f['id']}/Aileron-Regular.ttf",
        ]
    with client(tmp_path / "b") as c:
        res = c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, pkg["zip"])})
        assert res.status_code == 200, res.text
        got = c.get(f"/api/fonts/{f['id']}").json()
        assert (got["name"], len(got["files"])) == ("Aileron", 2)
        bold = c.get(f"/api/fonts/{f['id']}/files/Aileron-Bold.ttf")
        assert bold.content == face(700)
        # Kept beside ones here that changed, the copy of the font is "Aileron.001", and the
        # copy of the theme names it so; the theme here keeps the font here (H72).
        c.delete(f"/api/fonts/{f['id']}/files/Aileron-Bold.ttf")
        c.patch(f"/api/themes/{theme['id']}", json={"description": "Mine"})
        body = uploaded(c, pkg["zip"]) | {"conflict": "keep_both"}
        res = c.post("/api/import", json={"allow_untrusted": True, **body}).json()
        font = res["imported"]["fonts"][0]
        copy = c.get(f"/api/themes/{res['imported']['themes'][0]['id']}").json()
        mine = c.get(f"/api/themes/{theme['id']}").json()
        assert (font["name"], copy["name"]) == ("Aileron.001", "Airy.001")
        assert copy["tokens"]["font-family-body"] == ["Aileron.001", "Tahoma"]
        assert mine["tokens"]["font-family-body"] == ["Aileron", "Tahoma"]


def test_a_font_family_written_as_text_follows_a_copy_too():
    # A theme written by hand may give a family as text, as themes.md allows (H72).
    r = sharing.Renames()
    r.families["aileron"] = "Aileron.001"
    doc = {"tokens": {"font-family-body": "Aileron, Tahoma", "font-family-mono": ["aileron"]}}
    assert r.theme(doc)["tokens"] == {
        "font-family-body": ["Aileron.001", "Tahoma"],
        "font-family-mono": ["Aileron.001"],
    }


def test_the_nodes_add_change_and_delete_a_font(tmp_path):
    with client(tmp_path) as c:
        files = state(c).ops.paths.files
        files.mkdir(parents=True, exist_ok=True)
        (files / "Aileron.ttf").write_bytes(face())
        made = run(
            c,
            doc(
                "mk",
                {
                    "root": grp(
                        [
                            node("a", "fonts.add", values={"path": "Aileron.ttf"}),
                            node("u", "fonts.update", values={"changes": {"name": "Sail"}}),
                            node("g", "fonts.get"),
                            OUT,
                        ],
                        [
                            link("a", "font", "u", "font"),
                            link("u", "font", "g", "font"),
                            link("g", "name", "out", "r"),
                        ],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert made["outputs"]["r"] == "Sail"
        key = c.get("/api/fonts").json()["fonts"][0]["key"]
        gone = run(
            c,
            doc(
                "rm",
                {
                    "root": grp(
                        [node("d", "fonts.delete", values={"font": key}), OUT],
                        [link("d", "font", "out", "r")],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert gone["outputs"]["r"] == key and c.get("/api/fonts").json()["fonts"] == []
