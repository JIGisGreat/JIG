"""A site's posts (docs/library/sites/posts.md): records in its posts table, drawn in a Page
Template when published (a stand-in for the publish page's browser), given an address, moved
with a redirect, unpublished, scheduled and published when their time comes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from helpers import state
from test_agents import client
from test_sites import Publishing, a_page

from jig.operations import Invalid, NotFound
from jig.sites import files as site_files
from jig.sites import posts, spans


def call(c: TestClient, fn, *args):
    assert c.portal is not None
    return c.portal.call(fn, *args)


def a_template(ops) -> str:
    return ops.create_layout(
        {
            "type": "web_template",
            "name": "Post",
            "parameters": [
                {"id": "t", "name": "Title", "type": "string"},
                {"id": "b", "name": "Body", "type": "string"},
                {"id": "d", "name": "Date", "type": "string"},
            ],
        }
    )["key"]


def blog(c: TestClient):
    """A site with a template for its posts, and a way to add a post."""
    ops = state(c).ops
    ops.renderer = Publishing(ops)
    site = call(c, ops.create_site, {"name": "Blog", "template": a_template(ops)})

    def add(**data) -> str:
        made = call(c, ops.create_record, site["posts"], {"title": "Hello, World!", **data})
        return made["id"]

    return ops, site["key"], ops.sites.files(site["id"]), add


def test_a_post_is_drawn_in_its_template_and_given_an_address(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, add = blog(c)
        rid = add(body="Hi")
        done = call(c, ops.publish_post, key, rid)
        year = datetime.now(UTC).year
        assert done["address"] == f"/{year}/hello-world/" and done["status"] == "published"
        assert (folder / str(year) / "hello-world" / "index.html").is_file()
        job = ops.renderer.jobs[-1]
        assert job["layout"] == ops.get_site(key)["template"]
        given = job["copies"][0]["values"]
        assert (given["t"], given["b"], given["d"][:4]) == ("Hello, World!", "Hi", str(year))
        record = call(c, ops.get_record, rid)
        assert (record["status"], record["address"]) == ("published", done["address"])
        assert record["$kinds"]["date"] == "datetime"
        [listed] = call(c, ops.list_posts, key)["posts"]
        assert (listed["id"], listed["changed"]) == (rid, False)
        assert ops.get_site(key)["pages"][0]["post"] == rid
        # A change to its record is marked until it's published again.
        call(c, ops.update_record, rid, {"body": "Hi again"})
        assert call(c, ops.list_posts, key)["posts"][0]["changed"] is True
        call(c, ops.publish_post, key, rid)
        assert call(c, ops.list_posts, key)["posts"][0]["changed"] is False
        # Another post of the same title in the same year gets an address of its own.
        assert call(c, ops.publish_post, key, add())["address"] == f"/{year}/hello-world-2/"


def test_a_post_published_at_another_address_leaves_a_redirect(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, add = blog(c)
        rid = add(address="/hello/", template="")
        call(c, ops.publish_post, key, rid)
        call(c, ops.update_record, rid, {"address": "/greetings/"})
        call(c, ops.publish_post, key, rid)
        site = ops.get_site(key)
        assert [p["address"] for p in site["pages"]] == ["/greetings/"]
        assert site["redirects"] == {"/hello/": "/greetings/"}
        assert "refresh" in site_files.page_file(folder, "/hello/").read_text()


def test_moving_and_unpublishing_keep_its_record_in_step(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        rid = add(address="/a/")
        call(c, ops.publish_post, key, rid)
        call(c, ops.move_post, key, rid, "/b/")
        assert call(c, ops.get_record, rid)["address"] == "/b/"
        call(c, ops.move_page, key, "/b/", "/c/")
        assert call(c, ops.get_record, rid)["address"] == "/c/"
        assert call(c, ops.list_posts, key)["posts"][0]["changed"] is False
        assert ops.get_site(key)["redirects"] == {"/a/": "/c/", "/b/": "/c/"}
        call(c, ops.unpublish_page, key, "/c/")
        assert call(c, ops.get_record, rid)["status"] == "draft"
        # A draft's address is only its record's, but not one a page has.
        call(c, ops.publish_page, key, a_page(ops), "/taken/")
        with pytest.raises(Invalid):
            call(c, ops.move_post, key, rid, "/taken/")
        assert call(c, ops.move_post, key, rid, "/d/")["address"] == "/d/"
        call(c, ops.publish_post, key, rid)
        assert call(c, ops.unpublish_post, key, rid)["status"] == "draft"
        assert [p["address"] for p in ops.get_site(key)["pages"]] == ["/taken/"]


def test_a_scheduled_post_is_published_when_its_time_comes(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        rid = add()
        at = datetime.now(UTC) + timedelta(days=1)
        got = call(c, ops.schedule_post, key, rid, at.isoformat())
        assert got["status"] == "scheduled" and not got["url"]
        assert call(c, ops.publish_due_posts, datetime.now(UTC)) == []
        assert call(c, ops.publish_due_posts, at + timedelta(seconds=1)) == [rid]
        assert call(c, ops.get_record, rid)["status"] == "published"
        with pytest.raises(Invalid):
            call(c, ops.schedule_post, key, rid, at.isoformat())
        # One whose time has come is published at once; one put off is a draft again.
        late = add(title="Late")
        assert call(c, ops.schedule_post, key, late, "2020-01-01T00:00:00Z")["address"] == (
            "/2020/late/"
        )
        later = add(title="Later")
        call(c, ops.schedule_post, key, later, at.isoformat())
        assert call(c, ops.unpublish_post, key, later)["status"] == "draft"
        with pytest.raises(Invalid):
            call(c, ops.schedule_post, key, later, "next week")


def test_what_isnt_a_post_or_has_nothing_to_draw_it_is_refused(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        other = call(c, ops.create_record, "notes", {"title": "x"})["id"]
        with pytest.raises(Invalid):
            call(c, ops.publish_post, key, other)
        with pytest.raises(NotFound):
            call(c, ops.publish_post, key, "posts:nothing")
        with pytest.raises(Invalid):
            call(c, ops.publish_post, key, add(template=a_page(ops)))
        with pytest.raises(Invalid):
            call(c, ops.update_site, key, {"template": a_page(ops)})
        with pytest.raises(Invalid):
            call(c, ops.update_site, key, {"posts": "no posts"})
        bare = call(c, ops.create_site, {"name": "Bare"})
        assert bare["posts"] == "posts_2" and bare["template"] is None
        with pytest.raises(Invalid):
            call(c, ops.publish_post, bare["key"], add())
        call(c, ops.publish_page, key, a_page(ops), "/taken/")
        with pytest.raises(Invalid):
            call(c, ops.publish_post, key, add(address="/taken/"))


def test_the_endpoints_list_and_publish_posts(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        sid = key.removeprefix("site:")
        rid = add()
        done = c.post(f"/api/sites/{sid}/posts/publish", json={"post": rid}).json()
        assert done["status"] == "published"
        listed = c.get(f"/api/sites/{sid}/posts").json()
        assert listed["total"] == 1 and listed["posts"][0]["id"] == rid
        moved = c.post(f"/api/sites/{sid}/posts/move", json={"post": rid, "to": "/x/"}).json()
        assert moved["address"] == "/x/"
        assert c.post(f"/api/sites/{sid}/posts/unpublish", json={"post": rid}).status_code == 200
        res = c.post(f"/api/sites/{sid}/posts/schedule", json={"post": rid, "at": "soon"})
        assert res.status_code == 400


@pytest.mark.parametrize(
    ("title", "made"),
    [
        ("Hello, World!", "hello-world"),
        ("Café au lait", "cafe-au-lait"),
        ("!!!", "post"),
        ("日本", posts.slug("日本")),
    ],
)
def test_a_title_is_made_an_address(title, made):
    now = datetime(2026, 5, 1, tzinfo=UTC)
    assert posts.made_address({"title": title}, now, set()) == f"/2026/{made}/"
    taken = {f"/2025/{made}/"}
    assert posts.made_address({"title": title, "date": "2025-02-03"}, now, taken) == (
        f"/2025/{made}-2/"
    )


def test_tags_and_titles_in_another_script_are_told_apart():
    """Nothing of `日本` or `Россия` is left as ASCII: each is a hash of its own, one for any
    case of it (H88)."""
    japan, russia = posts.slug("日本"), posts.slug("Россия")
    assert len({japan, russia, "post"}) == 3 and len(japan) == 8
    assert posts.slug(" россия ") == russia
    assert spans.tag_list("日本, 中国, РОССИЯ, Россия") == ["日本", "中国", "РОССИЯ"]
    assert spans.tag_address("日本") == f"/tags/{japan}/"


def test_tags_and_titles_that_mix_scripts_are_told_apart():
    """What's left out of a title in two scripts is hashed after what's left, so `日本 2026` and
    `中国 2026` aren't both `2026`; `ß` is `ss`, as its case folds (H89)."""
    japan = posts.slug("日本")
    assert posts.slug("日本 2026") == f"2026-{japan}"
    assert posts.slug("中国 2026") not in (posts.slug("日本 2026"), "2026")
    assert posts.slug("Café 日本") == f"cafe-{japan}" != posts.slug("Café 中国")
    assert posts.slug("CAFÉ 日本") == posts.slug("café 日本")
    assert posts.slug("Straße") == "strasse" and posts.slug("Café au lait") == "cafe-au-lait"
    long = posts.slug("x" * 100 + " 日本")
    assert len(long) <= 80 and long.endswith(f"-{japan}")
    assert spans.tag_list("日本 2026, 中国 2026") == ["日本 2026", "中国 2026"]


