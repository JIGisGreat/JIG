"""The Seed node: its seed moves before a node editor's run, which writes it back; runs elsewhere
leave it, but for Random (docs/nodes/math.md#seed)."""

from __future__ import annotations

import pytest
from helpers import OUT, group, link, node, sock, workflow
from test_automations import app_client

from jig import seeds


def seed(control: str, value: int = 5, id: str = "s") -> dict:
    return node(id, "input.seed", values={"control": control, "seed": value})


def _wf(groups: dict) -> dict:
    return workflow(groups).dump()


def root(nodes: list, links: list) -> dict:
    return group([*nodes, OUT], links, outputs=[sock("r", "int")])


def run(c, wf: dict, move: bool) -> tuple[list[dict], object]:
    res = c.post("/api/run", json={"workflow": wf, "move_seeds": move}).json()
    assert res["ok"], res
    with c.websocket_connect(f"/api/runs/{res['run']}") as ws:
        evs: list[dict] = []
        while not evs or evs[-1]["type"] != "done":
            evs.append(ws.receive_json())
    result = next(e for e in evs if e["type"] == "result")["outputs"]["r"]
    return res["seeds"], result


@pytest.fixture
def no_chance(monkeypatch):
    """Random seeds, counted from 100."""
    picked = iter(range(100, 200))
    monkeypatch.setattr(seeds, "fresh", lambda: next(picked))
    monkeypatch.setattr("jig.nodes.input.seed.fresh", lambda: next(picked))


@pytest.mark.parametrize(
    ("control", "before", "after"),
    [
        ("fixed", 5, 5),
        ("increment", 5, 6),
        ("decrement", 5, 4),
        ("decrement", 0, 0),
        ("random", 5, 100),
    ],
)
def test_the_node_editor_s_run_moves_the_seed_first_and_gets_it_back(
    tmp_path, no_chance, control, before, after
):
    wf = _wf({"root": root([seed(control, before)], [link("s", "seed", "out", "r")])})
    with app_client(tmp_path) as c:
        moved, result = run(c, wf, move=True)
    assert result == after
    assert moved == (
        []
        if control == "fixed"
        else [{"group": "root", "node": "s", "input": "seed", "value": after}]
    )


@pytest.mark.parametrize(
    ("control", "result"), [("increment", 5), ("decrement", 5), ("random", 100)]
)
def test_runs_elsewhere_leave_the_seed_but_random_picks_one(tmp_path, no_chance, control, result):
    wf = _wf({"root": root([seed(control)], [link("s", "seed", "out", "r")])})
    with app_client(tmp_path) as c:
        assert run(c, wf, move=False) == ([], result)


def test_a_seed_in_a_group_moves_once_for_every_instance(tmp_path):
    inner = group(
        [seed("increment"), node("o", "core.group_output")],
        [link("s", "seed", "o", "v")],
        outputs=[sock("v", "int")],
    )
    outer = root(
        [
            node("a", "core.group", group="g"),
            node("b", "core.group", group="g"),
            node("add", "math.integer_math", values={"operation": "add"}),
        ],
        [link("a", "v", "add", "a"), link("b", "v", "add", "b"), link("add", "result", "out", "r")],
    )
    with app_client(tmp_path) as c:
        moved, result = run(c, _wf({"root": outer, "g": inner}), move=True)
    assert moved == [{"group": "g", "node": "s", "input": "seed", "value": 6}] and result == 12


def test_a_linked_seed_or_each_run_and_an_unused_node_are_left(tmp_path):
    nodes = [
        node("i", "input.integer", values={"integer": 7}),
        seed("increment", id="linked"),
        node("menu", "input.string", values={"string": "increment"}),
        seed("fixed", id="by_link"),
        seed("increment", id="unused"),
        node("add", "math.integer_math", values={"operation": "add"}),
    ]
    links = [
        link("i", "integer", "linked", "seed"),
        link("menu", "string", "by_link", "control"),
        link("linked", "seed", "add", "a"),
        link("by_link", "seed", "add", "b"),
        link("add", "result", "out", "r"),
    ]
    with app_client(tmp_path) as c:
        assert run(c, _wf({"root": root(nodes, links)}), move=True) == ([], 12)


