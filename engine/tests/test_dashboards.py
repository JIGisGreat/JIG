"""Dashboards: the document, placements, area widgets, pictures and workflow forms
(docs/editors/dashboard/README.md)."""

import json

from helpers import OUT, link, node, sock
from test_agents import client, save, wait_run
from test_assets import ADD_TEN, doc, grp, run

from jig import dashboards


def make_dashboard(c, **fields) -> dict:
    res = c.post("/api/dashboards", json={"name": "Home", **fields})
    assert res.status_code == 200, res.text
    return res.json()


def test_a_dashboard_is_a_document_that_need_not_be_an_asset(tmp_path):
    with client(tmp_path) as c:
        d = make_dashboard(c, description="Mine")
        assert d["key"] == f"dashboard:{d['id']}"
        assert d["asset"] is False and d["columns"] == 12 and d["placements"] == []
        # Keep Author's State, off at first (docs/editors/dashboard/apps.md#the-authors-state).
        assert d["keep_author"] is False
        kept = c.patch(f"/api/dashboards/{d['id']}", json={"keep_author": True})
        assert kept.status_code == 200 and kept.json()["keep_author"] is True
        assert (tmp_path / "data" / "dashboards" / f"{d['id']}.json").is_file()
        # In the Resource Manager either way; among assets only once marked.
        keys = lambda path, name: [r["key"] for r in c.get(path).json()[name]]  # noqa: E731
        assert d["key"] in keys("/api/resources", "resources")
        assert d["key"] not in keys("/api/assets", "assets")
        res = c.patch(
            f"/api/dashboards/{d['id']}",
            json={"asset": {"tags": ["home"]}, "description": "Start here"},
        )
        assert res.status_code == 200, res.text
        got = c.get(f"/api/dashboards/{d['id']}").json()
        assert got["asset"] is True and got["description"] == "Start here"
        assert got["tags"] == ["home"]
        assert d["key"] in keys("/api/assets", "assets")
        assert c.delete(f"/api/dashboards/{d['id']}").json() == {"key": d["key"]}
        assert c.get(f"/api/dashboards/{d['id']}").status_code == 404


def test_placements_are_kept_inside_the_grid_and_backgrounds_merge(tmp_path):
    with client(tmp_path) as c:
        d = make_dashboard(c, columns=6)
        res = c.patch(
            f"/api/dashboards/{d['id']}",
            json={
                "placements": [
                    {"id": "a", "source": "lib:x:root", "x": 5, "w": 10},
                    {"id": "a", "source": "lib:x:root", "x": 4, "w": 3},
                ],
                "background": {"dim": 40},
                "gap": 0,
            },
        )
        assert res.status_code == 200, res.text
        got = res.json()
        assert got["gap"] == 0 and d["gap"] == 8
        assert [(p["x"], p["w"]) for p in got["placements"]] == [(0, 6), (3, 3)]
        assert got["placements"][0]["id"] != got["placements"][1]["id"]
        # A placement's header shows at first; hiding it is kept
        # (docs/editors/dashboard/dashboards.md#layout).
        assert all(p["header"] is True for p in got["placements"])
        hidden = [{**got["placements"][0], "header": False}]
        res = c.patch(f"/api/dashboards/{d['id']}", json={"placements": hidden})
        assert res.json()["placements"][0]["header"] is False
        # A form whose workflow is missing says so.
        assert "missing" in res.json()["placements"][0]["target"]
        res = c.patch(f"/api/dashboards/{d['id']}", json={"background": {"blur": 8}})
        assert res.json()["background"] == {
            "picture": None,
            "dim": 40,
            "blur": 8,
            "layers": None,
        }
        bad = c.patch(f"/api/dashboards/{d['id']}", json={"background": {"picture": "x.png"}})
        assert bad.status_code == 400
        assert c.patch(f"/api/dashboards/{d['id']}", json={"colour": 1}).status_code == 400


