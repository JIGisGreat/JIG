"""What spans a site's pages (docs/library/sites/posts.md#what-spans-pages): the latest posts,
related ones, the tags and a tag's posts given to parameters named for them, the pages whose lists
change drawn again, tag pages, the feed and the search index; the publish page's browser a
stand-in."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from helpers import state
from test_agents import client
from test_sites import Publishing, shot

from jig.sites import Published, files, spans


def call(c: TestClient, fn, *args):
    assert c.portal is not None
    return c.portal.call(fn, *args)


def params(*names: str) -> list[dict]:
    return [{"id": n.lower().replace(" ", "_"), "name": n, "type": "json"} for n in names]


def layout(ops, kind: str, name: str, *names: str) -> str:
    return ops.create_layout({"type": kind, "name": name, "parameters": params(*names)})["key"]


def blog(c: TestClient):
    ops = state(c).ops
    ops.renderer = Publishing(ops)
    template = layout(ops, "web_template", "Post", "Title", "Tags", "Latest", "Related")
    tags = layout(ops, "web_template", "Tag", "Tag", "Posts")
    site = call(c, ops.create_site, {"name": "Blog", "template": template, "tag_template": tags})

    def post(title: str, date: str, *tags: str) -> str:
        made = {"title": title, "date": date, "tags": list(tags)}
        rid = call(c, ops.create_record, site["posts"], made)["id"]
        call(c, ops.publish_post, site["key"], rid)
        call(c, ops.spread_settled, site["key"])
        return rid

    return ops, site["key"], ops.sites.files(site["id"]), post


def page(ops, key: str, address: str) -> Published:
    found = ops.sites.get(key).page(address)
    assert found is not None, address
    return found


def test_the_lists_are_given_and_what_they_touch_drawn_again(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, post = blog(c)
        home = layout(ops, "page", "Home", "Latest", "All Tags")
        call(c, ops.publish_page, key, home, "/")
        assert page(ops, key, "/").values["latest"] == []
        post("One", "2026-01-01", "Cats")
        two = post("Two", "2026-02-01", "Cats", "Dogs")
        # The home page was drawn again with the latest, linked from where it is.
        latest = page(ops, key, "/").values["latest"]
        assert [(i["title"], i["link"]) for i in latest] == [
            ("Two", "./2026/two/"),
            ("One", "./2026/one/"),
        ]
        assert page(ops, key, "/").values["all_tags"] == [
            {"label": "Cats", "link": "./tags/cats/", "badge": 2},
            {"label": "Dogs", "link": "./tags/dogs/", "badge": 1},
        ]
        # A post's related ones, and its own page drawn again for the one published after it.
        one = page(ops, key, "/2026/one/")
        assert [i["link"] for i in one.values["related"]] == ["../../2026/two/"]
        assert one.values["title"] == "One"
        # Tag pages, in the Tag Template, and the feed and the index.
        cats = page(ops, key, "/tags/cats/")
        assert (cats.tag, cats.values["tag"]) == ("Cats", "Cats")
        assert [i["title"] for i in cats.values["posts"]] == ["Two", "One"]
        index = json.loads((folder / "search.json").read_text())
        assert [p["address"] for p in index["posts"]] == ["/2026/two/", "/2026/one/"]
        assert not (folder / "feed.xml").exists()
        call(c, ops.update_site, key, {"address": "https://blog.example"})
        call(c, ops.spread_settled, key)
        feed = ET.fromstring((folder / "feed.xml").read_text())
        atom = "{http://www.w3.org/2005/Atom}"
        ids = [e.findtext(f"{atom}id") for e in feed.iter(f"{atom}entry")]
        assert ids == ["https://blog.example/2026/two/", "https://blog.example/2026/one/"]
        # Unpublished, its tag page with no posts left goes, and the lists follow.
        drawn = len(ops.renderer.jobs)
        call(c, ops.unpublish_post, key, two)
        call(c, ops.spread_settled, key)
        assert ops.sites.get(key).page("/tags/dogs/") is None
        assert [i["title"] for i in page(ops, key, "/").values["latest"]] == ["One"]
        assert len(ops.renderer.jobs) > drawn
        # Nothing changed, nothing is drawn.
        drawn = len(ops.renderer.jobs)
        assert call(c, ops.spread, key) == []
        assert len(ops.renderer.jobs) == drawn


def test_a_move_redraws_the_lists_and_a_tag_page_stays_put(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        one = post("One", "2026-01-01", "Cats")
        post("Two", "2026-02-01", "Cats")
        call(c, ops.move_post, key, one, "/first/")
        call(c, ops.spread_settled, key)
        related = page(ops, key, "/2026/two/").values["related"]
        assert related[0]["link"] == "../../first/"
        assert page(ops, key, "/first/").values["related"][0]["link"] == "../2026/two/"
        try:
            call(c, ops.move_page, key, "/tags/cats/", "/cats/")
        except Exception as e:
            assert "tag page" in str(e)
        else:
            raise AssertionError("a tag page moved")


def test_a_page_with_a_search_or_tabs_gets_the_sites_scripts(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.renderer = Publishing(ops, shot("<span data-jig-search><input></span>"))
        site = call(c, ops.create_site, {"name": "Blog", "address": "https://blog.example"})
        home = layout(ops, "page", "Home")
        call(c, ops.publish_page, site["key"], home, "/a/")
        text = files.page_file(ops.sites.files(site["id"]), "/a/").read_text()
        [script] = [a for a in page(ops, site["key"], "/a/").assets if a.endswith(".js")]
        assert f'<script src="../assets/{script}" defer>' in text
        assert '<link rel="canonical" href="https://blog.example/a/">' in text
        assert (ops.sites.files(site["id"]) / "assets" / script).read_text().startswith("/*")
        # Tabs and a Search, each its own script; a page with neither, none.
        both = '<span data-jig-search></span><div data-jig-moves="tabs"></div>'
        ops.renderer = Publishing(ops, shot(both))
        call(c, ops.publish_page, site["key"], home, "/b/")
        scripts = [a for a in page(ops, site["key"], "/b/").assets if a.endswith(".js")]
        assert len(scripts) == 2 and script in scripts
        ops.renderer = Publishing(ops, shot("<p>Hi</p>"))
        call(c, ops.publish_page, site["key"], home, "/c/")
        assert not [a for a in page(ops, site["key"], "/c/").assets if a.endswith(".js")]


def test_a_page_with_a_canvas_effect_gets_the_effects_script(tmp_path):
    """A background effect drawn on a canvas is drawn by the site's own script, built from the
    window's effects (docs/library/sites/publishing.md#background-effects); one in CSS needs
    none."""
    with client(tmp_path) as c:
        ops = state(c).ops
        snow = '<div data-jig-effect="snow" data-jig-settings="{}"><canvas></canvas></div>'
        ops.renderer = Publishing(ops, shot(snow))
        site = call(c, ops.create_site, {"name": "Blog", "address": "https://blog.example"})
        home = layout(ops, "page", "Home")
        call(c, ops.publish_page, site["key"], home, "/a/")
        [script] = [a for a in page(ops, site["key"], "/a/").assets if a.endswith(".js")]
        made = (ops.sites.files(site["id"]) / "assets" / script).read_text()
        assert "prefers-reduced-motion" in made and "data-jig-effect" in made
        ops.renderer = Publishing(ops, shot('<div class="grid-wrap"></div>'))
        call(c, ops.publish_page, site["key"], home, "/b/")
        assert not [a for a in page(ops, site["key"], "/b/").assets if a.endswith(".js")]


def entry(post: str, day: str, *tags: str) -> spans.Entry:
    date = datetime.fromisoformat(day).replace(tzinfo=UTC)
    return spans.Entry(post, post, f"/{post}/", date, tags=list(tags))


def test_related_are_those_sharing_most_tags_then_nearest_in_date():
    es = [
        entry("a", "2026-05-01", "x"),
        entry("b", "2026-04-01", "x", "y"),
        entry("c", "2026-03-01", "x"),
        entry("d", "2026-01-01", "x"),
        entry("e", "2026-02-01", "z"),
        entry("f", "2025-01-01", "x", "y"),
    ]
    assert [e.post for e in spans.Lists(es).related(es[2])] == ["b", "d", "a", "f"]
    assert [e.post for e in spans.Lists(es).related(es[1])] == ["f", "a", "c", "d"]
    assert spans.tag_list("Cats, dogs,cats ,") == ["Cats", "dogs"]
    assert spans.link("/", "/a/") == "./a/" and spans.link("/x/y/", "/a/") == "../../a/"


def test_a_spread_out_of_date_leaves_the_rest_to_the_next(tmp_path):
    """Once the site's changed again, a spread starts no more pages, since what they'd list is out
    of date; the next draws them, several at once (F34h)."""
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        post("One", "2026-01-01")
        post("Two", "2026-02-01")
        sid = ops.sites.get(key).id
        ops._spread_soon = lambda _sid: None
        post("Three", "2026-03-01")
        ops.__dict__["_spread_wanted"].add(sid)
        assert [a for a in call(c, ops.spread, key) if a.startswith("/2026/")] == []
        ops.__dict__["_spread_wanted"].discard(sid)
        drawn = call(c, ops.spread, key)
        assert sorted(drawn) == ["/2026/one/", "/2026/two/"]
        latest = page(ops, key, "/2026/one/").values["latest"]
        assert [i["title"] for i in latest] == ["Three", "Two", "One"]


def test_a_pass_saves_the_pages_it_draws_together(tmp_path, monkeypatch):
    """Publish Again drawing every page writes the site's document once, and announces it once,
    rather than for each page (H87)."""
    from jig.sites import store

    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        for n, title in enumerate(("One", "Two", "Three")):
            post(title, f"2026-0{n + 1}-01")
        writes: list[str] = []
        real = store.write_atomic
        monkeypatch.setattr(
            store, "write_atomic", lambda path, text: (writes.append(path.name), real(path, text))
        )
        said: list[dict] = []
        changed = ops._changed
        ops._changed = lambda what, **info: (
            said.append({"what": what, **info}),
            changed(what, **info),
        )
        drawn = len(ops.renderer.jobs)
        call(c, ops.publish_again, key)
        call(c, ops.spread_settled, key)
        n = len(ops.sites.get(key).pages)
        assert n == 3 and len(ops.renderer.jobs) == drawn + n
        assert len(writes) == 1 and [s["what"] for s in said].count("sites") == 1
        on_disk = store.SiteStore(ops.sites.folder, ops.sites.public).get(key)
        assert on_disk == ops.sites.get(key)
        assert not list(ops.sites.folder.glob("*.unsaved"))


def test_a_pass_jig_stopped_in_has_every_page_drawn_again_before_assets_are_swept(tmp_path):
    """What a pass cut short drew isn't in the site's document, so the files it wrote aren't
    swept away from its pages: every page is drawn again first, then `assets/` swept (H87)."""
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        post("One", "2026-01-01")
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        stray = ops.sites.files(s.id) / "assets" / "drawn-then-stopped.css"
        stray.write_text("p {}")
        (ops.sites.folder / f"{s.id}.unsaved").touch()
        assert ops.sites.cut_short(s.id)
        drawn = len(ops.renderer.jobs)
        call(c, ops.set_visibility, key, s.pages[0].address, "unlisted")
        assert stray.exists()
        call(c, ops.spread_settled, key)
        assert len(ops.renderer.jobs) >= drawn + len(s.pages)
        assert not ops.sites.cut_short(s.id) and not stray.exists()
