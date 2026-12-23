"""Links to a site's own pages (docs/library/sites/publishing.md#links-to-the-sites-pages): kept by
target (`page:<layout key>`), resolved when a page is drawn to where it's published now, a page that
links to one drawn again when it moves, one not published resolved to nothing and said so; and
the site's Pages list, for a menu. The publish page's browser is a stand-in that says which
targets the page used, as the real one does from its links and Markdown."""

from __future__ import annotations

import json
import re

import pytest
from fastapi.testclient import TestClient
from helpers import OUT, node, sock, state
from helpers import link as hlink
from test_agents import client
from test_assets import doc, grp, run
from test_sites import Publishing, shot
from test_spans import call, params

from jig.operations import Invalid
from jig.sites import links

FOUND = re.compile(r"\b(?:page|post|tag):[^\s)\]\"']+")


class Linking(Publishing):
    """A stand-in that uses every target named in what it draws: the layout's and its
    template's components (a Link, a Markdown text), and the values it's given."""

    async def draw(self, page, format: str) -> list[bytes]:
        job = self.ops.print_job(page.cookie[1])
        if job.get("missing"):
            return await super().draw(page, format)
        self.asked.append((page, format))
        self.jobs.append(job)
        text = json.dumps(job["copies"])
        forms = []
        for key in (job["layout"], job.get("template")):
            w = self.ops.layouts.get(key) if key else None
            if w is not None:
                text += json.dumps([c.model_dump(mode="json") for c in w.components])
                forms += [
                    _form(c.id, c.props, job["links"]) for c in w.components if c.type == "form"
                ]
        used = sorted(set(FOUND.findall(text)))
        return [json.dumps({**shot(), "links": used, "forms": forms}).encode()]


def _form(cid: str, props: dict, known: dict[str, str]) -> dict:
    """A Form as the publish page tells it: its Then Go To, a target, where that page is now."""
    then = props.get("then")
    then = str(getattr(then, "value", None) or "")
    return {
        "id": cid,
        "name": "Contact",
        "then": known.get(then, "") if links.is_target(then) else then,
    }


def link(target: str, kind: str = "linklist") -> dict:
    items = [{"label": "Go", "link": target}]
    return {
        "id": f"c{abs(hash(target)) % 10_000}",
        "type": kind,
        "props": {"items": {"kind": "static", "value": items}},
    }


def page(ops, name: str, *components: dict, names: tuple[str, ...] = ()) -> str:
    data = {"type": "page", "name": name, "components": list(components)}
    return ops.create_layout({**data, "parameters": params(*names)})["key"]


def site(c: TestClient):
    ops = state(c).ops
    ops.renderer = Linking(ops)
    made = call(c, ops.create_site, {"name": "Site"})
    return ops, made["key"]


def drawn(ops, key: str, address: str):
    found = ops.sites.get(key).page(address)
    assert found is not None, address
    return found


def test_a_target_is_kept_by_page_and_its_first_address_used():
    pages = [
        links.Published(address="/zz/", layout="layout:a"),
        links.Published(address="/about/", layout="layout:a"),
        links.Published(address="/2026/x/", layout="layout:t", post="r1"),
        links.Published(address="/tags/cats/", layout="layout:g", tag="Cats"),
    ]
    assert links.targets(pages) == {
        "page:layout:a": "/about/",
        "post:r1": "/2026/x/",
        "tag:Cats": "/tags/cats/",
    }
    assert links.resolved(["page:layout:a", "page:layout:b", "nope"], links.targets(pages)) == {
        "page:layout:a": "/about/",
        "page:layout:b": "",
    }
    assert links.menu_targets("page:a, page:b\npage:a") == ["page:a", "page:b"]