def test_a_dashboard_keeps_a_stack_of_effects(tmp_path):
    """docs/editors/window/backgrounds.md#effect-settings: layers bottom to top, any effect more
    than once, each keeping only what it sets; a colour is a theme colour's name or a hex colour,
    since it goes into a style."""
    with client(tmp_path) as c:
        d = make_dashboard(c)
        url = f"/api/dashboards/{d['id']}"
        rain = {
            "id": "r",
            "effect": "rain",
            "speed": "fast",
            "colour": "#12ab34",
            "splatter": False,
        }
        layers = [
            {"id": "g", "effect": "grid", "pulses": "many"},
            rain,
            {"id": "r2", "effect": "rain", "opacity": 9},
            {
                "id": "p",
                "effect": "particles",
                "pointer": "repel",
                "strength": 80,
                "varied": True,
                "lines": False,
            },
            {
                "id": "c",
                "effect": "code",
                "characters": ["digits", "icons", "text"],
                "text": "Hello",
            },
            {"id": "s", "effect": "snow", "wind": "left", "amount": "dense"},
            {"id": "gr", "effect": "grain", "moving": False},
            {"id": "sc", "effect": "scanlines", "moving": True, "size": "lg"},
        ]
        res = c.patch(url, json={"background": {"layers": layers}})
        assert res.status_code == 200, res.text
        assert res.json()["background"]["layers"] == layers
        # Null follows Preferences' again; an empty stack shows none.
        assert (
            c.patch(url, json={"background": {"layers": None}}).json()["background"]["layers"]
            is None
        )
        assert (
            c.patch(url, json={"background": {"layers": []}}).json()["background"]["layers"] == []
        )
        for bad in (
            [{"id": "r", "effect": "rain", "colour": "red; background: url(x)"}],
            [{"id": "r", "effect": "rain", "opacity": 101}],
            [{"id": "g", "effect": "gradient", "direction": "10"}],
            [{"id": "s", "effect": "sparkles"}],
            [{"id": "r", "effect": "rain", "wind": 3}],
            [{"id": "g", "effect": "grid", "pulses": "lots"}],
            [{"id": "c", "effect": "code", "characters": []}],
            [{"id": "c", "effect": "code", "characters": ["runes"]}],
            [{"id": "c", "effect": "code", "text": "x" * 201}],
            [{"id": "s", "effect": "snow", "wind": "up"}],
            [{"id": "gr", "effect": "grain", "moving": "often"}],
            [{"id": "r", "effect": "rain"}, {"id": "r", "effect": "grid"}],
            [{"id": "has space", "effect": "rain"}],
            [{"id": f"l{i}", "effect": "dots"} for i in range(9)],
        ):
            assert c.patch(url, json={"background": {"layers": bad}}).status_code == 400, bad
        # The shape before stacks is refused as a change, rather than taken half.
        assert c.patch(url, json={"background": {"effect": "rain"}}).status_code == 400


def test_a_dashboard_saved_before_stacks_reads_its_effect_as_one(tmp_path):
    """A file from before stacks kept one effect and each effect's settings: it reads as a stack
    of that effect, with its settings, the effect's name its id; `none` is an empty stack."""
    from jig.dashboard_background import Background

    old = {"effect": "rain", "effects": {"rain": {"amount": "dense"}, "grid": {"size": "lg"}}}
    got = Background.model_validate(old).model_dump(mode="json")
    assert got["layers"] == [{"id": "rain", "effect": "rain", "amount": "dense"}]
    assert Background.model_validate({"effect": "none"}).layers == []
    assert Background.model_validate({"effect": None, "effects": {}}).layers is None
    # One that chose no effect keeps the settings it gave, for Preferences' layers, until it
    # sets a stack of its own.
    only = {"effects": {"rain": {"amount": "dense"}, "grid": {}, "fog": {"size": "lg"}}}
    got = Background.model_validate(only).model_dump(mode="json")
    assert got["layers"] is None
    assert got["effects"] == {"rain": {"amount": "dense"}}
    assert Background.model_validate(got).model_dump(mode="json") == got
    own = Background.model_validate({**got, "layers": []}).model_dump(mode="json")
    assert own["layers"] == [] and "effects" not in own


