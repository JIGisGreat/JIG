"""Addresses in and of a site (docs/library/sites/publishing.md#publishing-a-page,
docs/library/sites/a-site.md#what-a-site-holds): a page's told apart ignoring case and kept to a
length a folder's name can have; a site's own address checked, and one inside another's said; and
the public server's answer for a named site's home. The publish page's browser is a stand-in."""

from __future__ import annotations

import asyncio

import pytest
from test_public_server import published, reader
from test_sites import a_page, publishing, shot

from jig import sites
from jig.messages import Wrong
from jig.operations import Invalid


def test_an_address_part_too_long_for_a_folder_is_refused():
    assert sites.address_of("/" + "a" * 200 + "/") == "/" + "a" * 200 + "/"
    with pytest.raises(Wrong, match="at most 200 characters"):
        sites.address_of("/" + "a" * 256 + "/")


def test_addresses_differing_only_in_case_are_one(tmp_path):
    """`/About/` is the page at `/about/`: published there it replaces it, and it's found by
    either for moving, unpublishing and visibility."""
    ops, key, _ = publishing(tmp_path)
    page = a_page(ops)
    asyncio.run(ops.publish_page(key, page, "/about/"))
    done = asyncio.run(ops.publish_page(key, page, "/About/"))
    assert done["address"] == "/about/"
    assert [p.address for p in ops.sites.get(key).pages] == ["/about/"]
    asyncio.run(ops.set_visibility(key, "/ABOUT/", "unlisted"))
    assert ops.sites.get(key).page("/about/").unlisted
    with pytest.raises(Invalid, match="a page at"):
        other = a_page(ops, name="Team")
        asyncio.run(ops.publish_page(key, other, "/team/"))
        asyncio.run(ops.move_page(key, "/team/", "/About/"))
    asyncio.run(ops.unpublish_page(key, "/About/"))
    assert ops.sites.get(key).page("/about/") is None


@pytest.mark.parametrize(
    ("address", "says"),
    [
        ("https://ex .com", "no spaces"),
        ("ftp://ex.com", "starts with https://"),
        ("https://user:pw@ex.com", "no name or password"),
        ("https://ex.com/?q=1", r"no \? or #"),
        ("https://ex.com/#top", r"no \? or #"),
        ("https://-ex.com", "isn't a host's name"),
        ("https://ex..com", "isn't a host's name"),
        ("https://ex.com/a/../b", "no . or .."),
        ("https://ex.com/%2e%2e/b", "no . or .."),
        ("https://ex.com/a b", "no spaces"),
        ("https://ex.com/a%20b", "letters, digits"),
        ("https://ex.com:99999", "isn't a web address"),
    ],
)
def test_a_site_address_that_cant_be_served_is_refused_saying_why(tmp_path, address, says):
    ops, key, _ = publishing(tmp_path)
    with pytest.raises(Invalid, match=says):
        asyncio.run(ops.update_site(key, {"address": address}))


@pytest.mark.parametrize(
    "address",
    ["https://ex.com", "http://ex.com/blog/", "https://127.0.0.1:8080/a", "https://[::1]/x"],
)
def test_a_site_address_that_can_be_served_is_kept(tmp_path, address):
    ops, key, _ = publishing(tmp_path)
    got = asyncio.run(ops.update_site(key, {"address": address}))
    assert got["address"] == address.rstrip("/")


def test_a_taken_address_is_said_as_the_other_site_has_it(tmp_path):
    ops, _, _ = publishing(tmp_path, address="https://Ex.com/")
    with pytest.raises(Invalid, match="has the address https://Ex.com already"):
        asyncio.run(ops.create_site({"name": "Shop", "address": "https://ex.com"}))


def test_a_site_inside_anothers_address_is_said_by_both(tmp_path):
    """The public server serves the inner site under its path, so what the outer publishes
    there isn't read: each says so (docs/library/sites/public-server.md#which-site)."""
    ops, key, _ = publishing(tmp_path, address="https://ex.com")
    shop = asyncio.run(ops.create_site({"name": "Shop", "address": "https://ex.com/shop"}))
    asyncio.run(ops.create_site({"name": "Far", "address": "https://other.com/shop"}))
    outer = ops.get_site(key)["nested"]
    inner = ops.get_site(shop["key"])["nested"]
    assert [(n["name"], n["within"]) for n in outer] == [("Shop", False)]
    assert [(n["name"], n["within"]) for n in inner] == [("Blog", True)]
    listed = {s["name"]: len(s["nested"]) for s in ops.list_sites()}
    assert listed == {"Blog": 1, "Far": 0, "Shop": 1}


def test_a_sites_name_is_needed_and_kept_short(tmp_path):
    ops, key, _ = publishing(tmp_path)
    with pytest.raises(Invalid, match="^A site needs a name$"):
        asyncio.run(ops.update_site(key, {"name": "  "}))
    with pytest.raises(Invalid, match="at most 100 characters"):
        asyncio.run(ops.update_site(key, {"name": "x" * 5000}))


def test_a_named_sites_home_wins_over_a_site_whose_id_is_its_path(tmp_path):
    ops, site = published(tmp_path, address="https://jig.example/blog")
    other = asyncio.run(ops.create_site({"id": "blog", "name": "Shop"}))
    ops.renderer.gives = shot("For sale")
    asyncio.run(ops.publish_page(other["key"], a_page(ops), "/"))
    got = reader(ops, "jig.example").get("/blog/")
    assert got.status_code == 200 and "Hello" in got.text
    # Elsewhere, the other site is read by its id as ever.
    assert "For sale" in reader(ops, "localhost").get("/blog/").text
    assert site["key"]
