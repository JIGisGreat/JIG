"""A site's own Pages (docs/library/sites/a-site.md#a-sites-pages): a Page belongs to one site, a
draft there before it's published; Pages published in several sites before E125 read up; a site's
posts' address; and a Page with No Template. The publish page's browser is a stand-in."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from helpers import OUT, node, sock, state
from helpers import link as hlink
from test_agents import client
from test_assets import doc, grp, run
from test_posts import blog, call
from test_slots import a_page, framed

from jig import sites
from jig.operations import Invalid
from jig.sites import posts


def drafts(ops, key: str) -> list[tuple[str, str]]:
    return [(d["title"], d["address"]) for d in ops.get_site(key)["drafts"]]


def test_a_new_page_is_a_draft_of_its_site_until_its_published(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        # The first of a site with no home is its home; the rest are at their names.
        home = call(c, ops.new_page, key, "Home")
        assert home["address"] == "/"
        made = call(c, ops.new_page, key, "About Us")
        assert made["address"] == "/about-us/" and made["site"] == key
        assert ops.layouts.get(made["layout"]).type == "page"
        assert drafts(ops, key) == [("Home", "/"), ("About Us", "/about-us/")]
        # Another gets an address of its own; a draft's address is changed in its site.
        other = call(c, ops.new_page, key, "About Us")["layout"]
        assert ops.sites.get(key).draft(other).address == "/about-us-2/"
        call(c, ops.set_page_site, other, key, "/team/")
        assert ops.sites.get(key).draft(other).address == "/team/"

        # Published, it's a page of the site and no longer a draft.
        call(c, ops.publish_page, key, made["layout"], "/about-us/")
        assert drafts(ops, key) == [("Home", "/"), ("About Us", "/team/")]
        assert ops.sites.get(key).page("/about-us/") is not None
        # Unpublished, it stays the site's, a draft where it was.
        call(c, ops.unpublish_page, key, "/about-us/")
        assert ("About Us", "/about-us/") in drafts(ops, key)


def test_a_page_belongs_to_one_site(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        other = call(c, ops.create_site, {"name": "Shop"})["key"]
        page = call(c, ops.new_page, key, "About")["layout"]
        with pytest.raises(Invalid, match="is a page of “Blog”"):
            call(c, ops.publish_page, other, page, "/about/")
        # Given to the other site, it's a draft there and no longer here.
        done = call(c, ops.set_page_site, page, other, "")
        assert done["site"] == other and drafts(ops, key) == []
        assert drafts(ops, other) == [("About", "/about/")]
        call(c, ops.publish_page, other, page, "/about/")
        # Published there, it isn't given away until it's unpublished.
        with pytest.raises(Invalid, match="unpublish it there first"):
            call(c, ops.set_page_site, page, key, "")
        call(c, ops.unpublish_page, other, "/about/")
        call(c, ops.set_page_site, page, "", "")
        assert drafts(ops, other) == [] and drafts(ops, key) == []
        # A Page of no site's joins the site it's published in.
        call(c, ops.publish_page, key, page, "/")
        assert ops._page_owners()[page] == ops.sites.get(key).id
        with pytest.raises(Invalid, match="Only a Page"):
            call(c, ops.set_page_site, framed(ops), key, "")


def test_a_page_published_in_several_sites_is_the_first_ones(tmp_path):
    """Before E125 a Page could be published in any number of sites: it's read up as the one it
    was first published in, and the others keep it but publish it no more."""
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        shop = call(c, ops.create_site, {"name": "Shop"})["key"]
        page = a_page(ops)
        for k, when in ((shop, "2026-01-02T00:00:00+00:00"), (key, "2026-01-01T00:00:00+00:00")):
            s = ops.sites.get(k)
            s.pages = [
                sites.Published(address="/about/", layout=page, title="About", published=when)
            ]
            ops.sites.put(s)
        assert ops._page_owners()[page] == ops.sites.get(key).id
        about = ops.get_site(shop)["pages"][0]
        assert about["elsewhere"] == key and ops.get_site(key)["pages"][0]["elsewhere"] == ""
        with pytest.raises(Invalid, match="is a page of “Blog”"):
            call(c, ops.publish_page, shop, page, "/about/")
        # Drawn again with its site all the same, and unpublished there without a draft left.
        call(c, ops.publish_again, shop, ["/about/"])
        call(c, ops.spread_settled, shop)
        assert ops.sites.get(shop).page("/about/").drawn
        call(c, ops.unpublish_page, shop, "/about/")
        assert drafts(ops, shop) == []


def test_a_site_of_version_1_is_read_up_and_a_newer_one_refused(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        folder = ops.sites.folder
        folder.mkdir(parents=True, exist_ok=True)
        old = {"format": "jig.site", "version": 1, "id": "a1", "name": "Old", "pages": []}
        (folder / "a1.json").write_text(json.dumps(old))
        s = ops.sites.get("a1")
        assert s is not None and s.version == 4 and s.drafts == []
        assert s.post_address == "/{year}/{slug}/"
        assert (s.post_types, s.tag_templates, s.index_template) == ([], [], None)
        (folder / "b2.json").write_text(json.dumps({**old, "id": "b2", "version": 5}))
        assert ops.sites.get("b2") is None


def test_a_sites_posts_address(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        first = add(date="2026-03-04T00:00:00Z")
        call(c, ops.publish_post, key, first)
        assert ops.sites.get(key).post_page(first).address == "/2026/hello-world/"
        for bad in ("/news/", "/{when}/{slug}/", "/assets/{slug}/"):
            with pytest.raises(Invalid):
                call(c, ops.update_site, key, {"post_address": bad})
        call(c, ops.update_site, key, {"post_address": "news/{year}/{month}/{slug}"})
        assert ops.sites.get(key).post_address == "/news/{year}/{month}/{slug}/"
        # What's published keeps its address; the next is published at the site's, its slug
        # made unique, and clear of a redirect.
        second = add(title="Hi", date="2026-03-04T00:00:00Z")
        call(c, ops.publish_post, key, second)
        assert ops.sites.get(key).post_page(second).address == "/news/2026/03/hi/"
        call(c, ops.move_post, key, second, "/elsewhere/")
        third = add(title="Hi", date="2026-03-05T00:00:00Z")
        call(c, ops.publish_post, key, third)
        assert ops.sites.get(key).post_page(third).address == "/news/2026/03/hi-2/"
        assert ops.sites.get(key).post_page(first).address == "/2026/hello-world/"
        # Empty is the default again.
        call(c, ops.update_site, key, {"post_address": ""})
        assert ops.sites.get(key).post_address == sites.POST_ADDRESS


def test_made_addresses_fill_the_pattern():
    now = datetime(2026, 7, 9, tzinfo=UTC)
    record = {"title": "Café Day", "date": "2026-02-03"}
    assert posts.made_address(record, now, set(), "/{year}/{month}/{day}/{slug}/") == (
        "/2026/02/03/cafe-day/"
    )
    assert posts.made_address({"title": "X"}, now, {"/x/"}, "/{slug}/") == "/x-2/"


def test_a_page_with_no_template_is_drawn_alone_in_a_site_with_one(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        frame = framed(ops)
        call(c, ops.update_site, key, {"page_template": frame})
        home = a_page(ops, template="none")
        assert ops.layouts.get(home).template == "none"
        call(c, ops.publish_page, key, home, "/")
        assert ops.renderer.jobs[-1]["chain"] == []
        assert ops.sites.get(key).page("/").template == ""
        assert not ops.get_site(key)["pages"][0]["behind"]
        ops.update_layout(home, {"template": None})
        assert ops.get_site(key)["pages"][0]["behind"]


def test_the_nodes_make_a_page_in_a_site_and_give_it_another(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        shop = call(c, ops.create_site, {"name": "Shop"})["key"]
        made = node("n", "sites.new_page", values={"site": key, "name": "Contact"})
        give = node("g", "sites.page_site", values={"site": shop, "address": "/hi/"})
        links = [hlink("n", "layout", "g", "layout"), hlink("g", "address", "out", "r")]
        root = grp([made, give, OUT], links, outputs=[sock("r", "string", "R")])
        done = run(c, doc("pages", {"root": root}))
        assert done["status"] == "succeeded", json.dumps(done)[:2000]
        assert drafts(ops, shop) == [("Contact", "/hi/")] and drafts(ops, key) == []


def test_a_post_isnt_given_a_draft_pages_address(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        year = datetime.now(UTC).year
        layout = call(c, ops.new_page, key, "Hello")["layout"]
        call(c, ops.set_page_site, layout, key, f"/{year}/hello-world/")
        done = call(c, ops.publish_post, key, add())
        assert done["address"] == f"/{year}/hello-world-2/"


def test_a_page_published_over_another_leaves_it_a_draft_of_its_own(tmp_path):
    """Publishing a Page where another is replaces it, and the one replaced stays the site's,
    a draft at an address of its own, named in what's returned."""
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        home = call(c, ops.new_page, key, "Home")["layout"]
        call(c, ops.publish_page, key, home, "/")
        welcome = call(c, ops.new_page, key, "Welcome")["layout"]
        done = call(c, ops.publish_page, key, welcome, "/")
        assert done["replaced"] == {"layout": home, "title": "Home", "draft": "/home/"}
        assert ops.sites.get(key).page("/").layout == welcome
        assert drafts(ops, key) == [("Home", "/home/")]
        # Again by the same Page, nothing is replaced.
        assert "replaced" not in call(c, ops.publish_page, key, welcome, "/")


