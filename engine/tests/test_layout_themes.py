"""A layout's theme and side (docs/editors/layout-editor/pages.md#its-theme): any but a widget's,
kept by key, a user of the theme, carried with it in a package, and set by Update Layout."""

from helpers import OUT, link, node, sock, unzipped
from test_agents import client
from test_assets import doc, grp, run

SLIDES = {"w": 1280, "h": 720}


def test_a_layout_keeps_its_theme_and_side(tmp_path):
    with client(tmp_path) as c:
        made = c.post("/api/layouts", json={"type": "layout", "page": SLIDES}).json()
        assert (made["theme"], made["side"]) == (None, "light")
        url = f"/api/layouts/{made['id']}"
        # A bare id is read as the theme's key; a missing theme is drawn as JIG Default.
        got = c.patch(url, json={"theme": "slate", "side": "dark"}).json()
        assert (got["theme"], got["side"]) == ("theme:slate", "dark")
        assert c.patch(url, json={"theme": ""}).json()["theme"] is None
        assert c.patch(url, json={"side": "dim"}).status_code == 400
        assert c.patch(url, json={"theme": "theme:no good"}).status_code == 400
        # A widget is drawn in the window's theme, so it has none of its own.
        res = c.post("/api/layouts", json={"theme": "theme:slate"})
        assert res.status_code == 400 and "a widget has no theme" in res.json()["detail"]
        res = c.post("/api/layouts", json={"side": "dark"})
        assert res.status_code == 400
        tpl = c.post("/api/layouts", json={"type": "page_template", "theme": "theme:warm"}).json()
        assert tpl["theme"] == "theme:warm"


def test_a_layout_uses_its_theme_and_a_package_carries_it(tmp_path):
    with client(tmp_path) as c:
        theme = c.post("/api/themes", json={"name": "Mine"})
        key = theme.json()["key"]
        made = c.post("/api/layouts", json={"type": "layout", "page": SLIDES, "theme": key}).json()
        users = {r["key"]: r for r in c.get("/api/resources").json()["resources"]}[key]
        assert [u["key"] for u in users["users"]] == [made["key"]]
        pkg = unzipped(c.post("/api/export", json={"items": [made["key"]]}))
        assert list(pkg["contents"]["themes"]) == [key.removeprefix("theme:")]
        # A built-in theme is on every install, so it isn't carried.
        c.patch(f"/api/layouts/{made['id']}", json={"theme": "theme:slate"})
        pkg = unzipped(c.post("/api/export", json={"items": [made["key"]]}))
        assert not pkg["contents"]["themes"]


def test_update_layout_sets_its_theme(tmp_path):
    with client(tmp_path) as c:
        key = c.post("/api/layouts", json={"type": "layout", "page": SLIDES}).json()["key"]
        values = {"layout": key, "theme": "theme:warm", "side": "dark"}
        fields = [{"id": f, "name": f.title(), "type": "string"} for f in ("theme", "side")]
        made = run(
            c,
            doc(
                "u",
                {
                    "root": grp(
                        [node("u", "layouts.update", values=values, items={"fields": fields}), OUT],
                        [link("u", "layout", "out", "r")],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert made["status"] == "succeeded", made
        got = c.get(f"/api/layouts/{key.removeprefix('layout:')}").json()
        assert (got["theme"], got["side"]) == ("theme:warm", "dark")