def test_a_dashboard_saved_before_stacks_drops_its_settings_once_it_sets_layers(tmp_path):
    with client(tmp_path) as c:
        d = make_dashboard(c)
        path = tmp_path / "data" / "dashboards" / f"{d['id']}.json"
        doc = json.loads(path.read_text())
        doc["background"] = {"effects": {"rain": {"amount": "dense"}}}
        path.write_text(json.dumps(doc))
        url = f"/api/dashboards/{d['id']}"
        got = c.get(url).json()["background"]
        assert got["layers"] is None and got["effects"] == {"rain": {"amount": "dense"}}
        # Back to Preferences' (null) is a change of the stack too: the old settings go with it.
        got = c.patch(url, json={"background": {"layers": None}}).json()["background"]
        assert got["layers"] is None and "effects" not in got


def test_a_change_that_changes_nothing_records_nothing(tmp_path):
    # Dropping a placement where it was, or Ctrl+S on what's saved, says nothing
    # (docs/architecture/logging.md#saves); the other documents' changes do the same.
    with client(tmp_path) as c:
        d = make_dashboard(c)
        url = f"/api/dashboards/{d['id']}"
        placements = [{"id": "p", "source": "area", "x": 2, "y": 0, "w": 4, "h": 3}]
        assert c.patch(url, json={"placements": placements}).status_code == 200
        logged = len(c.get("/api/log").json()["entries"])
        assert c.patch(url, json={"placements": placements, "name": "Home"}).status_code == 200
        assert len(c.get("/api/log").json()["entries"]) == logged
        widget = c.post("/api/layouts", json={"name": "Clock"}).json()
        assert c.patch(f"/api/layouts/{widget['id']}", json={"name": "Clock"}).status_code == 200
        assert len(c.get("/api/log").json()["entries"]) == logged + 1


def test_an_area_widget_keeps_its_editor_without_logging_it(tmp_path):
    with client(tmp_path) as c:
        d = make_dashboard(c)
        res = c.patch(
            f"/api/dashboards/{d['id']}",
            json={
                "placements": [
                    {"id": "t", "source": "area", "area": {"type": "tasks"}},
                    # Only an area widget keeps an editor.
                    {"id": "f", "source": "lib:x:root", "area": {"type": "tasks"}},
                    {"id": "e", "source": "area"},
                ]
            },
        )
        assert res.status_code == 200, res.text
        t, f, e = res.json()["placements"]
        assert t["area"] == {"type": "tasks", "spaces": {}, "settings": {}}
        assert "target" not in t and "target" in f
        assert f["area"] is None and e["area"]["type"] == "info"
        logged = len(c.get("/api/log").json()["entries"])
        area = {
            "type": "chat",
            "spaces": {"chat": {"chat": "c1"}, "tasks": {"list": "l1"}},
            "settings": {"chat": {"header_hidden": True}},
        }
        res = c.put(f"/api/dashboards/{d['id']}/placements/t/area", json=area)
        assert res.status_code == 200, res.text
        got = c.get(f"/api/dashboards/{d['id']}").json()["placements"][0]["area"]
        assert got == area
        # View state, as the layout is: not in the log.
        assert len(c.get("/api/log").json()["entries"]) == logged
        url = f"/api/dashboards/{d['id']}/placements"
        assert c.put(f"{url}/f/area", json=area).status_code == 400
        assert c.put(f"{url}/nope/area", json=area).status_code == 404
        assert c.put(f"{url}/t/area", json={"type": "../x"}).status_code == 400
        huge = {"type": "text", "spaces": {"text": {"x": "a" * 300_000}}}
        assert c.put(f"{url}/t/area", json=huge).status_code == 400


def test_a_dashboard_picture_is_copied_in_and_named_by_its_content(tmp_path):
    pic = tmp_path / "files" / "sky.png"
    pic.parent.mkdir(parents=True)
    pic.write_bytes(b"\x89PNG not really")
    with client(tmp_path) as c:
        d = make_dashboard(c)
        res = c.put(f"/api/dashboards/{d['id']}/picture", json={"path": "sky.png"})
        assert res.status_code == 200, res.text
        name = res.json()["background"]["picture"]
        assert name.startswith("background-") and name.endswith(".png")
        shown = c.get(f"/api/dashboards/{d['id']}/pictures/{name}")
        assert shown.content == pic.read_bytes()
        assert c.get(f"/api/dashboards/{d['id']}/pictures/..%2Fx.json").status_code == 404
        (tmp_path / "files" / "notes.txt").write_text("hi")
        res = c.put(f"/api/dashboards/{d['id']}/picture", json={"path": "notes.txt"})
        assert res.status_code == 400


