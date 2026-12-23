"""Wires between a dashboard's placements (docs/editors/dashboard/apps.md): an
input bound to another placement's output and what an event does, checked when added (F21c)."""

import pytest
from test_agents import client, save
from test_assets import ADD_TEN, doc
from test_dashboards import make_dashboard
from test_layouts import make_widget

from jig import dashboards
from jig.bindings import Binding

FORM = {"id": "form", "source": "lib:addten:root"}
FILES = {"id": "files", "source": "area", "area": {"type": "files"}}
TASKS = {"id": "tasks", "source": "area", "area": {"type": "tasks"}}
CHAT = {"id": "chat", "source": "area", "area": {"type": "chat"}}


def wire(placement: str, output: str) -> dict:
    return {"kind": "placement", "placement": placement, "output": output}


def setup(c) -> tuple[dict, str]:
    """A dashboard, and a widget with a parameter, an output, a press and a data source's run."""
    save(c, doc("addten", {"root": ADD_TEN}, name="Add Ten"))
    w = make_widget(
        c,
        type="widget",
        components=[{"id": "b", "type": "button"}],
        sources=[{"id": "s", "name": "Data", "workflow": ""}],
        parameters=[{"id": "city", "type": "string"}],
        outputs=[{"id": "picked", "type": "string"}],
        events=[
            {"id": "press", "component": "b", "event": "press"},
            {"id": "loaded", "source": "s"},
        ],
    )
    return make_dashboard(c), w["key"]


def patch(c, d: dict, placements: list[dict]):
    return c.patch(f"/api/dashboards/{d['id']}", json={"placements": placements})


def test_wires_are_kept_and_a_removed_placement_takes_what_named_it(tmp_path):
    with client(tmp_path) as c:
        d, widget = setup(c)
        placed = {
            "id": "w",
            "source": widget,
            "bindings": {"city": wire("files", "folder")},
            "actions": [
                {"event": "press", "placement": "form", "do": "run"},
                {
                    "event": "press",
                    "placement": "chat",
                    "input": "message",
                    "value": wire("w", "picked"),
                },
            ],
        }
        chat = {**CHAT, "bindings": {"agent": wire("tasks", "task")}}
        form = {**FORM, "actions": [{"event": "finished", "placement": "w", "do": "refresh"}]}
        res = patch(c, d, [FILES, TASKS, chat, form, placed])
        assert res.status_code == 200, res.text
        got = {p["id"]: p for p in res.json()["placements"]}
        assert got["w"]["bindings"] == placed["bindings"]
        assert got["w"]["actions"] == placed["actions"]
        assert got["files"]["bindings"] == {} and got["files"]["actions"] == []

        # Removing the Files and the form takes their wires; the rest stay.
        res = patch(c, d, [TASKS, chat, placed])
        assert res.status_code == 200, res.text
        w = next(p for p in res.json()["placements"] if p["id"] == "w")
        assert w["bindings"] == {} and w["actions"] == placed["actions"][1:]


@pytest.mark.parametrize(
    ("placements", "said"),
    [
        ([{**FILES, "bindings": {"folder": wire("nowhere", "folder")}}], "isn't on the dashboard"),
        ([TASKS, {**FILES, "bindings": {"folder": wire("tasks", "nothing")}}], "no output"),
        ([TASKS, {**FILES, "bindings": {"file": wire("tasks", "task")}}], "no input"),
        ([FILES, {**FORM, "bindings": {"x": wire("files", "folder")}}], "can't be converted"),
        (
            [FORM, {**FILES, "actions": [{"event": "x", "placement": "form", "do": "run"}]}],
            "no event",
        ),
        (
            [
                FILES,
                {**FORM, "actions": [{"event": "finished", "placement": "files", "do": "run"}]},
            ],
            "can't run",
        ),
        ([{**FILES, "bindings": {"folder": {"kind": "static", "value": "/"}}}], "can't bind"),
        (
            [FORM, {**FORM, "id": "f2", "actions": [{"event": "finished", "placement": "form"}]}],
            "one of them",
        ),
        # Loops, through a placement or two.
        ([{**FILES, "bindings": {"folder": wire("files", "folder")}}], "loops"),
        (
            [
                {**FILES, "bindings": {"folder": wire("tasks", "task")}},
                {**TASKS, "bindings": {"search": wire("files", "file")}},
            ],
            "loops",
        ),
        ([{**FORM, "actions": [{"event": "finished", "placement": "form", "do": "run"}]}], "loops"),
    ],
)
def test_a_wire_to_nothing_or_that_loops_is_refused(tmp_path, placements, said):
    with client(tmp_path) as c:
        d, _ = setup(c)
        res = patch(c, d, placements)
        assert res.status_code == 400 and said in res.text, res.text


