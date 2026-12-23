"""The List socket type and a layout's List parameters
(docs/editors/layout-editor/interface-and-bindings.md#list-parameters): the type's conversions, a
parameter's item fields, and a list given by hand, by a page or by a post reaching every template
around it by name, published with a stand-in browser."""

from __future__ import annotations

import pytest
from test_agents import client
from test_posts import blog, call
from test_slots import SLOT, a_page

from jig import layouts
from jig.conversions import can_convert, convert
from jig.layout_interface import Parameter
from jig.types import coerce

LINKS = [{"name": "Label"}, {"name": "Link", "kind": "link"}]


def listed(name: str, fields: list[dict] | None = None, default=None) -> dict:
    p: dict = {"id": name.lower(), "name": name, "type": "list", "default": default or []}
    return {**p, "fields": fields} if fields else p


def template(ops, name: str, *parameters: dict, parent: str | None = None) -> str:
    own = [{"id": "o", "type": "text", "slot": "Content"}] if parent else []
    data = {
        "type": "web_template",
        "name": name,
        "components": [*own, SLOT],
        "parameters": list(parameters),
        **({"template": parent} if parent else {}),
    }
    return ops.create_layout(data)["key"]


# ── The type ────────────────────────────────────────────────────────────────


def test_a_list_is_json_and_text_becomes_one():
    assert coerce(["a", {"Label": "b"}], "list") == ["a", {"Label": "b"}]
    assert coerce("Fast\n\n  Local \n", "list") == ["Fast", "Local"]
    assert coerce('["a", "b"]', "list") == ["a", "b"]
    assert coerce("[not json", "list") == ["[not json"]
    assert coerce({"Label": "x"}, "list") == [{"Label": "x"}]
    assert coerce(None, "list") is None
    for a, b in [("list", "json"), ("json", "list"), ("string", "list"), ("list", "string")]:
        assert can_convert(a, b)
    assert convert(["é"], "list", "string") == '["é"]'
    assert convert("a\nb", "string", "list") == ["a", "b"]
    assert not can_convert("list", "float")


# ── A parameter's item fields ───────────────────────────────────────────────


def test_a_list_parameter_names_its_items_fields_and_others_have_none():
    p = Parameter.model_validate(
        {"name": "Menu", "type": "list", "fields": [{"name": " Label "}, *LINKS[1:]]}
    )
    assert [(f.name, f.kind) for f in p.fields] == [("Label", "text"), ("Link", "link")]
    assert p.model_dump()["fields"][1] == {"name": "Link", "kind": "link"}
    # None, and the file has none: a layout from before is unchanged, so not marked behind.
    assert "fields" not in Parameter.model_validate({"name": "Tags", "type": "list"}).model_dump()
    assert Parameter.model_validate({"type": "string", "fields": LINKS}).fields == []
    with pytest.raises(ValueError, match="one field named"):
        Parameter.model_validate({"type": "list", "fields": [{"name": "Link"}, {"name": "link"}]})
    with pytest.raises(ValueError, match="fields at most"):
        Parameter.model_validate({"type": "list", "fields": [{"name": f"F{i}"} for i in range(13)]})
    with pytest.raises(ValueError):
        Parameter.model_validate({"type": "list", "fields": [{"name": "X", "kind": "colour"}]})
    with pytest.raises(ValueError, match="has a name"):
        Parameter.model_validate({"type": "list", "fields": [{"name": "  "}]})


def test_a_layout_keeps_its_list_parameter_and_its_default_items(tmp_path):
    with client(tmp_path) as c:
        ops = blog(c)[0]
        menu = [{"Label": "About", "Link": "page:layout:abc"}, {"Label": "Docs", "Link": ""}]
        key = ops.create_layout(
            {"type": "widget", "name": "Header", "parameters": [listed("Menu", LINKS, menu)]}
        )["key"]
        w = ops.layouts.get(key)
        assert w is not None and w.parameters[0].default == menu
        assert [f.name for f in w.parameters[0].fields] == ["Label", "Link"]
        again = layouts.Layout.model_validate(w.model_dump(mode="json"))
        assert again.parameters[0].fields == w.parameters[0].fields


# ── Through a chain, from a page and a post ─────────────────────────────────


def test_a_pages_lists_reach_every_template_around_it_by_name(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        site = template(ops, "Site Template", listed("Menu", LINKS))
        section = template(ops, "Section", listed("Features"), listed("Shots"), parent=site)
        call(c, ops.update_site, key, {"page_template": section})
        shots = listed("Shots", default=["a.png"])
        home = a_page(ops, parameters=[listed("Menu", LINKS), listed("Features"), shots])
        menu = [{"Label": "About", "Link": "https://example.com/about"}]
        call(c, ops.publish_page, key, home, "/", {"Menu": menu, "Features": "Fast\nLocal"})
        copy = ops.renderer.jobs[-1]["copies"][0]
        # Given as text, a List is its lines, at every level that has one of the same name.
        assert copy["values"] == {"menu": menu, "features": ["Fast", "Local"]}
        assert copy["templates"][site] == {"menu": menu}
        # One the page isn't given reaches them as its default, as the page is drawn with it.
        assert copy["templates"][section] == {"features": ["Fast", "Local"], "shots": ["a.png"]}
        assert ops.sites.get(key).page("/").values["features"] == ["Fast", "Local"]


def test_a_posts_list_fields_reach_its_templates_list_parameters(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, add = blog(c)
        site = template(ops, "Site Template", listed("Tags"))
        posts = template(
            ops,
            "Post Template",
            {"id": "t", "name": "Title", "type": "string"},
            listed("Tags"),
            listed("Gallery", [{"name": "Picture", "kind": "picture"}]),
            parent=site,
        )
        call(c, ops.update_site, key, {"template": posts})
        rid = add(body="Hi", tags=["cats", "dogs"], gallery="a.png\nb.png")
        call(c, ops.publish_post, key, rid)
        copy = ops.renderer.jobs[-1]["copies"][0]
        assert copy["values"]["tags"] == ["cats", "dogs"]
        assert copy["values"]["gallery"] == ["a.png", "b.png"]
        assert copy["templates"][site]["tags"] == ["cats", "dogs"]


def test_a_list_default_changed_marks_the_pages_drawn_with_it_behind(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        site = template(ops, "Site Template", listed("Menu", LINKS, [{"Label": "A"}]))
        call(c, ops.update_site, key, {"page_template": site})
        call(c, ops.publish_page, key, a_page(ops), "/")
        call(c, ops.spread_settled, key)
        assert not any(p["behind"] for p in ops.get_site(key)["pages"])
        changed = listed("Menu", LINKS, [{"Label": "A"}, {"Label": "B"}])
        ops.update_layout(site, {"parameters": [changed]})
        assert all(p["behind"] for p in ops.get_site(key)["pages"])