def test_a_workflow_form_runs_its_workflow_with_its_values(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
        d = make_dashboard(
            c,
            placements=[{"id": "f", "source": "lib:addten:root", "values": {"x": 5}}],
        )
        target = d["placements"][0]["target"]
        assert [s["id"] for s in target["inputs"]] == ["x"]
        assert [s["id"] for s in target["outputs"]] == ["y"]

        def outputs(**body) -> dict:
            res = c.post(f"/api/dashboards/{d['id']}/placements/f/run", json=body)
            assert res.status_code == 200, res.text
            return next(e for e in wait_run(c, res.json()["run"]) if e["type"] == "result")

        assert outputs()["outputs"] == {"y": 15}
        # Values being typed go over the saved ones.
        assert outputs(inputs={"x": 1})["outputs"] == {"y": 11}
        queue = c.get("/api/queue").json()["runs"]
        assert {r["source"]["kind"] for r in queue} == {"dashboard"}
        missing = c.post(f"/api/dashboards/{d['id']}/placements/nope/run", json={})
        assert missing.status_code == 404


def test_placements_are_kept_inside_the_grids_rows():
    d = dashboards.Dashboard(
        columns=6,
        placements=[
            dashboards.Placement(source="s", x=0, y=0, w=12, h=500_000_000),
            dashboards.Placement(source="s", x=9, y=900_000_000, w=2, h=2),
        ],
    )
    [tall, low] = d.placements
    assert (tall.w, tall.h) == (6, dashboards.MAX_ROWS)
    assert (low.x, low.y) == (4, dashboards.MAX_ROW)


def test_dashboard_nodes_call_the_operations(tmp_path):
    with client(tmp_path) as c:
        made = run(
            c,
            doc(
                "mk",
                {
                    "root": grp(
                        [
                            node("n", "dashboards.create", values={"name": "Wall"}),
                            node(
                                "u",
                                "dashboards.update",
                                values={"changes": {"background": {"dim": 25}}},
                            ),
                            node("g", "dashboards.get"),
                            OUT,
                        ],
                        [
                            link("n", "dashboard", "u", "dashboard"),
                            link("u", "dashboard", "g", "dashboard"),
                            link("g", "name", "out", "r"),
                        ],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert made["status"] == "succeeded", made
        assert made["outputs"] == {"r": "Wall"}
        (only,) = c.get("/api/dashboards").json()["dashboards"]
        assert only["background"]["dim"] == 25


def test_a_placement_brought_back_onto_another_goes_under_it():
    d = dashboards.Dashboard(
        columns=6,
        placements=[
            dashboards.Placement(source="s", x=0, y=dashboards.MAX_ROW, w=4, h=3),
            dashboards.Placement(source="s", x=2, y=dashboards.MAX_ROW + 3, w=4, h=2),
            dashboards.Placement(source="s", x=0, y=900_000_000, w=3, h=2),
            dashboards.Placement(source="s", x=4, y=900_000_000, w=2, h=1),
        ],
    )
    [first, second, low, beside] = d.placements
    assert (first.y, second.y) == (dashboards.MAX_ROW, dashboards.MAX_ROW + 3)
    # Under the first, and the second it would land on next, in one pass.
    assert low.y == dashboards.MAX_ROW + 5
    # Where it lands on nothing, it stays where it's brought.
    assert beside.y == dashboards.MAX_ROW


def test_a_workflow_form_placed_without_a_height_is_a_forms_height():
    """An agent or a node placing a form gives no h; it gets the editor's five rows, not three."""
    from pathlib import Path

    from jig.dashboards import FORM_ROWS, Placement

    assert Placement(source="lib:wf:g").h == FORM_ROWS
    assert Placement(source="lib:wf:g", h=2).h == 2
    assert Placement(source="area").h == 3
    assert Placement(source="layout:x").h == 3
    editor = Path(__file__).parents[2] / "src/lib/editors/dashboard/placing.svelte.ts"
    placing = editor.read_text().split("export async function placeWorkflow")[1]
    assert f"const h = {FORM_ROWS};" in placing
