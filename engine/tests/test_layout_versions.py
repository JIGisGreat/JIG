"""A layout's older versions read up (`layout_versions.py`,
docs/editors/layout-editor/README.md)."""

from test_agents import client
from test_layouts import make_widget, widgets_mod


def test_version_2_makes_a_text_s_bold_a_weight_and_its_size_the_type_scale():
    """E53: Bold becomes Weight, Large (`md`) is `lg` and Huge (`xl`) `3xl`, Semibold unless
    Bold; a Bold bound elsewhere goes, and a Size from a parameter is left."""
    widgets = widgets_mod()
    s = lambda v: {"kind": "static", "value": v}  # noqa: E731
    v1 = {
        "version": 1,
        "components": [
            {"id": "a", "type": "text", "props": {"bold": s(True), "size": s("md")}},
            {"id": "b", "type": "text", "props": {"bold": s(False), "size": s("xl")}},
            {"id": "c", "type": "text", "props": {"bold": s(True), "size": s("xl")}},
            {"id": "d", "type": "text", "props": {"bold": {"kind": "param", "param": "p"}}},
            {"id": "e", "type": "text", "props": {"size": {"kind": "param", "param": "p"}}},
            {"id": "f", "type": "badge", "props": {"size": s("md")}},
        ],
    }
    w = widgets.Layout.model_validate(v1)
    props = {c.id: c.model_dump(mode="json")["props"] for c in w.components}
    assert w.version == widgets.LAYOUT_VERSION and v1["components"][0]["props"]["bold"] == s(True)
    assert props["a"] == {"size": s("lg"), "weight": s("bold")}
    assert props["b"] == {"size": s("3xl"), "weight": s("semibold")}
    assert props["c"] == {"size": s("3xl"), "weight": s("bold")}
    assert props["d"] == {}
    assert props["e"] == {"size": {"kind": "param", "param": "p"}}
    assert props["f"] == {"size": s("md")}
    # Without a version is this one's, as the editor sends it.
    assert (
        widgets.Layout.model_validate({"components": [v1["components"][1]]})
        .components[0]
        .props["size"]
        .value
        == "xl"
    )


def test_version_3_makes_stretch_and_fill_width_a_width_and_height():
    """2dd6: a Place of Stretch is a Width and Height of Fill, a Button's Fill Width a Width of
    Fill; bound elsewhere, either goes."""
    widgets = widgets_mod()
    s = lambda v: {"kind": "static", "value": v}  # noqa: E731
    param = {"kind": "param", "param": "p"}
    v2 = {
        "version": 2,
        "components": [
            {"id": "a", "type": "card", "props": {"place": s("stretch")}},
            {"id": "b", "type": "card", "props": {"place": s("center")}},
            {"id": "c", "type": "button", "props": {"stretch": s(True)}},
            {"id": "d", "type": "button", "props": {"stretch": s(False), "place": param}},
            {"id": "e", "type": "button", "props": {"stretch": param}},
        ],
    }
    w = widgets.Layout.model_validate(v2)
    props = {c.id: c.model_dump(mode="json")["props"] for c in w.components}
    assert w.version == widgets.LAYOUT_VERSION
    assert props["a"] == {"width": s("fill"), "height": s("fill")}
    assert props["b"] == {"place": s("center")}
    assert props["c"] == {"width": s("fill")}
    assert props["d"] == {"place": param}
    assert props["e"] == {}


def test_version_8_makes_a_look_left_at_none_the_themes():
    """E131: before version 8 a component's Padding, Background, Corners, Border and Shadow of
    None were the theme's; they're Theme now, on a Layout's pages too, and None is none. Bound
    elsewhere, or the layout's own surface, they're left alone."""
    widgets = widgets_mod()
    s = lambda v: {"kind": "static", "value": v}  # noqa: E731
    param = {"kind": "param", "param": "p"}
    look = {k: s("none") for k in ("padding", "background", "radius", "border", "shadow")}
    v7 = {
        "version": 7,
        "surface": {"padding": s("none"), "background": s("none")},
        "components": [
            {"id": "a", "type": "card", "props": dict(look)},
            {
                "id": "b",
                "type": "text",
                "props": {"padding": s("md"), "margin": s("none"), "shadow": param},
            },
        ],
    }
    w = widgets.Layout.model_validate(v7)
    props = {c.id: c.model_dump(mode="json")["props"] for c in w.components}
    assert w.version == widgets.LAYOUT_VERSION
    assert props["a"] == {k: s("theme") for k in look}
    assert props["b"] == {"padding": s("md"), "margin": s("none"), "shadow": param}
    assert w.model_dump(mode="json")["surface"] == {"padding": s("none"), "background": s("none")}
    card = {"id": "c", "type": "card", "props": {"border": s("none")}}
    page = {"version": 7, "type": "layout", "page": {"w": 80, "h": 60}}
    paged = widgets.Layout.model_validate({**page, "pages": [{"components": [card]}]})
    assert paged.pages[0].components[0].model_dump(mode="json")["props"] == {"border": s("theme")}
    # This version's None is none, as the editor and an agent send it.
    now = widgets.Layout.model_validate(
        {"components": [{"id": "d", "type": "card", "props": {"padding": s("none")}}]}
    )
    assert now.components[0].model_dump(mode="json")["props"] == {"padding": s("none")}


