"""A Page drawn in a Web Template, its own components in the template's Slots, and a post's
Body in its Content slot (docs/library/sites/building-a-site.md#slots): the model, read up by
version 7, and what the publish page is asked to draw; its browser a stand-in."""

from __future__ import annotations

import pytest
from test_agents import client
from test_posts import blog, call
from test_spans import params

from jig import layouts
from jig.operations import Invalid

SLOT = {"id": "s", "type": "slot", "props": {"name": {"kind": "static", "value": "Content"}}}


def a_page(ops, *components: dict, **more) -> str:
    data = {"type": "page", "name": "About", "components": list(components), **more}
    return ops.create_layout(data)["key"]


def framed(ops, name: str = "Frame", *names: str) -> str:
    """A Web Template with a header, a Content slot and the parameters `names`."""
    head = {"id": "h", "type": "text"}
    data = {"type": "web_template", "name": name, "components": [head, SLOT]}
    return ops.create_layout({**data, "parameters": params(*names)})["key"]


# ── The model ───────────────────────────────────────────────────────────────


def test_a_pages_own_components_name_their_slot_and_only_there():
    page = layouts.Layout.model_validate(
        {
            "type": "page",
            "template": "abc",
            "components": [{"id": "a", "type": "text", "slot": " Side  bar "}],
        }
    )
    assert (page.template, page.components[0].slot) == ("layout:abc", "Side bar")
    assert (
        "slot"
        not in layouts.Layout.model_validate(
            {"components": [{"id": "a", "type": "text"}]}
        ).model_dump()["components"][0]
    )
    inside = [{"id": "r", "type": "row"}, {"id": "a", "type": "text", "parent": "r", "slot": "X"}]
    with pytest.raises(ValueError, match="only what's on the page itself"):
        layouts.Layout.model_validate({"type": "page", "components": inside})
    with pytest.raises(ValueError, match="only a Page's or a Web Template's"):
        layouts.Layout.model_validate(
            {"type": "widget", "components": [{"id": "a", "type": "text", "slot": "X"}]}
        )
    with pytest.raises(ValueError, match="only a Page or a Web Template is drawn"):
        layouts.Layout.model_validate({"type": "widget", "template": "abc"})
    with pytest.raises(ValueError, match="page size"):
        layouts.Layout.model_validate(
            {"type": "page", "template": "abc", "page": {"w": 100, "h": 100}}
        )


def test_version_6_is_read_up_with_no_template_or_slots():
    old = {"version": 6, "type": "page", "components": [{"id": "a", "type": "text"}]}
    w = layouts.Layout.model_validate(old)
    assert (w.version, w.template, w.components[0].slot) == (layouts.LAYOUT_VERSION, None, None)
    t = layouts.Layout.model_validate({"version": 6, "type": "web_template", "components": [SLOT]})
    assert t.has_slot() and not w.has_slot()


def test_a_page_is_drawn_only_in_a_web_template_and_loses_it_made_another_type(tmp_path):
    with client(tmp_path) as c:
        ops = blog(c)[0]
        slide = ops.create_layout({"type": "page_template", "name": "Slide"})["key"]
        frame = framed(ops)
        key = a_page(ops, {"id": "a", "type": "text", "slot": "Content"})
        with pytest.raises(Invalid, match="drawn in a Web Template"):
            ops.update_layout(key, {"template": slide})
        assert ops.update_layout(key, {"template": frame})["template"] == frame
        made = ops.update_layout(key, {"type": "widget"})
        assert made["template"] is None and "slot" not in made["components"][0]


# ── Publishing ──────────────────────────────────────────────────────────────


def test_a_page_is_drawn_in_its_sites_page_template_or_its_own(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        frame = framed(ops, "Frame", "Latest", "Title")
        with pytest.raises(Invalid, match="drawn in a Web Template"):
            call(c, ops.update_site, key, {"page_template": a_page(ops)})
        call(c, ops.update_site, key, {"page_template": frame})
        home = a_page(ops, {"id": "a", "type": "text"}, parameters=params("Title"))
        call(c, ops.publish_page, key, home, "/", {"Title": "Hi"})
        job = ops.renderer.jobs[-1]
        assert job["chain"] == [frame]
        # The template's Latest is given what spans pages, and its Title the page's, by name.
        assert job["copies"][0]["templates"][frame] == {"latest": [], "title": "Hi"}
        published = ops.sites.get(key).page("/")
        assert published.template == frame and published.spans == {
            f"template/{frame[7:]}/latest": "latest"
        }

        # A post published lists itself in the Page's template's Latest, drawn again.
        rid = add(body="Hi")
        call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)
        again = ops.renderer.jobs[-1]
        assert again["layout"] == home and again["chain"] == [frame]
        latest = again["copies"][0]["templates"][frame]["latest"]
        assert [i["title"] for i in latest] == ["Hello, World!"]

        # Its own template wins over the site's; the page is behind until it's published again.
        other = framed(ops, "Other")
        ops.update_layout(home, {"template": other})
        assert next(p for p in ops.get_site(key)["pages"] if p["address"] == "/")["behind"]
        call(c, ops.publish_again, key, ["/"])
        call(c, ops.spread_settled, key)
        assert ops.sites.get(key).page("/").template == other
        assert ops.renderer.jobs[-1]["chain"] == [other]
        assert not next(p for p in ops.get_site(key)["pages"] if p["address"] == "/")["behind"]


