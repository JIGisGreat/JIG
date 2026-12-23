"""Rename Item Field (docs/editors/layout-editor/interface-and-bindings.md#renaming-an-item-field):
a List parameter's field renamed in the values already given it, wherever they're kept, and back
again."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from test_agents import client
from test_list_parameters import LINKS, listed, template
from test_posts import blog, call
from test_slots import a_page

from jig import layouts
from jig.item_fields import renamed_items, renamed_per_item, renamed_record
from jig.layout_interface import Parameter
from jig.operations.item_fields import _item_bindings

CASES = Path(__file__).resolve().parents[2] / "src/lib/graph/item-bindings-cases.json"

MENU = [{"Label": "About", "Link": "/about/"}, {"label": "Docs", "Link": ""}]


def s(value) -> dict:
    return {"kind": "static", "value": value}


def header(ops, default=None) -> str:
    data = {"type": "widget", "name": "Header", "parameters": [listed("Menu", LINKS, default)]}
    return ops.create_layout(data)["key"]


def shows(ops, widget: str, params: dict, name: str = "Holder", kind: str = "widget", **c) -> str:
    comp = {"id": "w", "type": kind, "widget": widget, "params": params, **c}
    return ops.create_layout({"type": "widget", "name": name, "components": [comp]})["key"]


def rename(c, ops, key: str, old: str = "Label", new: str = "Title", param: str = "menu"):
    return call(c, ops.rename_item_field, key, param, old, new)


# ── A value's records ───────────────────────────────────────────────────────


def test_a_record_keeps_its_value_under_the_new_name_in_its_place():
    assert renamed_record({"Label": "A", "Link": "/"}, "Label", "Title") == {
        "Title": "A",
        "Link": "/",
    }
    assert list(renamed_record({"Link": "/", "label": "A"}, "Label", "Title")) == ["Link", "Title"]
    # Without the field, text, or not a record at all: the same object back.
    for item in [{"Link": "/"}, "About", None, 3]:
        assert renamed_record(item, "Label", "Title") is item
    # With both, the new one is read and the old is left, read by nothing, so going back is exact.
    both = {"Label": "old", "Title": "new"}
    assert renamed_record(both, "Label", "Title") is both
    # Case and spaces only: the key takes the new spelling.
    assert renamed_record({"Label": "A"}, "Label", "label") == {"label": "A"}


def test_a_list_is_new_only_when_a_record_changed():
    items = [{"Link": "/"}, "text"]
    assert renamed_items(items, "Label", "Title") is items
    assert renamed_items("Label\nLink", "Label", "Title") == "Label\nLink"
    there = [{"Label": "A"}, "text"]
    got = renamed_items(there, "Label", "Title")
    assert got == [{"Title": "A"}, "text"] and there == [{"Label": "A"}, "text"]
    rows = [{"menu": [{"Label": "A"}]}, {"Menu": [{"label": "B"}]}, {"other": 1}, "x"]
    assert renamed_per_item(rows, "menu", "Menu", "Label", "Title") == [
        {"menu": [{"Title": "A"}]},
        {"Menu": [{"Title": "B"}]},
        {"other": 1},
        "x",
    ]


# ── Where values are kept ───────────────────────────────────────────────────


def test_every_value_given_a_widgets_list_follows_and_renaming_back_undoes_it(tmp_path):
    with client(tmp_path) as c:
        ops = blog(c)[0]
        key = header(ops, MENU)
        held = shows(ops, key, {"menu": s(MENU)})
        bound = shows(ops, key, {"menu": {"kind": "param", "param": "x"}}, "Bound")
        rows = [{"Menu": MENU}, {"other": 1}]
        rep = shows(ops, key, {}, "Rows", "repeat", props={"items": s(rows)})
        nested = {"id": "o", "type": "widget", "widget": held}
        outer = ops.create_layout({"type": "widget", "name": "Outer", "components": [nested]})
        doc = ops.create_layout(
            {
                "type": "layout",
                "name": "Doc",
                "pages": [
                    {
                        "components": [
                            {
                                "id": "pw",
                                "type": "widget",
                                "widget": key,
                                "params": {"menu": s(MENU)},
                            }
                        ]
                    }
                ],
            }
        )["key"]
        board = ops.create_dashboard(
            {"name": "Home", "placements": [{"id": "p1", "source": key, "values": {"menu": MENU}}]}
        )["key"]
        before = {k: ops.layouts.get(k) for k in (key, held, bound, rep, doc, outer["key"])}
        done = rename(c, ops, key)
        assert done["from"] == "Label" and done["to"] == "Title"
        assert sorted(done["changed"]["layouts"]) == sorted([key, held, rep, doc])
        assert done["changed"]["dashboards"] == [board]
        want = [{"Title": "About", "Link": "/about/"}, {"Title": "Docs", "Link": ""}]
        w = ops.layouts.get(key)
        assert [f.name for f in w.parameters[0].fields] == ["Title", "Link"]
        assert w.parameters[0].default == want
        assert ops.layouts.get(held).components[0].params["menu"].value == want
        assert ops.layouts.get(doc).pages[0].components[0].params["menu"].value == want
        assert ops.layouts.get(rep).components[0].props["items"].value == [
            {"Menu": want},
            {"other": 1},
        ]
        # A binding to anything but a value, and what holds a holder, are left as they are.
        assert ops.layouts.get(bound) == before[bound]
        assert ops.layouts.get(outer["key"]) == before[outer["key"]]
        assert ops.dashboards.get(board).placements[0].values["menu"] == want
        # Renamed back, every document is as it was, the record's spelling aside.
        rename(c, ops, key, "Title", "Label")
        assert ops.layouts.get(held).components[0].params["menu"].value == [
            {"Label": "About", "Link": "/about/"},
            {"Label": "Docs", "Link": ""},
        ]
        assert ops.layouts.get(key).parameters[0].fields == before[key].parameters[0].fields


def test_the_editors_unsaved_drafts_are_renamed_and_given_back_unwritten(tmp_path):
    with client(tmp_path) as c:
        ops = blog(c)[0]
        key = header(ops, MENU)
        held = shows(ops, key, {"menu": s(MENU)})
        other = shows(ops, key, {"menu": {"kind": "param", "param": "x"}}, "Other")
        saved = ops.layouts.get(held)
        # The draft has a component of its own, not saved yet, giving the header values too.
        mine = {"id": "new", "type": "widget", "widget": key, "params": {"menu": s(MENU[:1])}}
        comps = [x.model_dump(mode="json") for x in saved.components] + [mine]
        drafts = {
            held: {"components": comps, "parameters": [], "pages": []},
            other: ops.layouts.get(other).model_dump(mode="json"),  # nothing to rename
            "layout:gone": {"components": []},
            key: {"components": [{"id": "x"}]},  # can't be read: left to its editor
        }
        body = {"parameter": "menu", "from": "Label", "to": "Title", "drafts": drafts}
        r = c.post(f"/api/layouts/{key.split(':')[1]}/item-fields/rename", json=body)
        assert r.status_code == 200, r.text
        got = r.json()["drafts"]
        assert list(got) == [held]
        assert set(got[held]) == {"parameters", "components", "pages"}
        values = {x["id"]: x["params"]["menu"]["value"] for x in got[held]["components"]}
        assert values["new"] == [{"Title": "About", "Link": "/about/"}]
        assert values["w"][1] == {"Title": "Docs", "Link": ""}
        # Only the saved copy is written: the draft's own component isn't.
        assert [x.id for x in ops.layouts.get(held).components] == ["w"]


def test_a_repeats_item_bindings_follow_and_only_those_over_this_list(tmp_path):
    with client(tmp_path) as c:
        ops, site, _, _ = blog(c)
        key = header(ops, MENU)
        other = ops.create_layout(
            {"type": "widget", "name": "Other", "parameters": [listed("Tags")]}
        )["key"]
        item = lambda f: {"kind": "item", "field": f}  # noqa: E731
        param = lambda p: {"kind": "param", "param": p}  # noqa: E731
        comps = [
            {"id": "r", "type": "repeat", "props": {"items": param("menu")}},
            {"id": "a", "type": "text", "parent": "r", "props": {"text": item("Label")}},
            {"id": "b", "type": "text", "parent": "r", "props": {"text": item("link")}},
            {"id": "n", "type": "text", "parent": "r", "props": {"text": item("Label")}},
            {"id": "ro", "type": "repeat", "parent": "r", "props": {"items": param("tags")}},
            {"id": "x", "type": "text", "parent": "ro", "props": {"text": item("Label")}},
            {"id": "y", "type": "text", "props": {"text": item("Label")}},
            {"id": "z", "type": "text", "parent": "r", "props": {"text": param("menu")}},
        ]
        w = ops.layouts.get(key)
        w.parameters.append(Parameter(id="tags", name="Tags", type="list"))
        w.components = [layouts.Component.model_validate(x) for x in comps]
        ops.layouts.put(w)
        done = rename(c, ops, key)
        assert done["bindings"] == 2
        got = {x.id: x.props["text"] for x in ops.layouts.get(key).components if "text" in x.props}
        assert got["a"].field == "Title" and got["n"].field == "Title"
        assert got["b"].field == "link"
        # Another list's Repeat, one outside any Repeat, and another kind: as they were.
        assert got["x"].field == "Label" and got["y"].field == "Label" and got["z"].kind == "param"
        assert ops.layouts.get(other).parameters[0].default == []
        # Renamed back, the bindings name the field as they did.
        assert rename(c, ops, key, "Title", "Label")["bindings"] == 2
        now = ops.layouts.get(key).components
        back = {x.id: x.props["text"].field for x in now if x.id in "ab"}
        assert back == {"a": "Label", "b": "link"}


def test_item_bindings_follow_into_a_template_a_page_gives_its_list_to(tmp_path):
    with client(tmp_path) as c:
        ops = blog(c)[0]
        outer = template(ops, "Site Template", listed("Menu", LINKS))
        rep = {"id": "r", "type": "repeat", "props": {"items": {"kind": "param", "param": "menu"}}}
        each = {"id": "e", "type": "text", "parent": "r", "props": {"text": {"kind": "item"}}}
        field = {**each, "id": "f", "props": {"text": {"kind": "item", "field": "Label"}}}
        t = ops.layouts.get(outer)
        t.components = [layouts.Component.model_validate(x) for x in (rep, each, field)]
        ops.layouts.put(t)
        done = rename(c, ops, outer)
        assert done["bindings"] == 1
        got = {x.id: x.props["text"] for x in ops.layouts.get(outer).components if x.id in "ef"}
        assert got["e"].field is None and got["f"].field == "Title"


def test_a_page_drawn_in_a_template_follows_its_list_and_what_it_was_published_with(tmp_path):
    with client(tmp_path) as c:
        ops, site, _, _ = blog(c)
        outer = template(ops, "Site Template", listed("Menu", LINKS))
        inner = template(ops, "Section", parent=outer)
        call(c, ops.update_site, site, {"page_template": inner})
        # In the site's Page Template, in its own; and one of no site, drawn in neither.
        home = a_page(ops, name="Home", parameters=[listed("Menu", LINKS, MENU)])
        own = a_page(ops, name="Own", template=inner, parameters=[listed("Menu", default=MENU)])
        alone = a_page(ops, name="Alone", parameters=[listed("Menu", default=MENU)])
        call(c, ops.publish_page, site, home, "/", {"Menu": MENU})
        done = rename(c, ops, outer)
        assert set(done["changed"]["layouts"]) == {outer, home, own}
        want = [{"Title": "About", "Link": "/about/"}, {"Title": "Docs", "Link": ""}]
        assert ops.layouts.get(home).parameters[0].default == want
        assert [f.name for f in ops.layouts.get(home).parameters[0].fields] == ["Title", "Link"]
        # One with no fields of its own is given them by name: its records follow all the same.
        assert ops.layouts.get(own).parameters[0].default == want
        assert ops.layouts.get(alone).parameters[0].default == MENU
        pages = ops.sites.get(site)
        assert pages.page("/").values["menu"] == want
        assert done["changed"]["sites"] == [site]


def test_a_template_value_named_by_its_id_follows(tmp_path):
    with client(tmp_path) as c:
        ops, site, _, _ = blog(c)
        outer = template(ops, "Site Template", listed("Menu", LINKS))
        call(c, ops.update_site, site, {"page_template": outer})
        home = a_page(ops, name="Home")
        call(c, ops.publish_page, site, home, "/")
        s_ = ops.sites.get(site)
        named = f"template/{outer.removeprefix('layout:')}/menu"
        s_.replace(s_.page("/"), values={named: MENU, "other": MENU})
        ops.sites.put(s_)
        rename(c, ops, outer)
        got = ops.sites.get(site).page("/").values
        assert got[named][0] == {"Title": "About", "Link": "/about/"}
        assert got["other"] == MENU


def test_a_value_given_a_nested_template_follows(tmp_path):
    with client(tmp_path) as c:
        ops, site, _, _ = blog(c)
        outer = template(ops, "Site Template", listed("Links", LINKS))
        inner = template(ops, "Section", listed("Links", LINKS), parent=outer)
        call(c, ops.update_site, site, {"page_template": inner})
        home = a_page(ops, name="Home")
        call(c, ops.publish_page, site, home, "/")
        s_ = ops.sites.get(site)
        pid = ops.layouts.get(inner).parameters[0].id
        named = f"template/{inner.removeprefix('layout:')}/{pid}"
        s_.replace(s_.page("/"), values={named: MENU})
        ops.sites.put(s_)
        done = rename(c, ops, outer, param="links")
        assert done["changed"]["sites"] == [site]
        got = ops.sites.get(site).page("/").values[named]
        assert got[0] == {"Title": "About", "Link": "/about/"}


def test_item_bindings_follow_as_the_editors_twin_says():
    for case in json.loads(CASES.read_text()):
        comps = [layouts.Component.model_validate(x) for x in case["components"]]
        w = layouts.Layout(name="W", type="widget", components=comps)
        mine = {k: k for k in case["mine"]}
        _item_bindings(w, mine, case["from"], case["to"])
        got = {
            c.id: b.field
            for c in w.components
            for b in [*c.props.values(), *c.params.values()]
            if b.kind == "item" and b.field
        }
        assert got == case["fields"], case["name"]


def test_nothing_else_is_written_and_what_cant_be_is_refused(tmp_path):
    with client(tmp_path) as c:
        ops = blog(c)[0]
        key = header(ops)
        other = ops.create_layout({"type": "widget", "name": "Other"})["key"]
        was = ops.layouts.updated(other)
        done = rename(c, ops, key)
        assert done["changed"]["layouts"] == [key] and ops.layouts.updated(other) == was
        assert rename(c, ops, key, "Title", "Title")["changed"]["layouts"] == []
        with pytest.raises(Exception, match="no Item Field"):
            rename(c, ops, key, "Nope", "X")
        with pytest.raises(Exception, match="already"):
            rename(c, ops, key, "Title", "link")
        with pytest.raises(Exception, match="no parameter"):
            rename(c, ops, key, param="tags")
        plain = ops.create_layout(
            {"name": "Text", "parameters": [{"id": "t", "name": "T", "type": "string"}]}
        )["key"]
        with pytest.raises(Exception, match="isn't a List"):
            rename(c, ops, plain, param="t")
        # By name, through the endpoint, as the editor asks.
        res = c.post(
            f"/api/layouts/{key.removeprefix('layout:')}/item-fields/rename",
            json={"parameter": "Menu", "from": "title", "to": "Heading"},
        )
        assert res.status_code == 200, res.text
        assert res.json()["from"] == "Title" and res.json()["to"] == "Heading"


def test_a_widget_shown_in_hundreds_of_places_is_renamed_quickly(tmp_path):
    with client(tmp_path) as c:
        ops = blog(c)[0]
        key = header(ops, MENU)
        items = MENU * 20
        for i in range(300):
            shows(ops, key, {"menu": s(items)}, f"Holder {i}")
        for i in range(10):
            places = [{"id": f"p{j}", "source": key, "values": {"menu": items}} for j in range(30)]
            ops.create_dashboard({"name": f"Board {i}", "placements": places})
        start = time.perf_counter()
        done = rename(c, ops, key)
        took = time.perf_counter() - start
        assert len(done["changed"]["layouts"]) == 301
        assert len(done["changed"]["dashboards"]) == 10
        print(f"\nrenamed in 301 layouts and 10 dashboards in {took:.2f} s")
        assert took < 5