def test_a_page_is_given_where_each_page_is_and_a_move_is_followed(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        about = page(ops, "About")
        home = page(ops, "Home", link(f"page:{about}"))
        call(c, ops.publish_page, key, about, "/about/")
        done = call(c, ops.publish_page, key, home, "/")
        job = ops.renderer.jobs[-1]
        # Where it's published and where every page is, its own address too.
        assert job["at"] == "/" and job["links"] == {
            f"page:{about}": "/about/",
            f"page:{home}": "/",
        }
        assert done["unlinked"] == []
        assert drawn(ops, key, "/").links == {f"page:{about}": "/about/"}
        # Moved, what links to it is drawn again with where it is now.
        before = len(ops.renderer.jobs)
        call(c, ops.move_page, key, "/about/", "/who/")
        call(c, ops.spread_settled, key)
        assert drawn(ops, key, "/").links == {f"page:{about}": "/who/"}
        again = ops.renderer.jobs[before:]
        assert [j["at"] for j in again] == ["/"]
        assert again[0]["links"][f"page:{about}"] == "/who/"
        # Nothing moved, nothing is drawn.
        before = len(ops.renderer.jobs)
        assert call(c, ops.spread, key) == []
        assert len(ops.renderer.jobs) == before


def test_a_post_deep_in_the_site_is_given_its_address_and_links_in_markdown(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        about = page(ops, "About")
        text = {"kind": "static", "value": f"See [us](page:{about}) and [home](/)."}
        body = {"id": "m", "type": "markdown", "props": {"text": text}}
        template = ops.create_layout({"type": "web_template", "name": "Post", "components": [body]})
        call(c, ops.update_site, key, {"template": template["key"]})
        call(c, ops.publish_page, key, about, "/about/")
        s = ops.get_site(key)
        made = {"title": "Hello", "address": "/2026/hello/"}
        rid = call(c, ops.create_record, s["posts"], made)["id"]
        call(c, ops.publish_post, key, rid)
        job = ops.renderer.jobs[-1]
        assert job["at"] == "/2026/hello/"
        assert job["links"][f"page:{about}"] == "/about/"
        assert job["links"][f"post:{rid}"] == "/2026/hello/"
        assert drawn(ops, key, "/2026/hello/").links == {f"page:{about}": "/about/"}


def test_a_page_not_published_resolves_to_nothing_until_it_is(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        contact = page(ops, "Contact")
        home = page(ops, "Home", link(f"page:{contact}"))
        done = call(c, ops.publish_page, key, home, "/")
        assert done["unlinked"] == ["Contact"]
        assert drawn(ops, key, "/").links == {f"page:{contact}": ""}
        assert any("isn't published: Contact" in e["message"] for e in state(c).log.entries)
        call(c, ops.spread_settled, key)
        # Published, the page that links to it is drawn again with its address.
        call(c, ops.publish_page, key, contact, "/contact/")
        call(c, ops.spread_settled, key)
        assert drawn(ops, key, "/").links == {f"page:{contact}": "/contact/"}
        # Unpublished, it's nothing again.
        call(c, ops.unpublish_page, key, "/contact/")
        call(c, ops.spread_settled, key)
        assert drawn(ops, key, "/").links == {f"page:{contact}": ""}


def test_a_forms_then_go_to_is_kept_by_page_and_follows_it(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        thanks = page(ops, "Thanks")
        then = {"kind": "static", "value": f"page:{thanks}"}
        form = {"id": "f1", "type": "form", "props": {"then": then}}
        home = page(ops, "Home", form)
        # Not published yet, it goes nowhere, its Thank You shown, and Unlinked says so.
        assert call(c, ops.publish_page, key, home, "/")["unlinked"] == ["Thanks"]
        assert drawn(ops, key, "/").forms[0].then == ""
        call(c, ops.spread_settled, key)
        call(c, ops.publish_page, key, thanks, "/thanks/")
        call(c, ops.spread_settled, key)
        assert drawn(ops, key, "/").forms[0].then == "/thanks/"
        # Moved, the form follows it.
        call(c, ops.move_page, key, "/thanks/", "/merci/")
        call(c, ops.spread_settled, key)
        assert drawn(ops, key, "/").forms[0].then == "/merci/"
        assert drawn(ops, key, "/").links == {f"page:{thanks}": "/merci/"}


def test_pages_lists_the_sites_pages_by_order_and_title_or_by_its_menu(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        home = page(ops, "Home", names=("Pages",))
        about = page(ops, "About", names=("Pages",))
        blog = page(ops, "Blog")
        call(c, ops.publish_page, key, about, "/about/")
        call(c, ops.publish_page, key, blog, "/blog/")
        call(c, ops.publish_page, key, home, "/")
        call(c, ops.spread_settled, key)
        # Every Page by title, itself among them, linked from where it is.
        given = drawn(ops, key, "/about/").values["pages"]
        assert [(p["title"], p["link"], p["current"]) for p in given] == [
            ("About", "../about/", True),
            ("Blog", "../blog/", False),
            ("Home", "../", False),
        ]
        # Home given an Order goes after the rest; a negative one, before them.
        call(c, ops.set_page_order, key, {home: -1})
        call(c, ops.spread_settled, key)
        given = drawn(ops, key, "/about/").values["pages"]
        assert [p["title"] for p in given] == ["Home", "About", "Blog"]
        # A Menu sets which and in what order; the pages listing them follow.
        call(c, ops.update_site, key, {"menu": [f"page:{blog}", f"page:{home}", "page:gone"]})
        call(c, ops.spread_settled, key)
        assert [p["title"] for p in drawn(ops, key, "/").values["pages"]] == ["Blog", "Home"]
        assert ops.get_site(key)["menu"] == [f"page:{blog}", f"page:{home}", "page:gone"]
        with pytest.raises(Invalid, match="Menu"):
            call(c, ops.update_site, key, {"menu": ["https://example.org"]})


def test_update_site_sets_the_menu_through_its_node(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        about = page(ops, "About")
        changes = {"menu": f"page:{about}"}
        update = node("u", "sites.update", values={"site": key, "changes": changes})
        made = run(
            c,
            doc(
                "menu",
                {
                    "root": grp(
                        [update, OUT],
                        [hlink("u", "site", "out", "r")],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert made["status"] == "succeeded", json.dumps(made)[:2000]
        assert ops.get_site(key)["menu"] == [f"page:{about}"]


def test_a_link_to_a_draft_page_is_unlinked_until_its_published(tmp_path):
    """A draft Page is offered as a link's target; until it's published the link goes nowhere,
    as an unpublished page's does, and once it is, what links to it is drawn again (E125)."""
    with client(tmp_path) as c:
        ops, key = site(c)
        about = call(c, ops.new_page, key, "About")["layout"]
        home = page(ops, "Home", link(f"page:{about}"))
        done = call(c, ops.publish_page, key, home, "/")
        assert done["unlinked"] == ["About"]
        assert drawn(ops, key, "/").links == {f"page:{about}": ""}
        call(c, ops.publish_page, key, about, "/about/")
        call(c, ops.spread_settled, key)
        assert drawn(ops, key, "/").links == {f"page:{about}": "/about/"}


def test_a_page_moved_to_another_depth_is_drawn_again_from_there(tmp_path):
    with client(tmp_path) as c:
        ops, key = site(c)
        about = page(ops, "About")
        news = page(ops, "News", link(f"page:{about}"))
        call(c, ops.publish_page, key, about, "/about/")
        call(c, ops.publish_page, key, news, "/news/")
        call(c, ops.spread_settled, key)
        before = len(ops.renderer.jobs)
        call(c, ops.move_page, key, "/news/", "/blog/news/")
        call(c, ops.spread_settled, key)
        again = [j["at"] for j in ops.renderer.jobs[before:]]
        assert "/blog/news/" in again
        assert drawn(ops, key, "/blog/news/").links == {f"page:{about}": "/about/"}