def test_an_older_widget_given_to_create_widget_is_brought_up_to_date(tmp_path):
    """B44: Create Widget keeps the document's version, so a version 1 Text keeps its Bold."""
    s = lambda v: {"kind": "static", "value": v}  # noqa: E731
    bold = {"id": "t", "type": "text", "props": {"text": s("Hi"), "bold": s(True)}}
    with client(tmp_path) as c:
        w = make_widget(c, version=1, format="jig.widget", key="x", components=[bold])
        assert w["components"][0]["props"] == {"text": s("Hi"), "weight": s("bold")}


def test_a_seeded_widget_migrated_as_it_s_read_is_still_an_unchanged_default(tmp_path, monkeypatch):
    import json
    from pathlib import Path

    from jig import sharing
    from jig.paths import Paths

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    widgets = widgets_mod()
    # What a version 1 install has: the welcome note as it shipped, and its fingerprint then.
    v1 = widgets.Layout.model_validate(
        json.loads((sharing.DEFAULTS_DIR / "layouts" / "welcome.json").read_text())
    ).model_dump(mode="json")
    v1["version"] = 1
    for c in v1["components"]:
        if c["props"].pop("weight", None):
            c["props"]["bold"] = {"kind": "static", "value": True}
        if c["props"].get("size", {}).get("value") == "lg":
            c["props"]["size"]["value"] = "md"
    paths = Paths.under(tmp_path)
    paths.prepare()
    paths.layouts.mkdir(parents=True, exist_ok=True)
    (paths.layouts / "welcome.json").write_text(json.dumps(v1))
    was = sharing.defaults._hash(v1)
    paths.defaults_state.write_text(
        json.dumps({"version": sharing.defaults.STATE_VERSION, "widgets": {"welcome": was}})
    )
    with client(tmp_path) as c:
        found = c.get("/api/defaults").json()["defaults"]
        assert next(d["status"] for d in found if d["id"] == "welcome") == "unchanged"
    assert json.loads(paths.defaults_state.read_text())["layouts"]["welcome"] != was


def test_version_9_keeps_the_old_file_of_a_load_file_or_save_text_source():
    """Load File's and Save Text's File became empty by default: a data source running one with
    nothing bound to File is bound to the old default, `notes.txt` or `output.txt`; one bound
    elsewhere, or another node, is left (docs/editors/layout-editor/layout-document.md)."""
    widgets = widgets_mod()
    s = lambda v: {"kind": "static", "value": v}  # noqa: E731
    param = {"kind": "param", "param": "p"}
    v8 = {
        "version": 8,
        "params": [{"id": "p", "name": "P", "type": "string"}],
        "sources": [
            {"id": "load", "node": "file.load"},
            {"id": "save", "node": "file.save_text", "inputs": {"text": s("hi")}},
            {"id": "set", "node": "file.load", "inputs": {"file": param}},
            {"id": "other", "node": "file.copy"},
        ],
    }
    w = widgets.Layout.model_validate(v8)
    inputs = {x.id: x.model_dump(mode="json")["inputs"] for x in w.sources}
    assert w.version == widgets.LAYOUT_VERSION == 9
    assert inputs["load"] == {"file": s("notes.txt")}
    assert inputs["save"] == {"text": s("hi"), "file": s("output.txt")}
    assert inputs["set"] == {"file": param}
    assert inputs["other"] == {}
    # This version's, as the editor and an agent send it, is left: empty is empty.
    now = widgets.Layout.model_validate({"sources": [{"id": "load", "node": "file.load"}]})
    assert now.sources[0].inputs == {}