def test_a_drafts_address_follows_its_name_until_its_typed_or_published(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        home = call(c, ops.new_page, key, "Home")["layout"]
        made = call(c, ops.new_page, key, "Page")
        assert made["address"] == "/page/"
        page = made["layout"]

        def rename(layout: str, name: str) -> None:
            call(c, ops.update_layout, layout, {"name": name})
            call(c, ops.renames_settled)

        rename(page, "About Us")
        assert ops.sites.get(key).draft(page).address == "/about-us/"
        # The home keeps its address; so does a draft whose address was typed.
        rename(home, "Welcome")
        assert ops.sites.get(key).draft(home).address == "/"
        call(c, ops.set_page_site, page, key, "/team/")
        rename(page, "Staff")
        assert ops.sites.get(key).draft(page).address == "/team/"
        # Published, it keeps its address: moving is Move Page's.
        call(c, ops.set_page_site, page, key, "/staff/")
        call(c, ops.publish_page, key, page, "/staff/")
        rename(page, "People")
        assert ops.sites.get(key).page("/staff/") is not None


def test_a_page_named_without_letters_is_at_page(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        call(c, ops.new_page, key, "Home")
        assert call(c, ops.new_page, key, "🌱 ✨")["address"] == "/page/"
        assert call(c, ops.new_page, key, "日本")["address"].startswith("/")
        assert call(c, ops.new_page, key, "日本")["address"] != "/post/"


def test_a_deleted_template_is_none_to_the_site(tmp_path):
    """A template the site names that's deleted is passed over as none, and publishing a post
    with none says so by the site's name rather than the key."""
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        site = ops.sites.get(key)
        assert site.template
        ops.delete_layout(site.template)
        rid = call(c, ops.create_record, site.posts, {"title": "Gone", "date": "2026-01-01"})["id"]
        with pytest.raises(Invalid, match="is gone: choose another"):
            call(c, ops.publish_post, key, rid)
        # Sent back as it was, the deleted one is none.
        got = call(c, ops.update_site, key, {"template": site.template, "name": "Blog 2"})
        assert got["template"] is None and got["name"] == "Blog 2"
