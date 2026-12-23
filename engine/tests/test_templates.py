"""Web Templates and Document Templates, told apart since version 6 (b82b): a flowing Page
Template read up as a Web Template, a site's posts drawn only in one chosen now
(docs/library/sites/building-a-site.md#web-templates-and-document-templates)."""

from __future__ import annotations

import json

import pytest
from helpers import state
from test_agents import client
from test_posts import a_template, blog, call

from jig import layouts
from jig.operations import Invalid

A4 = {"w": 794, "h": 1123}
BOXED = {"id": "t", "type": "text", "box": {"x": 10, "y": 10, "w": 200, "h": 40}}


def test_a_flowing_page_template_is_read_up_as_a_web_template():
    flowing = {"version": 5, "type": "page_template", "components": [{"id": "t", "type": "text"}]}
    w = layouts.Layout.model_validate(flowing)
    assert (w.version, w.type, w.page) == (layouts.LAYOUT_VERSION, "web_template", None)
    assert w.name == "Web Template" and w.components[0].id == "t"
    # A sized one is what a Layout's pages are based on: a Document Template, its id kept.
    sized = layouts.Layout.model_validate({**flowing, "page": A4})
    assert (sized.type, sized.page and sized.page.w) == ("page_template", 794)
    assert sized.name == "Document Template"
    # From further back too.
    assert layouts.Layout.model_validate({**flowing, "version": 4}).type == "web_template"


def test_a_saved_page_template_is_read_up_from_its_file(tmp_path):
    with client(tmp_path) as c:
        folder = tmp_path / "data" / "layouts"
        folder.mkdir(parents=True, exist_ok=True)
        doc = {"format": "jig.layout", "version": 5, "id": "a" * 32, "type": "page_template"}
        (folder / f"{'a' * 32}.json").write_text(json.dumps({**doc, "name": "Post"}))
        got = c.get(f"/api/layouts/{'a' * 32}").json()
        assert (got["type"], got["page"]) == ("web_template", None)


def test_a_web_template_flows_and_a_document_template_has_a_size(tmp_path):
    with client(tmp_path) as c:
        res = c.post("/api/layouts", json={"type": "web_template", "page": A4})
        assert res.status_code == 400 and "no page size" in res.json()["detail"]
        web = c.post("/api/layouts", json={"type": "web_template"}).json()
        assert (web["name"], web["page"]) == ("Web Template", None)
        # Made without a size, a Document Template is given one; it can't be made to flow.
        doc = c.post("/api/layouts", json={"type": "page_template"}).json()
        assert (doc["name"], doc["page"]) == ("Document Template", layouts.NEW_PAGE)
        res = c.patch(f"/api/layouts/{doc['id']}", json={"page": None})
        assert res.status_code == 400 and "has a page size" in res.json()["detail"]
        # Made the other kind, it follows: a Web Template's components lose their places.
        url = f"/api/layouts/{doc['id']}"
        assert c.patch(url, json={"components": [BOXED]}).status_code == 200
        got = c.patch(url, json={"type": "web_template"}).json()
        assert got["page"] is None and "box" not in got["components"][0]
        got = c.patch(url, json={"type": "page_template"}).json()
        assert got["page"] == layouts.NEW_PAGE


def test_a_layout_on_a_read_up_template_still_saves(tmp_path):
    with client(tmp_path) as c:
        ops = state(c).ops
        made = c.post("/api/layouts", json={"type": "layout", "page": A4}).json()
        web = ops.create_layout({"type": "web_template"})["key"]
        url = f"/api/layouts/{made['id']}"
        res = c.patch(url, json={"pages": [{"template": web}]})
        assert res.status_code == 400 and "is a Web Template" in res.json()["detail"]
        # One it was based on before it was read up is kept, drawn without it.
        w = ops.layouts.get(made["key"])
        page = w.pages[0].model_copy(update={"template": web})
        ops.layouts.put(w.model_copy(update={"pages": [page]}))
        res = c.patch(url, json={"pages": [{"template": web, "notes": "Hi"}]})
        assert res.status_code == 200, res.text


def test_a_sites_templates_are_web_templates(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        doc = ops.create_layout({"type": "page_template", "name": "Slide"})["key"]
        for k in ("template", "tag_template"):
            with pytest.raises(Invalid, match="drawn in a Web Template: “Slide” is a Document"):
                call(c, ops.update_site, key, {k: doc})
        # A site given a sized Page Template before they were told apart keeps it, and its
        # posts are still drawn in it, until another is chosen.
        s = ops.sites.get(ops.get_site(key)["id"])
        ops.sites.put(s.model_copy(update={"template": doc}))
        call(c, ops.update_site, key, {"name": "Journal", "template": doc})
        assert call(c, ops.publish_post, key, add())["status"] == "published"
        assert ops.renderer.jobs[-1]["layout"] == doc
        call(c, ops.update_site, key, {"template": a_template(ops)})


def test_a_missing_post_template_names_the_site_tab(tmp_path):
    with client(tmp_path) as c:
        ops, _, _, add = blog(c)
        bare = call(c, ops.create_site, {"name": "Bare", "posts": "posts"})
        with pytest.raises(Invalid, match="choose its Post Template in the Sites editor"):
            call(c, ops.publish_post, bare["key"], add())
