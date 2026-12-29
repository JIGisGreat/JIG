"""Posts lists (docs/library/sites/building-a-site.md#posts-lists): a list component whose Source is
Posts, filled with the site's published posts of a type and a tag, in an order, as many as it asks,
when its page is published, and drawn again when they change; Published Posts, its node and
endpoint; and a site drawn on both sides of its theme
(docs/library/sites/publishing-basics.md#light-and-dark). The publish page's browser a stand-in."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from helpers import OUT, node, sock, state
from helpers import link as hlink
from test_agents import client
from test_assets import doc, grp, run
from test_sites import Publishing, shot
from test_spans import blog, call, layout, params

from jig.sites import files, post_lists, spans


def static(value) -> dict:
    return {"kind": "static", "value": value}


def posts_list(cid: str = "c1", kind: str = "linklist", **settings) -> dict:
    props = {"source": static("posts")} | {f"posts_{k}": static(v) for k, v in settings.items()}
    return {"id": cid, "type": kind, "parent": None, "props": props, "on": {}}


def with_list(ops, kind: str, name: str, *components: dict) -> str:
    made = {"type": kind, "name": name, "parameters": params(), "components": list(components)}
    return ops.create_layout(made)["key"]


def given(ops, at: str) -> dict:
    """What the last drawing of the page at `at` gave its lists, by layout key and path."""
    job = next(j for j in reversed(ops.renderer.jobs) if j["at"] == at)
    return job["copies"][0].get("lists", {})


def titles(items: list[dict]) -> list[str]:
    return [i["title"] for i in items]


def test_a_posts_list_is_filled_as_its_page_is_published_and_drawn_again(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        post("Old News", "2026-01-01", "News")
        post("Cats", "2026-01-15", "Cats")
        post("New News", "2026-02-01", "news", "Cats")
        side = posts_list(tag="News", count=5)
        about = with_list(ops, "page", "About", side)
        call(c, ops.publish_page, key, about, "/about/")
        got = given(ops, "/about/")[about]["c1"]
        assert titles(got) == ["New News", "Old News"]
        assert got[0]["link"] == "../2026/new-news/" and got[0]["date"] == "2026-02-01"
        # A new post with the tag draws the page again; one without leaves it as it is.
        drawn = len(ops.renderer.jobs)
        post("Dogs", "2026-02-10", "Dogs")
        assert not [j for j in ops.renderer.jobs[drawn:] if j["at"] == "/about/"]
        post("Newer News", "2026-03-01", "News")
        assert titles(given(ops, "/about/")[about]["c1"])[0] == "Newer News"
        # What it's given is in what the page spans, so Publish Again keeps it.
        p = ops.sites.get(key).page("/about/")
        assert p is not None and p.spans[f"list/{about.split(':')[1]}/c1"].startswith("posts:")
        assert "c1" not in p.values


def test_the_query_filters_orders_and_counts():
    def entry(post: str, day: str, kind: str, *tags: str) -> spans.Entry:
        date = datetime.fromisoformat(day).replace(tzinfo=UTC)
        return spans.Entry(post, post, f"/{post}/", date, tags=list(tags), type=kind)

    es = [
        entry("b", "2026-01-02", "posts", "News"),
        entry("a", "2026-01-03", "projects", "News"),
        entry("c", "2026-01-01", "posts"),
    ]
    by_date = sorted(es, key=lambda e: e.date or datetime.min, reverse=True)
    lists = spans.Lists(by_date, names={"posts": "Posts", "projects": "Projects"})

    def q(**k) -> list[str]:
        return [e.post for e in lists.query(post_lists.query(**k))]

    assert q() == ["a", "b", "c"]
    assert q(type="Posts") == ["b", "c"] and q(type="projects") == ["a"] and q(type="Nope") == []
    assert q(tag="news") == ["a", "b"] and q(type="posts", tag="News") == ["b"]
    assert q(order="oldest") == ["c", "b", "a"] and q(order="title", count=2) == ["a", "b"]
    assert q(count=0) == ["a"] and post_lists.query(count=500)["count"] == post_lists.MOST
    # On a post's page, the post itself is left out unless it asks to keep it.
    assert [e.post for e in lists.query(post_lists.query(), own="a")] == ["b", "c"]
    assert [e.post for e in lists.query(post_lists.query(exclude=False), own="a")][0] == "a"


def test_a_posts_list_in_a_post_template_leaves_out_its_own_post(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.renderer = Publishing(ops)
        template = with_list(ops, "web_template", "Post", posts_list(count=3))
        site = call(c, ops.create_site, {"name": "Blog", "template": template})
        made = []
        for title, day in (("One", "2026-01-01"), ("Two", "2026-01-02")):
            rid = call(c, ops.create_record, site["posts"], {"title": title, "date": day})["id"]
            call(c, ops.publish_post, site["key"], rid)
            call(c, ops.spread_settled, site["key"])
            made.append(rid)
        assert titles(given(ops, "/2026/two/")[template]["c1"]) == ["One"]
        assert titles(given(ops, "/2026/one/")[template]["c1"]) == ["Two"]


def test_published_posts_node_and_endpoint(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, post = blog(c)
        post("One", "2026-01-01", "News")
        post("Two", "2026-01-02")
        sid = ops.sites.get(key).id
        r = c.get(f"/api/sites/{sid}/posts/listed", params={"tag": "news", "count": 3})
        assert r.status_code == 200, r.text
        assert titles(r.json()["posts"]) == ["One"]
        assert r.json()["posts"][0]["link"] == "./2026/one/"
        values = {"site": key, "order": "oldest"}
        listed = node("p", "sites.published_posts", values=values)
        root = grp(
            [listed, OUT], [hlink("p", "posts", "out", "p")], outputs=[sock("p", "json", "P")]
        )
        done = run(c, doc("listed", {"root": root}))
        assert done["status"] == "succeeded", json.dumps(done)[:2000]
        assert titles(done["outputs"]["p"]) == ["One", "Two"]


def test_a_site_on_both_sides_tells_the_page_and_links_the_switch_in_the_head(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        switch = '<div data-jig-sides><button aria-label="Light or dark"></button></div>'
        both = shot(switch)
        both["theme"] = (
            ".pub { --bg: white; }\n@media (prefers-color-scheme: dark) "
            '{ html:not([data-side="light"]) .pub { --bg: black; } }'
        )
        ops.renderer = Publishing(ops, both)
        site = call(c, ops.create_site, {"name": "Blog", "side": "both"})
        assert site["side"] == "both"
        home = layout(ops, "page", "Home")
        call(c, ops.publish_page, site["key"], home, "/")
        assert ops.renderer.jobs[-1]["side"] == "both"
        folder = ops.sites.files(site["id"])
        text = files.page_file(folder, "/").read_text()
        [script] = [a for a in ops.sites.get(site["key"]).page("/").assets if a.endswith(".js")]
        # Run as the head is read, so the reader's side is set before the page is drawn.
        assert f'<script src="assets/{script}"></script>' in text
        assert "localStorage" in (folder / "assets" / script).read_text()
        # Both sides' rules are the page's theme's stylesheet.
        sheets = [a for a in ops.sites.get(site["key"]).page("/").assets if a.endswith(".css")]
        assert any(
            "prefers-color-scheme: dark" in (folder / "assets" / s).read_text() for s in sheets
        )


def test_a_page_is_marked_with_the_side_shown_and_the_browser_told_so(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.renderer = Publishing(ops)
        seen = {}
        for side in ("light", "dark", "both"):
            home = layout(ops, "page", f"Home {side}")
            site = call(c, ops.create_site, {"name": f"S {side}", "side": side})
            call(c, ops.publish_page, site["key"], home, "/")
            folder = ops.sites.files(site["id"])
            seen[side] = files.page_file(folder, "/").read_text()
            scripts = [a for a in ops.sites.get(site["key"]).page("/").assets if a.endswith(".js")]
            seen[side + "-scripts"] = [(folder / "assets" / a).read_text() for a in scripts]
        assert 'data-theme="light"' in seen["light"] and 'content="light"' in seen["light"]
        assert 'data-theme="dark"' in seen["dark"] and 'content="dark"' in seen["dark"]
        assert seen["light-scripts"] == [] and seen["dark-scripts"] == []
        # On both sides, the browser follows the system until the script, which is in every page
        # and runs as the head is read, says which side is shown.
        assert 'content="light dark"' in seen["both"]
        [script] = seen["both-scripts"]
        assert "colorScheme" in script and "'data-theme'" in script
        # The reader's choice is the site's own, by where its pages are served.
        assert "document.currentScript" in script and "'jig-side:'" in script


def test_a_posts_list_settings_are_read_as_set(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        w = ops.layouts.get(with_list(ops, "page", "P", posts_list(tag="News", count=2)))
        [cm] = w.every_component()
        assert post_lists.settings(cm, w.parameters) == {
            "type": "",
            "tag": "News",
            "count": 2,
            "order": "newest",
            "exclude": True,
        }
        plain = {"id": "c2", "type": "linklist", "parent": None, "props": {}, "on": {}}
        w = ops.layouts.get(with_list(ops, "page", "Q", plain))
        assert post_lists.settings(w.every_component()[0], w.parameters) is None


def test_a_posts_own_fields_reach_its_lists_under_their_names(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        table = ops.sites.get(key).types()[0].table
        record = {"title": "Cats", "date": "2026-01-01", "body": "Long", "Hero Image": "cat.png"}
        # A field named as one an item gives itself is the item's, not the record's.
        record |= {"Link": "https://example.com", "type": "Mine"}
        rid = call(c, ops.create_record, table, record)["id"]
        side = posts_list(count=5)
        about = with_list(ops, "page", "About", side)
        call(c, ops.publish_page, key, about, "/about/")
        call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)

        [got] = given(ops, "/about/")[about]["c1"]
        assert got["Hero Image"] == "cat.png"
        assert got["link"] == "../2026/cats/" and got["type"] == "posts" and "Link" not in got
        assert "body" not in got and "status" not in got and "id" not in got
        [shown] = ops.published_posts(key)["posts"]
        assert shown["Hero Image"] == "cat.png"

        [info] = call(c, ops.list_posts, key)["posts"]
        assert info["Hero Image"] == "cat.png" and info["body"] == "Long"
        assert info["type"] == "posts" and "Link" in info  # List Posts gives no link of its own
        sid = ops.sites.get(key).id
        [bare] = c.get(f"/api/sites/{sid}/posts", params={"body": False}).json()["posts"]
        assert "body" not in bare and bare["Hero Image"] == "cat.png"


def test_publish_again_gives_the_lists_the_fields_of_a_post_published_without_them(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        table = ops.sites.get(key).types()[0].table
        rid = call(c, ops.create_record, table, {"title": "Cats", "image": "cat.png"})["id"]
        about = with_list(ops, "page", "About", posts_list())
        call(c, ops.publish_page, key, about, "/about/")
        call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)
        # As a post published before pages kept its fields.
        s = ops.sites.get(key)
        page = s.post_page(rid)
        s.replace(page, fields={})
        ops.sites.put(s)

        call(c, ops.publish_again, key)
        call(c, ops.spread_settled, key)
        assert given(ops, "/about/")[about]["c1"][0]["image"] == "cat.png"