def test_latin_letters_are_spelled_out_and_symbols_left_out():
    """`ø` is `o`, as English writes it, and a symbol or an emoji isn't hashed, so `cats 🐈` is
    the tag `cats` is (H89's review)."""
    assert [posts.slug(t) for t in ("Søren", "Łódź", "Æsir", "Þór")] == [
        "soren",
        "lodz",
        "aesir",
        "thor",
    ]
    assert posts.slug("Launch day 🚀") == "launch-day" and posts.slug("10°C") == "10c"
    assert posts.slug("🐈") == "post" and posts.slug("Prices in €") == "prices-in"
    assert spans.tag_list("cats, cats 🐈, Cats") == ["cats"]


def test_a_posts_template_asks_for_fields_beside_those_jig_fills(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        names = ["Title", "Body", "Hero Image", "Latest Projects", "All Tags", "Image", "Type"]
        parameters = [{"id": f"p{i}", "name": n, "type": "string"} for i, n in enumerate(names)]
        template = ops.create_layout(
            {"type": "web_template", "name": "Post", "parameters": parameters}
        )["key"]
        types = [{"name": "Projects"}]
        site = call(c, ops.create_site, {"name": "Blog", "template": template})
        call(c, ops.update_site, site["key"], {"post_types": types})
        record = {"title": "Cats", "image": "cat.png"}
        rid = call(c, ops.create_record, site["posts"], record)["id"]

        got = call(c, ops.post_fields, site["key"], rid)
        assert got["template"] == template
        fields = {f["param"]["name"]: f["key"] for f in got["fields"]}
        assert fields == {"Hero Image": "hero_image", "Image": "image", "Type": "type"}
        # A field the record has is matched as the post's page matches it, by id first.
        call(c, ops.update_record, rid, {"HeroImage": "a.png", "p6": "x"})
        r = c.get(f"/api/sites/{site['id']}/posts/fields", params={"post": rid})
        fields = {f["param"]["name"]: f["key"] for f in r.json()["fields"]}
        assert fields["Hero Image"] == "HeroImage" and fields["Type"] == "p6"


def test_a_post_with_no_template_or_a_gone_one_asks_for_no_fields(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        site = call(c, ops.create_site, {"name": "Blog"})
        types = [{"name": "Posts 2", "table": "more"}]
        call(c, ops.update_site, site["key"], {"post_types": types})
        rid = call(c, ops.create_record, site["posts"], {"title": "Cats"})["id"]
        got = call(c, ops.post_fields, site["key"], rid)
        assert got == {"template": "", "fields": [], "others": []}

        template = a_template(ops)
        call(c, ops.update_record, rid, {"template": template})
        ops.layouts.delete(template.split(":", 1)[1])
        got = call(c, ops.post_fields, site["key"], rid)
        assert got == {"template": template, "fields": [], "others": []}


@pytest.mark.parametrize(
    "name,made",
    [
        ("Hero Image", "hero_image"),
        (" Price ($) ", "price"),
        ("Sub-title_2", "sub_title_2"),
        ("Légende", "légende"),
        ("$id", "p1"),
        ("?!", "p1"),
        ("", "p1"),
    ],
)
def test_a_parameters_new_field_is_named_as_a_fields_is(name, made):
    assert posts.new_field(name, "p1") == made


def test_parameters_that_would_share_a_new_field_are_kept_apart(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        # Summary, Template and Unlisted are JIG's own; "Title?" would otherwise take the title.
        names = ["Price ($)", "Price (€)", "Price", "Summary", "Template", "Unlisted", "Title?"]
        parameters = [{"id": f"p{i}", "name": n, "type": "string"} for i, n in enumerate(names)]
        template = ops.create_layout(
            {"type": "web_template", "name": "Post", "parameters": parameters}
        )["key"]
        site = call(c, ops.create_site, {"name": "Blog", "template": template})
        rid = call(c, ops.create_record, site["posts"], {"title": "Cats"})["id"]

        def fields() -> dict[str, str]:
            got = call(c, ops.post_fields, site["key"], rid)["fields"]
            return {f["param"]["name"]: f["key"] for f in got}

        # The one named as the field is has it; the others, their ids.
        want = {"Price ($)": "p0", "Price (€)": "p1", "Price": "price", "Title?": "p6"}
        assert fields() == want
        call(c, ops.update_record, rid, {"price": "1", "p0": "2", "p1": "3"})
        assert fields() == want


@pytest.mark.parametrize("order", [("a", "b"), ("b", "a")])
def test_two_parameters_of_one_field_keep_apart_once_written(tmp_path, order):
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.renderer = Publishing(ops)
        parameters = [
            {"id": "a", "name": "Hero Image", "type": "string"},
            {"id": "b", "name": "hero-image", "type": "string"},
        ]
        template = ops.create_layout(
            {"type": "web_template", "name": "Post", "parameters": parameters}
        )["key"]
        site = call(c, ops.create_site, {"name": "Blog", "template": template})
        rid = call(c, ops.create_record, site["posts"], {"title": "Cats"})["id"]

        def fields() -> dict[str, str]:
            got = call(c, ops.post_fields, site["key"], rid)["fields"]
            return {f["param"]["id"]: f["key"] for f in got}

        want = fields()
        assert want == {"a": "hero_image", "b": "b"}
        written = {"a": "one", "b": "two"}
        given: dict = {}
        for pid in order:
            call(c, ops.update_record, rid, {want[pid]: written[pid]})
            assert fields() == want
            call(c, ops.publish_post, site["key"], rid)
            given = ops.renderer.jobs[-1]["copies"][0]["values"]
            # One with nothing written yet isn't given the other's.
            assert given.get(pid) == written[pid]
            other = "b" if pid == "a" else "a"
            assert given.get(other) in (None, written[other])
        assert (given["a"], given["b"]) == ("one", "two")


def test_the_sidebar_is_told_of_fields_the_template_leaves_and_names_a_list_replaces(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        names = ["Link", "Type", "URL", "Cover"]
        parameters = [{"id": f"p{i}", "name": n, "type": "string"} for i, n in enumerate(names)]
        template = ops.create_layout(
            {"type": "web_template", "name": "Post", "parameters": parameters}
        )["key"]
        site = call(c, ops.create_site, {"name": "Blog", "template": template})
        record = {"title": "Cats", "image": "c.png", "hero_image": "cat.png", "empty": ""}
        rid = call(c, ops.create_record, site["posts"], record)["id"]
        got = call(c, ops.post_fields, site["key"], rid)
        said = {f["param"]["name"]: f["replaced"] for f in got["fields"]}
        assert said == {"Link": "list", "Type": "list", "URL": "list_posts", "Cover": None}
        # Its value is shown though no parameter takes it; JIG's own fields aren't.
        assert got["others"] == ["hero_image"]


def test_the_posts_endpoint_leaves_record_fields_out_unless_asked(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        add(notes="N", body="B")
        sid = ops.sites.get(key).id
        [bare] = c.get(f"/api/sites/{sid}/posts").json()["posts"]
        assert "notes" not in bare and "body" not in bare and bare["title"] == "Hello, World!"
        [whole] = c.get(f"/api/sites/{sid}/posts", params={"fields": True}).json()["posts"]
        assert whole["notes"] == "N" and "body" not in whole