def test_a_page_with_no_template_is_drawn_alone_as_before(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        call(c, ops.publish_page, key, a_page(ops), "/")
        assert ops.renderer.jobs[-1]["chain"] == []
        assert ops.sites.get(key).page("/").template == ""
        assert not ops.get_site(key)["pages"][0]["behind"]


def test_a_posts_body_fills_its_templates_content_slot(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        rid = add(body="Hi there")
        call(c, ops.publish_post, key, rid)
        # Its template has no slot yet: its Body is its parameter's, as before.
        assert ops.renderer.jobs[-1]["copies"][0]["slots"] == {}
        site = ops.sites.get(key)
        post = site.post_page(rid)
        assert post is not None and post.slots == {}

        # Given a slot, Publish Again draws its Body there, from what it was published with.
        ops.update_layout(site.template, {"components": [SLOT]})
        call(c, ops.publish_again, key, [post.address])
        call(c, ops.spread_settled, key)
        assert ops.renderer.jobs[-1]["copies"][0]["slots"] == {"Content": "Hi there"}

        # Published now, its Body is kept with it for the slot.
        call(c, ops.publish_post, key, rid)
        assert ops.renderer.jobs[-1]["copies"][0]["slots"] == {"Content": "Hi there"}
        assert ops.sites.get(key).post_page(rid).slots == {"Content": "Hi there"}
        listed = ops.list_sites()[0]["pages"]
        assert all("slots" not in p for p in listed)


def test_a_post_is_drawn_in_its_own_template_not_the_page_template(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        call(c, ops.update_site, key, {"page_template": framed(ops)})
        call(c, ops.publish_post, key, add(body="Hi"))
        job = ops.renderer.jobs[-1]
        assert job["chain"] == [] and job["layout"] == ops.sites.get(key).template


# ── Templates in templates (docs/library/sites/building-a-site.md#templates-in-templates) ───


def inside(ops, parent: str, name: str, *names: str, slot: str = "Content") -> str:
    """A Web Template drawn in `parent`, its own text filling the parent's `slot` and its own
    Content slot inside, with the parameters `names`."""
    own = {"id": "o", "type": "text", "slot": slot}
    data = {"type": "web_template", "name": name, "template": parent, "components": [own, SLOT]}
    return ops.create_layout({**data, "parameters": params(*names)})["key"]


def test_a_web_template_names_its_parent_and_a_loop_is_refused(tmp_path):
    with client(tmp_path) as c:
        ops = blog(c)[0]
        site = framed(ops, "Site")
        mid = inside(ops, site, "Section")
        inner = inside(ops, mid, "Products")
        got = ops.get_layout(inner)
        assert got["template"] == mid and got["components"][0]["slot"] == "Content"
        # None is none: a template's own `none` is no parent at all.
        alone = ops.create_layout({"type": "web_template", "template": "none"})
        assert alone["template"] is None
        # Drawn in itself, directly or however far out, is refused, and nothing is saved.
        with pytest.raises(Invalid, match="isn't drawn in itself"):
            ops.update_layout(site, {"template": site})
        with pytest.raises(Invalid, match="would be drawn in itself"):
            ops.update_layout(site, {"template": inner})
        assert ops.get_layout(site)["template"] is None
        with pytest.raises(Invalid, match="drawn in a Web Template"):
            ops.update_layout(site, {"template": ops.create_layout({"type": "widget"})["key"]})
        # Made another type, it's drawn in none and its components fill no slot.
        made = ops.update_layout(mid, {"type": "widget"})
        assert made["template"] is None and "slot" not in made["components"][0]


def test_a_template_with_no_slot_isnt_a_parent(tmp_path):
    with client(tmp_path) as c:
        ops = blog(c)[0]
        text = {"id": "t", "type": "text"}
        data = {"type": "web_template", "name": "Bare", "components": [text]}
        bare = ops.create_layout(data)["key"]
        with pytest.raises(Invalid, match="no slot to be drawn in"):
            ops.create_layout({"type": "web_template", "name": "Child", "template": bare})
        child = ops.create_layout({"type": "web_template", "name": "Child"})["key"]
        with pytest.raises(Invalid, match="no slot to be drawn in"):
            ops.update_layout(child, {"template": bare})
        # A Page's own template keeps working without one, and a parent that lost its slot since
        # leaves the template drawn in it saving.
        page = ops.create_layout({"type": "page", "name": "P", "template": bare})
        assert page["template"] == bare
        site = framed(ops, "Site")
        kid = inside(ops, site, "Kid")
        ops.update_layout(site, {"components": [text]})
        assert ops.update_layout(kid, {"name": "Kid 2"})["template"] == site


def test_the_chain_is_followed_with_a_loop_and_a_saved_loop_ends(tmp_path):
    with client(tmp_path) as c:
        ops = blog(c)[0]
        keys = [framed(ops, "T0")]
        for n in range(1, 60):
            keys.append(inside(ops, keys[-1], f"T{n}"))
        chain = ops._template_chain(ops.layouts.get(keys[-1]))
        assert [t.key for t in chain] == keys[::-1]
        # A loop that came in some other way (a file written by hand) ends where it repeats.
        t0 = ops.layouts.get(keys[0])
        ops.layouts.put(t0.model_copy(update={"template": keys[1]}))
        assert len(ops._template_chain(ops.layouts.get(keys[1]))) == 2


def test_a_page_and_a_post_are_drawn_through_a_three_level_chain(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        site = framed(ops, "Site Template", "Pages", "Title")
        section = inside(ops, site, "Section", "Latest")
        products = inside(ops, section, "Products", "Title", "Body", "Price")
        call(c, ops.update_site, key, {"page_template": section})
        home = a_page(ops, {"id": "a", "type": "text"}, parameters=params("Title"))
        call(c, ops.publish_page, key, home, "/", {"Title": "Home"})
        job = ops.renderer.jobs[-1]
        assert job["chain"] == [section, site]
        given = job["copies"][0]["templates"]
        # The page's values reach every template by name; each is given what spans pages.
        assert given[site]["title"] == "Home" and given[site]["pages"][0]["title"] == "About"
        assert given[section] == {"latest": []}
        assert ops.sites.get(key).page("/").template == section

        # A post of a Products type: its record's own fields reach its template by name.
        call(c, ops.update_site, key, {"post_types": [{"name": "Products", "template": products}]})
        rid = call(
            c, ops.create_record, "products", {"title": "Lamp", "body": "A lamp", "price": 42}
        )
        call(c, ops.publish_post, key, rid["id"])
        job = ops.renderer.jobs[-1]
        assert (job["layout"], job["chain"]) == (products, [section, site])
        copy = job["copies"][0]
        assert copy["values"]["price"] == 42 and copy["values"]["title"] == "Lamp"
        assert copy["slots"] == {"Content": "A lamp"}
        # Outer templates take the post template's values by name, and what spans pages.
        assert copy["templates"][site]["title"] == "Lamp"
        assert [p["title"] for p in copy["templates"][site]["pages"]] == ["About"]
        post = ops.sites.get(key).post_page(rid["id"])
        assert post is not None and post.values["price"] == 42


def test_an_outer_template_changed_marks_every_page_under_it_behind(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        site = framed(ops, "Site Template")
        posts = inside(ops, site, "Post Template", "Title")
        call(c, ops.update_site, key, {"page_template": site, "template": posts})
        call(c, ops.publish_page, key, a_page(ops), "/")
        rid = add(body="Hi")
        call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)
        assert not any(p["behind"] for p in ops.get_site(key)["pages"])
        assert not call(c, ops.list_posts, key)["posts"][0]["behind"]

        # The outermost changes: the Page in it and the post two levels in are behind.
        ops.update_layout(site, {"name": "Site Template 2"})
        assert all(p["behind"] for p in ops.get_site(key)["pages"])
        assert call(c, ops.list_posts, key)["posts"][0]["behind"]

        # Publish Again draws them through the chain as it is now.
        n = len(ops.renderer.jobs)
        call(c, ops.publish_again, key)
        call(c, ops.spread_settled, key)
        assert {tuple(j["chain"]) for j in ops.renderer.jobs[n:]} == {(site,)}
        assert not any(p["behind"] for p in ops.get_site(key)["pages"])

        # A parent given later: behind again, and drawn in it.
        outer = framed(ops, "Outer")
        ops.update_layout(site, {"template": outer})
        assert all(p["behind"] for p in ops.get_site(key)["pages"])
        call(c, ops.publish_again, key, ["/"])
        call(c, ops.spread_settled, key)
        assert ops.renderer.jobs[-1]["chain"] == [site, outer]