def test_a_press_that_runs_a_form_showing_in_its_own_widget_is_no_loop(tmp_path):
    """A control's event only the viewer causes; a data source's run, its parameters can."""
    with client(tmp_path) as c:
        d, widget = setup(c)
        form = {
            **FORM,
            "actions": [
                {
                    "event": "finished",
                    "placement": "w",
                    "input": "city",
                    "value": {"kind": "static", "value": "x"},
                }
            ],
        }
        press = {
            "id": "w",
            "source": widget,
            "actions": [{"event": "press", "placement": "form", "do": "run"}],
        }
        assert patch(c, d, [form, press]).status_code == 200
        loaded = {**press, "actions": [{"event": "loaded", "placement": "form", "do": "run"}]}
        res = patch(c, d, [form, loaded])
        assert res.status_code == 400 and "loops" in res.text


def test_saved_wires_to_what_changed_since_are_kept(tmp_path):
    with client(tmp_path) as c:
        d, _ = setup(c)
        files = {**FILES, "bindings": {"folder": wire("tasks", "task")}}
        assert patch(c, d, [TASKS, files]).status_code == 200
        # The Tasks area becomes a Chat, which gives no task: the wire stays, and moving works.
        chat = {**TASKS, "area": {"type": "chat"}}
        assert patch(c, d, [chat, files]).status_code == 200
        assert patch(c, d, [chat, {**files, "x": 3}]).status_code == 200


def test_wires_put_back_as_they_were_saved_are_checked_only_for_loops(tmp_path):
    """A duplicate, and undoing a delete or a removal, put saved wires back (`restore`)."""
    with client(tmp_path) as c:
        d, _ = setup(c)
        files = {**FILES, "bindings": {"folder": wire("tasks", "task")}}
        assert patch(c, d, [TASKS, files]).status_code == 200
        chat = {**TASKS, "area": {"type": "chat"}}
        assert patch(c, d, [chat, files]).status_code == 200

        # The wire is to what changed since: a new dashboard with it is refused, a copy isn't.
        made = {"name": "Copy", "placements": [chat, files]}
        res = c.post("/api/dashboards", json=made)
        assert res.status_code == 400 and "“Chat” has no output task" in res.text, res.text
        assert c.post("/api/dashboards", json={**made, "restore": True}).status_code == 200

        # Undoing Remove Widget puts the placement back with its wires.
        assert patch(c, d, [chat]).status_code == 200
        url = f"/api/dashboards/{d['id']}"
        res = c.patch(url, json={"placements": [chat, files], "restore": True})
        assert res.status_code == 200, res.text
        assert res.json()["placements"][1]["bindings"] == files["bindings"]

        # A loop is still refused.
        looped = [{**FILES, "bindings": {"folder": wire("files", "folder")}}]
        res = c.patch(url, json={"placements": looped, "restore": True})
        assert res.status_code == 400 and "loops" in res.text


def test_the_document_refuses_a_wire_to_a_placement_it_hasnt():
    with pytest.raises(ValueError, match="isn't on the dashboard"):
        dashboards.Dashboard.model_validate(
            {"placements": [{**FILES, "actions": [{"event": "e", "placement": "x", "do": "run"}]}]}
        )
    b = Binding.model_validate(wire("a", "o"))
    assert b.model_dump() == wire("a", "o")


# ── A dashboard's parameters (F21h) ──────────────────────────────────────────

CITY = {"id": "city", "name": "City", "type": "string", "default": "Oslo"}


def test_inputs_bound_to_parameters_and_a_removed_parameter_takes_them(tmp_path):
    with client(tmp_path) as c:
        d, widget = setup(c)
        placed = {
            "id": "w",
            "source": widget,
            "bindings": {"city": {"kind": "param", "param": "city"}},
            "actions": [
                {
                    "event": "press",
                    "placement": "chat",
                    "input": "message",
                    "value": {"kind": "param", "param": "city"},
                },
            ],
        }
        res = c.patch(
            f"/api/dashboards/{d['id']}",
            json={"parameters": [CITY], "placements": [CHAT, placed]},
        )
        assert res.status_code == 200, res.text
        got = res.json()
        assert got["parameters"][0]["default"] == "Oslo"
        w = next(p for p in got["placements"] if p["id"] == "w")
        assert w["bindings"] == placed["bindings"] and w["actions"] == placed["actions"]

        # Removing the parameter takes what named it.
        res = c.patch(f"/api/dashboards/{d['id']}", json={"parameters": []})
        assert res.status_code == 200, res.text
        w = next(p for p in res.json()["placements"] if p["id"] == "w")
        assert w["bindings"] == {} and w["actions"] == []


