"""A site's post types and its tags' own templates (docs/library/sites/posts.md#post-types): a
stream of posts beside Posts, with its own table, address, template, index page and feed, and a
tag's own tag page and post templates over the site's; the publish page's browser a stand-in."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from helpers import state
from test_agents import client
from test_sites import Publishing

from jig.operations import Invalid, NotFound
from jig.sites import Published, Site, links, spans

ATOM = "{http://www.w3.org/2005/Atom}"


def call(c: TestClient, fn, *args):
    assert c.portal is not None
    return c.portal.call(fn, *args)


def layout(ops, kind: str, name: str, *names: str) -> str:
    params = [{"id": n.lower().replace(" ", "_"), "name": n, "type": "json"} for n in names]
    return ops.create_layout({"type": kind, "name": name, "parameters": params})["key"]


def page(ops, key: str, address: str) -> Published:
    found = ops.sites.get(key).page(address)
    assert found is not None, address
    return found


def site_with_projects(c: TestClient):
    """A blog with a second post type, Projects, its own template and an index page."""
    ops = state(c).ops
    ops.renderer = Publishing(ops)
    post = layout(ops, "web_template", "Post", "Title", "Latest")
    project = layout(ops, "web_template", "Project", "Title", "Latest", "Related")
    index = layout(ops, "web_template", "Index", "Type", "Posts")
    site = call(c, ops.create_site, {"name": "Blog", "template": post})
    key = site["key"]
    got = call(
        c,
        ops.update_site,
        key,
        {"post_types": [{"name": "Projects", "template": project, "index_template": index}]},
    )
    [kind] = got["post_types"]

    def add(table: str, title: str, date: str, **more) -> str:
        made = {"title": title, "date": date, **more}
        rid = call(c, ops.create_record, table, made)["id"]
        call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)
        return rid

    return ops, key, ops.sites.files(site["id"]), kind, add, (post, project, index)


def test_a_second_post_type_has_its_own_address_template_index_and_feed(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, kind, add, (post, project, index) = site_with_projects(c)
        assert kind == {
            "id": "projects",
            "name": "Projects",
            "table": "projects",
            "template": project,
            "address": "/projects/{slug}/",
            "index_template": index,
            "index_address": "/projects/",
        }
        news = add("posts", "News", "2026-01-01T00:00:00Z")
        first = add("projects", "Garden Shed", "2026-02-01T00:00:00Z")
        add("projects", "Bird Box", "2026-03-01T00:00:00Z")
        # Drawn in its type's template, at its type's address, kept as of its type.
        shed = page(ops, key, "/projects/garden-shed/")
        assert (shed.layout, shed.post_type, shed.post) == (project, "projects", first)
        assert page(ops, key, "/2026/news/").layout == post
        # Its Latest and Related are its own type's.
        assert [i["title"] for i in shed.values["latest"]] == ["Bird Box", "Garden Shed"]
        assert [i["title"] for i in page(ops, key, "/2026/news/").values["latest"]] == ["News"]
        # The index page lists the type's posts, given its name.
        listing = page(ops, key, "/projects/")
        assert (listing.index, listing.layout, listing.title) == ("projects", index, "Projects")
        assert listing.values["type"] == "Projects"
        assert [i["link"] for i in listing.values["posts"]] == [
            "../projects/bird-box/",
            "../projects/garden-shed/",
        ]
        assert links.target_of(listing) == "index:projects"
        # List Posts lists one type at a time, Posts at first, each post saying its type.
        listed = call(c, ops.list_posts, key, 0, "projects")["posts"]
        assert [(p["title"], p["type"]) for p in listed] == [
            ("Bird Box", "projects"),
            ("Garden Shed", "projects"),
        ]
        assert [p["id"] for p in call(c, ops.list_posts, key)["posts"]] == [news]
        assert call(c, ops.list_posts, key, 0, "Projects")["total"] == 2
        with pytest.raises(NotFound):
            call(c, ops.list_posts, key, 0, "docs")
        # Feeds each of their type's, once the site has its address; the index has every post.
        call(c, ops.update_site, key, {"address": "https://blog.example"})
        call(c, ops.spread_settled, key)
        posts_feed = ET.fromstring((folder / "feed.xml").read_text())
        assert [e.findtext(f"{ATOM}title") for e in posts_feed.iter(f"{ATOM}entry")] == ["News"]
        mine = ET.fromstring((folder / "feeds" / "projects.xml").read_text())
        assert mine.findtext(f"{ATOM}title") == "Projects · Blog"
        assert len(list(mine.iter(f"{ATOM}entry"))) == 2
        found = json.loads((folder / "search.json").read_text())["posts"]
        assert {p["type"] for p in found} == {"posts", "projects"}
        sitemap = (folder / "sitemap.xml").read_text()
        assert "https://blog.example/projects/</loc>" in sitemap
        assert "https://blog.example/projects/garden-shed/</loc>" in sitemap
        # A post of the type's head names its own feed.
        head = (folder / "projects" / "garden-shed" / "index.html").read_text()
        assert 'href="https://blog.example/feeds/projects.xml"' in head
        # And the feed of every type's posts together, a second alternate, titled.
        assert 'title="Blog · Everything" href="https://blog.example/feeds/all.xml"' in head
        assert 'title="Projects · Blog" href="https://blog.example/feeds/projects.xml"' in head
        news_head = (folder / "2026" / "news" / "index.html").read_text()
        assert 'title="Blog" href="https://blog.example/feed.xml"' in news_head
        assert 'href="https://blog.example/feeds/all.xml"' in news_head
        everything = ET.fromstring((folder / "feeds" / "all.xml").read_text())
        assert everything.findtext(f"{ATOM}title") == "Blog · Everything"
        assert [e.findtext(f"{ATOM}title") for e in everything.iter(f"{ATOM}entry")] == [
            "Bird Box",
            "Garden Shed",
            "News",
        ]


def test_the_all_feed_is_reserved_and_goes_with_the_second_type(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, _, add, _ = site_with_projects(c)
        add("posts", "News", "2026-01-01T00:00:00Z")
        call(c, ops.update_site, key, {"address": "https://blog.example"})
        call(c, ops.spread_settled, key)
        assert (folder / "feeds" / "all.xml").is_file()
        with pytest.raises(Invalid):
            call(c, ops.update_site, key, {"post_types": [{"name": "All"}]})
        with pytest.raises(Invalid):
            call(c, ops.update_site, key, {"post_types": [{"name": "Posts"}]})
        # With one type only, Posts', its head has the one feed and there's no all feed.
        call(c, ops.update_site, key, {"post_types": []})
        call(c, ops.spread_settled, key)
        assert not (folder / "feeds").exists()
        head = (folder / "2026" / "news" / "index.html").read_text()
        assert head.count('rel="alternate" type="application/atom+xml"') == 1
        assert "all.xml" not in head


def test_latest_of_a_post_type_by_its_name_on_any_page(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _, add, _ = site_with_projects(c)
        home = layout(ops, "page", "Home", "Latest", "Latest Projects")
        call(c, ops.publish_page, key, home, "/")
        add("posts", "News", "2026-01-01T00:00:00Z")
        add("projects", "Garden Shed", "2026-02-01T00:00:00Z")
        given = page(ops, key, "/").values
        assert [i["title"] for i in given["latest"]] == ["News"]
        assert [i["title"] for i in given["latest_projects"]] == ["Garden Shed"]


def test_a_post_type_with_posts_published_isnt_taken_away(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, kind, add, (_, project, index) = site_with_projects(c)
        rid = add("projects", "Shed", "2026-02-01T00:00:00Z")
        with pytest.raises(Invalid):
            call(c, ops.update_site, key, {"post_types": []})
        for bad in (
            [{"name": "Posts", "id": "posts"}],
            [{"name": "A"}, {"name": "A"}],
            [{"name": ""}],
            [{"name": "Docs", "id": "Docs!"}],
            [{"name": "Docs", "address": "/docs/"}],
            [
                {**kind, "index_address": "/x/"},
                {"name": "Docs", "index_template": index, "index_address": "/x/"},
            ],
            [{"name": "Docs", "template": layout(ops, "page", "P")}],
        ):
            with pytest.raises(Invalid):
                call(c, ops.update_site, key, {"post_types": bad})
        # Its index page moves with its Index Address, and goes with its Index Template.
        call(c, ops.update_site, key, {"post_types": [{**kind, "index_address": "/work/"}]})
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        assert s.page("/projects/") is None and s.page("/work/").index == "projects"
        with pytest.raises(Invalid):
            call(c, ops.move_page, key, "/work/", "/elsewhere/")
        call(c, ops.update_site, key, {"post_types": [{**kind, "index_template": None}]})
        call(c, ops.spread_settled, key)
        assert ops.sites.get(key).page("/work/") is None
        # Unpublished, it can be taken away; its table, and its posts, stay.
        call(c, ops.unpublish_post, key, rid)
        assert call(c, ops.update_site, key, {"post_types": []})["post_types"] == []
        assert call(c, ops.get_record, rid)["title"] == "Shed"
        # A table another site's post type has isn't taken again.
        other = call(c, ops.create_site, {"name": "Other"})
        made = call(c, ops.update_site, other["key"], {"post_types": [{"name": "Projects"}]})
        assert made["post_types"][0]["table"] == "projects"
        again = call(c, ops.update_site, key, {"post_types": [{"name": "Projects"}]})
        assert again["post_types"][0]["table"] == "projects_2"
        assert project and folder


def test_a_tags_own_templates_over_the_sites(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.renderer = Publishing(ops)
        post = layout(ops, "web_template", "Post", "Title")
        news_post = layout(ops, "web_template", "News Post", "Title")
        news_tag = layout(ops, "web_template", "News Tag", "Tag", "Posts")
        site = call(c, ops.create_site, {"name": "Blog", "template": post})
        key = site["key"]
        call(
            c,
            ops.update_site,
            key,
            {"tag_templates": [{"tag": "News", "template": news_tag, "post_template": news_post}]},
        )

        def add(title: str, *tags: str, **more) -> str:
            made = {"title": title, "date": "2026-01-01T00:00:00Z", "tags": list(tags), **more}
            rid = call(c, ops.create_record, "posts", made)["id"]
            call(c, ops.publish_post, key, rid)
            call(c, ops.spread_settled, key)
            return rid

        add("Big news", "Cats", "news")
        add("Just cats", "Cats")
        own = layout(ops, "web_template", "Own", "Title")
        add("Its own", "news", template=own)
        s = ops.sites.get(key)
        assert s.page("/2026/big-news/").layout == news_post
        assert s.page("/2026/just-cats/").layout == post
        assert s.page("/2026/its-own/").layout == own
        # Only News has a tag page: the site has no Tag Template.
        assert s.page("/tags/news/").layout == news_tag
        assert s.page("/tags/cats/") is None
        tag_t = layout(ops, "web_template", "Tag", "Tag", "Posts")
        call(c, ops.update_site, key, {"tag_template": tag_t})
        call(c, ops.spread_settled, key)
        s = ops.sites.get(key)
        assert (s.page("/tags/cats/").layout, s.page("/tags/news/").layout) == (tag_t, news_tag)
        # Taken away, News's page is drawn in the site's.
        call(c, ops.update_site, key, {"tag_templates": []})
        call(c, ops.spread_settled, key)
        assert ops.sites.get(key).page("/tags/news/").layout == tag_t
        assert call(c, ops.list_posts, key)["posts"][0]["behind"] in (True, False)
        with pytest.raises(Invalid):
            call(c, ops.update_site, key, {"tag_templates": [{"tag": "", "template": tag_t}]})
        with pytest.raises(Invalid):
            dup = [{"tag": "News", "template": tag_t}, {"tag": "news", "template": tag_t}]
            call(c, ops.update_site, key, {"tag_templates": dup})


def test_posts_index_page_and_an_old_site_read_up(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.renderer = Publishing(ops)
        folder = ops.sites.folder
        folder.mkdir(parents=True, exist_ok=True)
        old = {
            "format": "jig.site",
            "version": 3,
            "id": "a1",
            "name": "Old",
            "posts": "posts",
            "pages": [
                {"address": "/2026/one/", "layout": "layout:x", "post": "posts:one", "title": "One"}
            ],
        }
        (folder / "a1.json").write_text(json.dumps(old))
        s = ops.sites.get("a1")
        assert isinstance(s, Site) and s.version == 4
        [posts] = s.types()
        assert (posts.id, posts.table, posts.index_address) == ("posts", "posts", "/posts/")
        assert s.pages[0].post_type == "" and spans.kind_of(s.pages[0]) == "posts"
        assert s.type_for("posts:one") == posts
        # Posts' own index page, once it has an Index Template.
        index = layout(ops, "web_template", "Index", "Posts")
        post = layout(ops, "web_template", "Post", "Title")
        call(c, ops.update_site, "a1", {"template": post, "index_template": index})
        rid = call(c, ops.create_record, "posts", {"title": "Two", "date": "2026-02-01"})["id"]
        call(c, ops.publish_post, "a1", rid)
        call(c, ops.spread_settled, "a1")
        listing = page(ops, "a1", "/posts/")
        assert listing.index == "posts" and [i["title"] for i in listing.values["posts"]] == [
            "Two",
            "One",
        ]
        with pytest.raises(Invalid):
            call(c, ops.update_site, "a1", {"index_address": "/assets/"})


def test_the_endpoint_lists_a_post_types_posts(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _, add, _ = site_with_projects(c)
        add("projects", "Shed", "2026-02-01T00:00:00Z")
        sid = key.removeprefix("site:")
        got = c.get(f"/api/sites/{sid}/posts", params={"type": "projects"}).json()
        assert got["total"] == 1 and got["posts"][0]["type"] == "projects"
        assert c.get(f"/api/sites/{sid}/posts", params={"type": "nope"}).status_code == 404


def test_an_index_page_waits_until_something_else_is_published(tmp_path):
    """A site's index page isn't read until something of its own is: nothing is published until
    the user publishes (docs/library/sites/posts.md#post-types)."""
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.renderer = Publishing(ops)
        index = layout(ops, "web_template", "Index", "Posts")
        post = layout(ops, "web_template", "Post", "Title")
        made = {"name": "Blog", "template": post, "index_template": index}
        key = call(c, ops.create_site, made)["key"]
        call(c, ops.spread, key)
        assert ops.sites.get(key).pages == []
        rid = call(c, ops.create_record, "posts", {"title": "One", "date": "2026-02-01"})["id"]
        call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)
        assert page(ops, key, "/posts/").index == "posts"
        call(c, ops.unpublish_post, key, rid)
        call(c, ops.spread_settled, key)
        assert ops.sites.get(key).pages == []
