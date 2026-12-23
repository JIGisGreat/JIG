"""A site started from Simple Site (docs/library/sites/a-site.md#starters): Essentials' templates
appended and set as its own, named for it, a second site given fresh copies, its sample Pages and
post made as drafts, and its pages, posts and index drawn through the chain; the browser a
stand-in."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from helpers import OUT, link, node, sock, state
from test_agents import client
from test_assets import doc, grp, run
from test_post_types import page as published
from test_posts import call
from test_sites import Publishing

from jig import sharing
from jig.operations import Invalid, NotFound

SHIPPED = Path(sharing.__file__).parents[1] / "defaults"
PARTS = {
    "simple-site-header",
    "simple-site-footer",
    "simple-site-template",
    "simple-page-template",
    "simple-side-page-template",
    "simple-post-template",
    "simple-posts-index",
}


@pytest.fixture(name="shipped")
def shipped_defaults(monkeypatch):
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", SHIPPED)


def test_the_starter_ships_as_a_chain_of_web_templates(shipped, tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        got = {lid: ops.layouts.get(lid) for lid in PARTS}
        assert all(got.values()), "seeded on a first start"
        site = got["simple-site-template"]
        assert site and site.type == "web_template" and site.template is None and site.has_slot()
        pages = ("simple-page-template", "simple-side-page-template", "simple-post-template")
        for lid in (*pages, "simple-posts-index"):
            w = got[lid]
            assert w and w.type == "web_template" and w.template == "layout:simple-site-template"
            # Its own components fill the site template's Content; a page's and a post's have a
            # Content of their own, for a Page's components and a post's Body.
            assert all(x.slot == "Content" for x in w.components if x.parent is None)
            assert w.has_slot() == (lid != "simple-posts-index")
        side = got["simple-side-page-template"]
        assert side and {x.props["name"].value for x in side.components if x.type == "slot"} == {
            "Content",
            "Side",
        }
        # The index shows each post's title, linked, and its date, a Repeat over its Posts.
        index = got["simple-posts-index"]
        assert index
        each = {x.id: x for x in index.components}
        assert each["posts"].type == "repeat" and each["posts"].props["items"].param == "posts"
        assert each["date"].parent == "entry" and each["date"].props["text"].field == "date"
        assert each["title"].props["link"].field == "link"
        post = got["simple-post-template"]
        assert post and {p.name for p in post.parameters} == {"Title", "Date", "Tags"}
        assert {c.widget for c in site.components if c.type == "widget"} == {
            "layout:simple-site-header",
            "layout:simple-site-footer",
        }


def test_a_site_started_from_simple_site_uses_them_named_for_it(shipped, tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.renderer = Publishing(ops)
        made = call(c, ops.create_site, {"name": "Garden Notes", "starter": "simple"})
        # The seeded copies were as shipped, so they're used, and made the site's.
        assert made["page_template"] == "layout:simple-page-template"
        assert made["template"] == "layout:simple-post-template"
        assert made["index_template"] == "layout:simple-posts-index"
        assert ops.layouts.get("simple-site-template").name == "Garden Notes Site Template"
        header = ops.layouts.get("simple-site-header")
        brand = next(x for x in header.components if x.id == "brand")
        assert brand.props["text"].value == "Garden Notes"

        # A second site gets fresh copies, its chain its own.
        other = call(c, ops.create_site, {"name": "Recipes", "starter": "Simple"})
        page = ops.layouts.get(other["page_template"][7:])
        assert other["page_template"] != made["page_template"]
        assert page.name == "Recipes Page Template"
        frame = ops.layouts.get(page.template[7:])
        assert frame.id != "simple-site-template" and frame.name == "Recipes Site Template"
        post = ops.layouts.get(other["template"][7:])
        assert post.template == page.template, "both drawn in the one site template"
        widgets = [x.widget for x in frame.components if x.type == "widget"]
        assert "layout:simple-site-header" not in widgets
        assert ops.layouts.get(widgets[0][7:]).name == "Recipes Header"

        # A template given is kept over the starter's.
        mine = ops.create_layout({"type": "web_template", "name": "Mine"})["key"]
        third = call(c, ops.create_site, {"name": "Third", "starter": "simple", "template": mine})
        assert third["template"] == mine and third["page_template"] != made["page_template"]


def test_a_simple_site_comes_with_sample_pages_and_a_post_as_drafts(shipped, tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        made = call(c, ops.create_site, {"name": "Garden Notes", "starter": "simple"})
        home, about = made["samples"]["pages"]
        site = ops.get_site(made["key"])
        # Drafts at their addresses, nothing published; the menu names them and Posts' index.
        assert site["pages"] == []
        drafts = {d["layout"]: (d["address"], d["title"]) for d in site["drafts"]}
        assert drafts == {home: ("/", "Home"), about: ("/about/", "About")}
        assert site["menu"] == [f"page:{home}", f"page:{about}", "index:posts"]
        # Home is drawn in the site's Page Template, About in the Side Page Template.
        h, a = ops.layouts.get(home[7:]), ops.layouts.get(about[7:])
        assert h.template is None and a.template == "layout:simple-side-page-template"
        assert {x.slot for x in h.components if x.parent is None} == {"Content"}
        assert {x.slot for x in a.components if x.parent is None} == {"Content", "Side"}
        assert next(x for x in h.components if x.id == "welcome").props["text"].value == (
            "Welcome to Garden Notes"
        )
        latest = next(x for x in h.components if x.type == "linklist")
        assert latest.props["items"].param == "latest"
        assert any(x.type == "image" for x in a.components)
        # The sample post, a draft record in its posts table.
        (rid,) = made["samples"]["posts"]
        post = call(c, ops.get_record, rid)
        assert (post["title"], post["status"]) == ("A Sample Post", "draft")
        assert call(c, ops.list_posts, made["key"])["posts"][0]["status"] == "draft"

        # A second site's About is in its own copy of the Side Page Template.
        other = call(c, ops.create_site, {"name": "Recipes", "starter": "simple"})
        theirs = ops.layouts.get(other["samples"]["pages"][1][7:])
        assert theirs.template not in (None, a.template)
        assert ops.layouts.get(theirs.template[7:]).name == "Recipes Side Page Template"


def test_the_samples_publish_through_the_starters_chain(shipped, tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.renderer = Publishing(ops)
        site = call(c, ops.create_site, {"name": "Garden Notes", "starter": "simple"})
        key = site["key"]
        home, about = site["samples"]["pages"]
        (rid,) = site["samples"]["posts"]
        call(c, ops.publish_post, key, rid)
        job = ops.renderer.jobs[-1]
        assert job["layout"] == "layout:simple-post-template"
        assert job["chain"] == ["layout:simple-site-template"]
        given = job["copies"][0]["values"]
        assert (given["title"], given["date"][:2]) == ("A Sample Post", "20")
        call(c, ops.publish_page, key, home, "/")
        job = ops.renderer.jobs[-1]
        assert job["chain"] == ["layout:simple-page-template", "layout:simple-site-template"]
        assert [i["title"] for i in job["copies"][0]["values"]["latest"]] == ["A Sample Post"]
        call(c, ops.publish_page, key, about, "/about/")
        job = ops.renderer.jobs[-1]
        assert job["chain"] == ["layout:simple-side-page-template", "layout:simple-site-template"]
        call(c, ops.spread_settled, key)
        # The index lists the post with its date.
        index = published(ops, key, "/posts/")
        assert index.layout == "layout:simple-posts-index"
        (item,) = index.values["posts"]
        assert item["title"] == "A Sample Post" and item["date"][:2] == "20"
        assert ops.get_site(key)["drafts"] == []


def test_an_unknown_starter_or_a_refused_site_appends_nothing(shipped, tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        before = len(ops.list_layouts())
        with pytest.raises(Invalid, match="no starter"):
            call(c, ops.create_site, {"name": "X", "starter": "fancy"})
        with pytest.raises(Invalid, match="https://"):
            call(c, ops.create_site, {"name": "X", "starter": "simple", "address": "nowhere"})
        call(c, ops.create_site, {"name": "Taken", "starter": "simple"})
        with pytest.raises(Invalid):
            call(c, ops.create_site, {"name": "Y", "starter": "simple", "address": "ftp://x"})
        # Only the one made: its two sample Pages.
        assert len(ops.list_layouts()) == before + 2
        assert len(ops.list_sites()) == 1


def test_without_essentials_starters_the_site_is_refused(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        with pytest.raises(NotFound, match="simple-"):
            call(c, ops.create_site, {"name": "X", "starter": "simple"})
        assert ops.list_sites() == []


def test_the_node_starts_a_site_from_simple_site(shipped, tmp_path):
    with client(tmp_path) as c:
        values = {"name": "Garden Notes", "starter": "simple"}
        root = grp(
            [node("s", "sites.create", values=values), OUT],
            [link("s", "site", "out", "r")],
            outputs=[sock("r", "string", "R")],
        )
        made = run(c, doc("start", {"root": root}))
        assert made["status"] == "succeeded", json.dumps(made)[:3000]
        site = state(c).ops.get_site(made["outputs"]["r"])
        assert site["page_template"] == "layout:simple-page-template"