def test_a_wire_to_a_parameter_it_hasnt_or_of_another_type_is_refused(tmp_path):
    with client(tmp_path) as c:
        d, widget = setup(c)
        placed = {
            "id": "w",
            "source": widget,
            "bindings": {"city": {"kind": "param", "param": "x"}},
        }
        res = patch(c, d, [placed])
        assert res.status_code == 400 and "hasn't" in res.text
        picture = {**CITY, "type": "image"}
        placed["bindings"] = {"city": {"kind": "param", "param": "city"}}
        res = c.patch(
            f"/api/dashboards/{d['id']}", json={"parameters": [picture], "placements": [placed]}
        )
        assert res.status_code == 400 and "converted" in res.text


def test_a_nested_dashboard_takes_its_parameters(tmp_path):
    with client(tmp_path) as c:
        d, _ = setup(c)
        inner = make_dashboard(c, name="Inner")
        assert (
            c.patch(f"/api/dashboards/{inner['id']}", json={"parameters": [CITY]}).status_code
            == 200
        )
        nested = {
            "id": "n",
            "source": "area",
            "area": {"type": "dashboard", "spaces": {"dashboard": {"dashboard": inner["key"]}}},
            "bindings": {"city": wire("tasks", "task")},
        }
        assert patch(c, d, [TASKS, nested]).status_code == 200
        res = patch(c, d, [TASKS, {**nested, "bindings": {"town": wire("tasks", "task")}}])
        assert res.status_code == 400 and "no input" in res.text


def test_only_what_new_wires_reach_is_asked_for_its_sockets():
    """Update Dashboard asks a placement what it offers only when a wire added names it or the
    walk for loops passes through it, not every placement on every change (H53)."""
    from jig.dashboard_wires import Sockets, check, form_sockets

    def placed(pid: str, bindings: dict | None = None) -> dashboards.Placement:
        return dashboards.Placement.model_validate(
            {"id": pid, "source": "lib:x:root", "bindings": bindings or {}}
        )

    asked: list[str] = []

    def sockets(p: dashboards.Placement) -> Sockets:
        asked.append(p.id)
        return form_sockets(p.id, {"n": "number"}, {"out": "number"})

    many = [placed(f"p{i}") for i in range(50)]
    a, b = placed("a"), placed("b", {"n": Binding(kind="placement", placement="a", output="out")})
    before = [*many, a, placed("b")]

    # Nothing added: no one is asked.
    check([*many, a, placed("b")], before, sockets)
    assert asked == []

    # A wire from a to b: they're asked, and the walk from b's input goes no further.
    check([*many, a, b], before, sockets)
    assert sorted(set(asked)) == ["a", "b"]


def test_wires_that_loop_after_a_widgets_interface_changes_are_found(tmp_path):
    """QA-34: loops are refused as wires are made, so one a widget's change makes is found by
    checking the saved wires again (`GET /api/dashboards/{id}/wires`, Check Dashboard Wires)."""
    with client(tmp_path) as c:
        d, widget = setup(c)
        form = {
            **FORM,
            "actions": [
                {
                    "event": "finished",
                    "placement": "w",
                    "input": "city",
                    "value": {"kind": "static", "value": "x"},
                }
            ],
        }
        press = {
            "id": "w",
            "source": widget,
            "actions": [{"event": "press", "placement": "form", "do": "run"}],
        }
        assert patch(c, d, [form, press]).status_code == 200
        url = f"/api/dashboards/{d['id']}/wires"
        assert c.get(url).json() == {"loop": None, "loop_said": None}
        # The widget's press becomes its data source's run, which its parameters cause.
        events = [{"id": "press", "source": "s"}]
        changed = c.patch(f"/api/layouts/{widget}", json={"events": events})
        assert changed.status_code == 200, changed.text
        found = c.get(url).json()
        assert "loops back on itself" in found["loop"] and found["loop_said"]