def test_a_linked_group_s_seed_is_never_moved():
    wf = workflow(
        {
            "root": root([node("inst", "core.group", group="lib:w:g")], []),
            "lib:w:g": {"name": "g", "link": {"workflow": "w", "group": "g"}},
        }
    )
    assert seeds._definition(wf, "inst/s") is None
    assert seeds._definition(wf, "s") == ("root", "s")


def test_a_locked_workflow_s_seeds_are_left(tmp_path, no_chance):
    wf = _wf({"root": root([seed("increment")], [link("s", "seed", "out", "r")])})
    with app_client(tmp_path) as c:
        assert run(c, wf | {"locked": True}, move=True) == ([], 5)


def results(c, res: dict) -> list:
    """Each queued run's result, in order."""
    out = []
    for rid in res["runs"]:
        with c.websocket_connect(f"/api/runs/{rid}") as ws:
            evs: list[dict] = []
            while not evs or evs[-1]["type"] != "done":
                evs.append(ws.receive_json())
        out.append(next(e for e in evs if e["type"] == "result")["outputs"]["r"])
    return out


def test_queueing_a_run_several_times_moves_the_seeds_for_each(tmp_path):
    wf = _wf({"root": root([seed("increment")], [link("s", "seed", "out", "r")])})
    with app_client(tmp_path) as c:
        res = c.post("/api/run", json={"workflow": wf, "move_seeds": True, "count": 3}).json()
        assert res["ok"] and res["run"] == res["runs"][0] and len(res["runs"]) == 3
        assert res["seeds"] == [{"group": "root", "node": "s", "input": "seed", "value": 8}]
        assert results(c, res) == [6, 7, 8]
        # Elsewhere, each run gives the seed as saved.
        res = c.post("/api/run", json={"workflow": wf, "count": 2}).json()
        assert res["seeds"] == [] and results(c, res) == [5, 5]
        # The runs one Run queued share a batch, for Cancel All.
        queue = {r["id"]: r for r in c.get("/api/queue").json()["runs"]}
        assert len({queue[rid]["batch"] for rid in res["runs"]}) == 1
        one = c.post("/api/run", json={"workflow": wf}).json()["run"]
        assert "batch" not in {r["id"]: r for r in c.get("/api/queue").json()["runs"]}[one]


def test_a_count_out_of_range_is_refused_and_the_most_is_served(tmp_path):
    wf = _wf({"root": root([seed("fixed")], [link("s", "seed", "out", "r")])})
    with app_client(tmp_path) as c:
        most = c.get("/api/health").json()["max_count"]
        assert c.post("/api/run", json={"workflow": wf, "count": 0}).status_code == 422
        assert c.post("/api/run", json={"workflow": wf, "count": most + 1}).status_code == 422


def test_a_seed_in_an_instance_in_a_zone_s_body_moves_for_each_run(tmp_path):
    inner = group(
        [node("in", "core.group_input"), seed("increment"), node("o", "core.group_output")],
        [link("s", "seed", "o", "v")],
        inputs=[sock("a", "float")],
        outputs=[sock("v", "int")],
    )
    state = [{"id": "s", "name": "Value", "type": "float"}]
    outer = root(
        [
            node("ri", "logic.repeat_input", pair="ro"),
            node("ro", "logic.repeat_output", items={"state": state}),
            node("g", "core.group", group="g"),
        ],
        [link("ri", "s", "g", "a"), link("g", "v", "ro", "s"), link("ro", "s", "out", "r")],
    )
    wf = _wf({"root": outer, "g": inner})
    with app_client(tmp_path) as c:
        res = c.post("/api/run", json={"workflow": wf, "move_seeds": True, "count": 2}).json()
        assert res["seeds"] == [{"group": "g", "node": "s", "input": "seed", "value": 7}]
        assert results(c, res) == [6, 7]
