"""Fixed-size pages in the layout format (docs/editors/layout-editor/pages.md#fixed-size-pages): a
page size for any layout but a widget, and its components' places on it."""

import json

from helpers import OUT, link, node, sock
from test_agents import client
from test_assets import doc, grp, run
from test_dashboards import make_dashboard

A4 = {"w": 794, "h": 1123}
TITLE = {"id": "t", "type": "text", "box": {"x": 40, "y": 40, "w": 714, "h": 80}}


def test_a_page_keeps_its_size_and_its_components_places(tmp_path):
    with client(tmp_path) as c:
        res = c.post("/api/layouts", json={"type": "page", "page": A4, "components": [TITLE]})
        assert res.status_code == 200, res.text
        page = res.json()
        assert (page["name"], page["type"], page["page"]) == ("Page", "page", A4)
        assert page["components"][0]["box"] == TITLE["box"]
        # In the file as given; a component with no place has none written.
        url = f"/api/layouts/{page['id']}"
        inside = {"id": "i", "type": "text", "parent": "c"}
        card = {"id": "c", "type": "card", "box": {"x": -10, "y": 0, "w": 20.5, "h": 5}}
        assert c.patch(url, json={"components": [card, inside]}).status_code == 200
        saved = json.loads((tmp_path / "data" / "layouts" / f"{page['id']}.json").read_text())
        assert saved["page"] == A4 and saved["components"][0]["box"]["w"] == 20.5
        assert "box" not in saved["components"][1]
        # Without its size it flows, so nothing on it may keep a place.
        assert c.patch(url, json={"page": None}).status_code == 400
        assert c.patch(url, json={"page": None, "components": []}).status_code == 200


def test_what_s_refused(tmp_path):
    with client(tmp_path) as c:
        # A widget flows where it's placed: no page size, so no places.
        res = c.post("/api/layouts", json={"page": A4})
        assert res.status_code == 400 and "a widget has no page size" in res.json()["detail"]
        res = c.post("/api/layouts", json={"type": "layout", "components": [TITLE]})
        assert res.status_code == 400 and "there's no page size" in res.json()["detail"]
        # Only what's on the page itself is placed; inside it, things flow.
        nested = [{"id": "c", "type": "card"}, {**TITLE, "parent": "c"}]
        res = c.post("/api/layouts", json={"type": "page", "page": A4, "components": nested})
        assert res.status_code == 400 and "only what's on the page" in res.json()["detail"]
        for page in ({"w": 0, "h": 10}, {"w": 10, "h": 20_001}, {"w": 10}):
            res = c.post("/api/layouts", json={"type": "page", "page": page})
            assert res.status_code == 400, page
        box = {**TITLE, "box": {"x": 0, "y": 0, "w": -5, "h": 5}}
        res = c.post("/api/layouts", json={"type": "page", "page": A4, "components": [box]})
        assert res.status_code == 400
        # A page that's had its size can be a widget once it hasn't.
        page = c.post("/api/layouts", json={"type": "page_template", "page": A4}).json()
        url = f"/api/layouts/{page['id']}"
        assert c.patch(url, json={"type": "widget"}).status_code == 400
        assert c.patch(url, json={"type": "widget", "page": None}).json()["type"] == "widget"


def test_a_dashboard_places_only_widgets(tmp_path):
    with client(tmp_path) as c:
        page = c.post("/api/layouts", json={"type": "page", "name": "Flyer"}).json()
        d = make_dashboard(c, placements=[{"id": "p", "source": page["key"]}])
        target = c.get(f"/api/dashboards/{d['id']}").json()["placements"][0]["target"]
        assert (target["name"], target["missing"]) == ("Flyer", "it isn't a widget")
        res = c.post(f"/api/dashboards/{d['id']}/placements/p/run", json={"source": "s"})
        assert res.status_code == 400 and "isn't a widget" in res.json()["detail"]


