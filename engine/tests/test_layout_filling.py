"""Filling a layout as it's rendered (docs/editors/layout-editor/running-and-rendering.md#filling):
its data sources run with its parameters' values, one after another where one takes another's
output, and a mail merge's copies, one per item, each with its own; through the API, with a stand-in
browser."""

from __future__ import annotations

from helpers import OUT, link, node, sock, state
from test_agents import client, save
from test_assets import ADD_TEN, doc, grp
from test_rendering import Drawn

from jig.operations import layout_filling

N = [{"id": "n", "name": "Number", "type": "float", "default": 1}]


def source(id: str, x: dict, update: str = "load", workflow: str = "lib:addten:root") -> dict:
    return {
        "id": id,
        "name": id.upper(),
        "workflow": workflow,
        "update": update,
        "inputs": {"x": x},
    }


class Asking(Drawn):
    """The browser, asking the print page's job as it draws."""

    def __init__(self, ops, pages: int = 1):
        super().__init__(pages)
        self.ops = ops
        self.jobs: list[dict] = []

    async def draw(self, page, format):
        self.jobs.append(self.ops.print_job(page.cookie[1]))
        return await super().draw(page, format)


def make(c, **more) -> str:
    res = c.post(
        "/api/layouts",
        json={"type": "layout", "name": "Letter", "page": {"w": 400, "h": 300}, **more},
    )
    assert res.status_code == 200, res.text
    return res.json()["id"]


def test_its_data_sources_run_with_its_parameters_and_a_mail_merge_makes_a_copy_of_each(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        field = {
            "id": "f",
            "type": "numberfield",
            "props": {"value": {"kind": "static", "value": 5}},
        }
        id = make(
            c,
            parameters=N,
            pages=[{"components": [field]}],
            sources=[
                # Given A's output, B runs after it, though it's first.
                source("b", {"kind": "output", "source": "a", "output": "y"}),
                source("a", {"kind": "param", "param": "n"}),
                source("ctl", {"kind": "control", "component": "f"}, "timer"),
                # A control as a yes or no: whether it starts at 5, True, so 1 + 10.
                source("is", {"kind": "control", "component": "f", "equals": "5"}),
                # Run by hand only, it isn't run.
                source("m", {"kind": "static", "value": 0}, "manual"),
            ],
        )
        ops = state(c).ops
        ops.renderer = Asking(ops)
        got = c.post(f"/api/layouts/{id}/render", json={"path": "one.pdf"})
        assert got.status_code == 200, got.text
        [job] = ops.renderer.jobs
        [copy] = job["copies"]
        assert copy["values"] == {}
        assert copy["sources"] == {
            "a": {"y": 11},
            "b": {"y": 21},
            "ctl": {"y": 15},
            "is": {"y": 11},
        }

        # A mail merge: one copy each, an object's fields by name, anything else the first.
        ops.renderer = Asking(ops, pages=2)
        body = {"path": "letters.png", "values": {"number": 7}, "items": [{"NUMBER": 2}, 3, {}]}
        got = c.post(f"/api/layouts/{id}/render", json=body)
        assert got.status_code == 200, got.text
        copies = ops.renderer.jobs[0]["copies"]
        assert [x["values"] for x in copies] == [{"n": 2}, {"n": 3}, {"n": 7}]
        assert [x["sources"]["b"] for x in copies] == [{"y": 22}, {"y": 23}, {"y": 27}]


def test_a_templates_sources_run_with_its_values(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        res = c.post(
            "/api/layouts",
            json={
                "type": "page_template",
                "page": {"w": 400, "h": 300},
                "parameters": [{"id": "k", "name": "number", "type": "float"}],
                "sources": [source("t", {"kind": "param", "param": "k"})],
            },
        )
        tpl = res.json()["key"]
        id = make(c, parameters=N, pages=[{"template": tpl}])
        ops = state(c).ops
        ops.renderer = Asking(ops)
        body = {"path": "a.pdf", "items": [{"number": 1}, {"number": 2}]}
        assert c.post(f"/api/layouts/{id}/render", json=body).status_code == 200
        copies = ops.renderer.jobs[0]["copies"]
        assert [x["template_sources"] for x in copies] == [
            {tpl: {"t": {"y": 11}}},
            {tpl: {"t": {"y": 12}}},
        ]


def test_a_source_that_fails_and_items_that_arent_a_list_fail_the_render(tmp_path):
    with client(tmp_path) as c:
        bad = grp(
            [node("p", "data.parse_json", values={"string": "not json"}), OUT],
            [link("p", "value", "out", "v")],
            outputs=[sock("v", "json", "V")],
            name="Bad",
        )
        save(c, doc("bad", {"root": bad}, name="Bad"))
        id = make(c, sources=[source("s", {"kind": "static", "value": 1}, workflow="lib:bad:root")])
        ops = state(c).ops
        ops.renderer = Asking(ops)
        got = c.post(f"/api/layouts/{id}/render", json={"path": "a.pdf"})
        assert got.status_code == 400 and "data source “S” failed" in got.json()["detail"]
        assert not ops.renderer.jobs

        plain = make(c)
        for items, why in (([], "Items is empty"), ({"a": 1}, "Items is a list")):
            got = c.post(f"/api/layouts/{plain}/render", json={"path": "b.pdf", "items": items})
            assert got.status_code in (400, 422)
            if got.status_code == 400:
                assert why in got.json()["detail"]


def test_the_widgets_it_shows_run_theirs_with_what_it_gives_them(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        inner = c.post(
            "/api/layouts",
            json={
                "type": "widget",
                "name": "Inner",
                "parameters": N,
                "sources": [
                    source("i", {"kind": "param", "param": "n"}),
                    source("m", {"kind": "static", "value": 0}, "manual"),
                ],
            },
        ).json()["key"]
        shows = {"n": {"kind": "output", "source": "a", "output": "y"}}
        items = {"items": {"kind": "static", "value": [{"number": 1}, 2]}}
        id = make(
            c,
            pages=[
                {
                    "components": [
                        {"id": "w", "type": "widget", "widget": inner, "params": shows},
                        {"id": "r", "type": "repeat", "widget": inner, "props": items},
                    ]
                }
            ],
            sources=[source("a", {"kind": "static", "value": 5})],
        )
        ops = state(c).ops
        ops.renderer = Asking(ops)
        assert c.post(f"/api/layouts/{id}/render", json={"path": "a.pdf"}).status_code == 200
        [copy] = ops.renderer.jobs[0]["copies"]
        # The Widget's given A's output (15), each of the Repeat's items its own Number.
        assert copy["inner"] == {
            "w": {"i": {"y": 25}},
            "r/0": {"i": {"y": 11}},
            "r/1": {"i": {"y": 12}},
        }
        # Past the most a render runs of theirs, the rest are drawn without.
        monkeypatch.setattr(layout_filling, "MOST_INNER_RUNS", 2)
        ops.renderer = Asking(ops)
        assert c.post(f"/api/layouts/{id}/render", json={"path": "b.pdf"}).status_code == 200
        [copy] = ops.renderer.jobs[0]["copies"]
        assert copy["inner"] == {"w": {"i": {"y": 25}}, "r/0": {"i": {"y": 11}}}