def test_the_nodes_make_and_change_a_page(tmp_path):
    with client(tmp_path) as c:
        made = run(
            c,
            doc(
                "mk",
                {
                    "root": grp(
                        [
                            node(
                                "n",
                                "layouts.create",
                                values={"type": "page", "page_w": 1920, "page_h": 1080},
                            ),
                            node(
                                "u",
                                "layouts.update",
                                values={"changes": {"name": "Slide", "components": [TITLE]}},
                            ),
                            node("g", "layouts.get"),
                            OUT,
                        ],
                        [
                            link("n", "layout", "u", "layout"),
                            link("u", "layout", "g", "layout"),
                            link("g", "name", "out", "r"),
                        ],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert made["status"] == "succeeded", made
        (only,) = c.get("/api/layouts").json()["layouts"]
        assert (only["name"], only["page"]) == ("Slide", {"w": 1920, "h": 1080})
        assert only["components"][0]["box"] == TITLE["box"]
        # A widget made by the node has no page.
        made = run(
            c,
            doc(
                "w",
                {
                    "root": grp(
                        [node("n", "layouts.create"), OUT],
                        [link("n", "layout", "out", "r")],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert made["status"] == "succeeded", made
        widget = c.get(f"/api/layouts/{made['outputs']['r']}").json()
        assert (widget["name"], widget["page"]) == ("Widget", None)


# ── A Layout's pages (F28b) ──────────────────────────────────────────────────


def test_a_version_4_layouts_components_are_its_first_page():
    from jig import layouts

    v4 = {"version": 4, "type": "layout", "page": A4, "components": [TITLE]}
    w = layouts.Layout.model_validate(v4)
    assert (w.version, w.components) == (layouts.LAYOUT_VERSION, [])
    (page,) = w.pages
    assert [c.id for c in page.components] == ["t"] and page.template is None
    # Another type keeps its own.
    w = layouts.Layout.model_validate({**v4, "type": "page_template"})
    assert (len(w.components), w.pages) == (1, [])


def test_a_layout_is_pages_each_with_components_notes_and_a_template(tmp_path):
    with client(tmp_path) as c:
        made = c.post("/api/layouts", json={"type": "layout", "page": A4}).json()
        assert len(made["pages"]) == 1 and made["pages"][0]["components"] == []
        tpl = c.post("/api/layouts", json={"type": "page_template", "page": A4}).json()
        pages = [
            {"id": "one", "components": [TITLE], "notes": "Welcome", "template": tpl["id"]},
            {"components": [{"id": "u", "type": "text"}]},
        ]
        url = f"/api/layouts/{made['id']}"
        res = c.patch(url, json={"pages": pages})
        assert res.status_code == 200, res.text
        got = res.json()["pages"]
        assert (got[0]["notes"], got[0]["template"]) == ("Welcome", tpl["key"])
        assert got[1]["template"] is None and got[1]["id"]

        def refused(changes, says):
            res = c.patch(url, json=changes)
            assert res.status_code == 400 and says in res.json()["detail"], res.text

        # Ids are unique across every page, and a parent is on its own page.
        refused({"pages": [pages[0], {"components": [TITLE]}]}, "the id 't'")
        refused(
            {"pages": [pages[0], {"components": [{"id": "u", "type": "text", "parent": "t"}]}]},
            "isn't there",
        )
        refused({"pages": [pages[0], {"id": "one"}]}, "two of its pages")
        refused({"components": [TITLE]}, "a Layout's components are on its pages")
        # A page is based on a Page Template; one that's missing is drawn without it.
        widget = c.post("/api/layouts", json={"name": "W"}).json()
        refused({"pages": [{"template": widget["key"]}]}, "“W” is a Widget")
        res = c.patch(url, json={"pages": [{"template": "layout:" + "0" * 32}]})
        assert res.status_code == 200, res.text
        # Only a Layout has pages.
        res = c.post("/api/layouts", json={"type": "page", "pages": [{}]})
        assert res.status_code == 400 and "only a Layout has pages" in res.json()["detail"]


def test_a_layout_made_another_type_keeps_its_components(tmp_path):
    with client(tmp_path) as c:
        made = c.post("/api/layouts", json={"type": "page", "page": A4, "components": [TITLE]})
        url = f"/api/layouts/{made.json()['id']}"
        got = c.patch(url, json={"type": "layout"}).json()
        assert got["components"] == [] and got["pages"][0]["components"][0]["id"] == "t"
        got = c.patch(url, json={"type": "page_template"}).json()
        assert got["pages"] == [] and got["components"][0]["id"] == "t"
        c.patch(url, json={"type": "layout"})
        two = [{"components": [TITLE]}, {}]
        assert c.patch(url, json={"pages": two}).status_code == 200
        res = c.patch(url, json={"type": "page"})
        assert res.status_code == 400 and "only a Layout has pages" in res.json()["detail"]


def test_widgets_on_a_page_are_followed(tmp_path):
    with client(tmp_path) as c:
        inner = c.post("/api/layouts", json={"name": "Inner"}).json()
        made = c.post("/api/layouts", json={"type": "layout", "page": A4}).json()
        shows = {"id": "w", "type": "widget", "widget": made["key"]}
        res = c.patch(f"/api/layouts/{inner['id']}", json={"components": [shows]})
        assert res.status_code == 200
        shows = {"id": "w", "type": "widget", "widget": inner["key"]}
        res = c.patch(f"/api/layouts/{made['id']}", json={"pages": [{"components": [shows]}]})
        assert res.status_code == 400 and "would hold itself" in res.json()["detail"]


def test_update_layout_sets_pages(tmp_path):
    with client(tmp_path) as c:
        key = c.post("/api/layouts", json={"type": "layout", "page": A4}).json()["key"]
        pages = [{"components": [TITLE], "notes": "Say hello"}, {"notes": "Then goodbye"}]
        made = run(
            c,
            doc(
                "u",
                {
                    "root": grp(
                        [
                            node(
                                "u",
                                "layouts.update",
                                values={"layout": key, "changes": {"pages": pages}},
                            ),
                            OUT,
                        ],
                        [link("u", "layout", "out", "r")],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert made["status"] == "succeeded", made
        got = c.get(f"/api/layouts/{key.removeprefix('layout:')}").json()
        assert [p["notes"] for p in got["pages"]] == ["Say hello", "Then goodbye"]


def test_the_layouts_skill_lends_the_layout_nodes_and_its_example_is_a_layout(
    tmp_path, monkeypatch
):
    """The shipped Layouts skill (docs/ai/skills/features.md#the-layouts-skill): loading it lends
    the nodes that find, make, change and render layouts, and Load Image to look at a render; its
    example's Page Template and pages are a Layout whose properties its list of components has;
    a mail merge rendered from a chat; and JIG's Assistant has it."""
    import re
    from pathlib import Path

    from helpers import state
    from test_agents import Model, call, make_agent, replied, say, send, wait_run
    from test_rendering import Drawn

    from jig import sharing

    defaults = Path(sharing.__file__).parents[1] / "defaults"
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", defaults)
    text = (defaults / "skills" / "layouts" / "SKILL.md").read_text()
    template, deck = (json.loads(j) for j in re.findall(r"```json\n(.*?)\n```", text, re.S))
    # Each component's properties are among those listed for its type, or every one's.
    listed = text[text.index("## Components") :]
    entries = dict(re.findall(r"^- `(\w+)`, [^\n]*\n  ([^\n]*)", listed, re.M))
    shared = listed[listed.index("### Every component") :]
    for c in [*template["components"], *(c for p in deck["pages"] for c in p["components"])]:
        for prop in c["props"]:
            assert f"`{prop}`" in entries[c["type"]] or f"`{prop}`" in shared, (c["type"], prop)

    certificate = {"type": "text", "props": {"text": {"kind": "param", "param": "name"}}}
    model = Model(
        monkeypatch,
        call("load_skill", name="Layouts"),
        call("get_layout", layout="layout:certificate"),
        call(
            "render_layout",
            layout="layout:certificate",
            items=[{"name": "Ana"}, {"name": "Ben"}],
            file="certificates.pdf",
        ),
        say("Made certificates.pdf."),
    )
    lent = ["layouts.list", "layouts.get", "layouts.create", "layouts.update"]
    lent += ["layouts.rename_item_field", "layouts.render"]
    lent += ["themes.list"]
    with client(tmp_path) as c:
        skill = c.get("/api/skills/layouts").json()
        assert [t["ref"] for t in skill["tools"]] == [*lent, "image.load"]
        assistant = c.get("/api/agents/assistant").json()
        assert "skill:layouts" in [s["ref"] for s in assistant["values"]["agent_skills"]]

        ops = state(c).ops
        page = {"w": 1280, "h": 720}
        theme = ops.create_layout({"type": "page_template", "page": page, **template})
        made = ops.create_layout({"type": "layout", "page": page})
        pages = json.loads(json.dumps(deck["pages"]).replace("layout:band", theme["key"]))
        done = ops.update_layout(made["key"], {"pages": pages})
        assert [len(p["components"]) for p in done["pages"]] == [2, 3]
        assert {p["template"] for p in done["pages"]} == {theme["key"]}

        ops.create_layout(
            {
                "id": "certificate",
                "type": "layout",
                "name": "Certificate",
                "page": page,
                "parameters": [{"id": "name", "name": "Name", "type": "string"}],
                "pages": [{"components": [{"id": "n", **certificate}]}],
            }
        )
        ops.renderer = Drawn()
        agent = make_agent(c, [], agent_skills=[{"kind": "skill", "ref": "skill:layouts"}])
        c.patch(f"/api/agents/{agent['id']}", json={"tool_approval": "never"})
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run = send(c, chat["id"], "Certificates for Ana and Ben, please.")["run"]
        wait_run(c, run)
        assert replied(c, chat["id"], run)["messages_list"][-1]["content"] == (
            "Made certificates.pdf."
        )
        [(_, format)] = ops.renderer.asked
        assert format == "pdf" and (tmp_path / "files" / "certificates.pdf").exists()
    names = {"list_layouts", "get_layout", "create_layout", "update_layout", "render_layout"}
    assert names | {"load_image"} <= set(model.tools(1))
    _, *results = (m["content"] for m in model.sent(3) if m["role"] == "tool")
    got, rendered = (json.loads(r) for r in results)
    assert got["Layout"]["parameters"][0]["name"] == "Name"
    assert rendered["File Name"] == "certificates.pdf"
