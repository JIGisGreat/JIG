"""The State zone's state, kept between runs in `system` (docs/graph/zones/kinds.md#state):
by key, reset, kept only by a run that finishes and isn't a viewer's, a run at a time, and
dropped with its workflow."""

from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace
from typing import cast

from helpers import IN, OUT, group, link, node, sock, state
from test_branches import on_loop
from test_database import app_client
from test_images import aged, picture

from jig import images
from jig.compiler import FlatNode
from jig.document import Workflow
from jig.operations.zone_state import zone_paths
from jig.zone_runner import _carried
from jig.zone_state import RunState

ITEMS = [
    {"id": "s", "name": "Value", "type": "float"},
    {"id": "n", "name": "Count", "type": "int"},
    {"id": "since", "name": "Since", "type": "float"},
    {"id": "last", "name": "Last", "type": "string"},
]


def counter(wf_id: str = "counter") -> dict:
    """Adds 1 to Value, from 0, and gives Run Count, Since Last Run and Last Run through the
    state; Text is joined to the value and parsed as JSON, so a letter in it fails the run."""
    nodes = [
        IN,
        node("si", "logic.state_input", pair="so", values={"s": 0.0}),
        node("so", "logic.state_output", items={"state": ITEMS}),
        node("add", "math.math", values={"b": 1.0}),
        node("join", "text.join"),
        node("parse", "data.parse_json"),
        OUT,
    ]
    links = [
        link("in", "key", "si", "key"),
        link("in", "reset", "si", "reset"),
        link("in", "skip", "so", "skip"),
        link("si", "s", "add", "a"),
        link("add", "result", "so", "s"),
        link("si", "run_count", "so", "n"),
        link("si", "since_last_run", "so", "since"),
        link("si", "last_run", "so", "last"),
        link("so", "s", "join", "strings"),
        link("in", "text", "join", "strings"),
        link("join", "string", "parse", "string"),
        *(link("so", i["id"], "out", i["id"]) for i in ITEMS),
        link("parse", "value", "out", "j"),
    ]
    inputs = [
        sock("key", "string", default=""),
        sock("reset", "bool", default=False),
        sock("skip", "bool", default=False),
        sock("text", "string", default=""),
    ]
    outputs = [sock(i["id"], i["type"]) for i in ITEMS] + [sock("j", "json")]
    return {
        "id": wf_id,
        "name": "Counter",
        "root": "root",
        "groups": {"root": group(nodes, links, inputs, outputs)},
    }


def go(c, d: dict, viewer: str | None = None, **inputs) -> dict:
    """A run's outputs, or its error."""
    body = c.post("/api/run", json={"workflow": d, "inputs": inputs, "viewer": viewer}).json()
    assert body["ok"], body
    out: dict = {}
    with c.websocket_connect(f"/api/runs/{body['run']}") as ws:
        while (e := ws.receive_json())["type"] != "done":
            if e["type"] == "result":
                out = e["outputs"]
    return {"error": e["error"]["message"]} if e.get("error") else out


def kept(c) -> list[dict]:
    store = state(c).ops.zone_state
    return on_loop(c, store._run, "SELECT workflow, zone, key, count FROM zone_state")


def test_each_run_takes_up_where_the_last_one_left_off(tmp_path):
    with app_client(tmp_path) as c:
        d = counter()
        first = go(c, d)
        assert first["s"] == 1.0 and first["n"] == 0 and first["since"] == 0.0
        assert first["last"] == ""
        time.sleep(0.05)
        second = go(c, d)
        assert second["s"] == 2.0 and second["n"] == 1 and second["since"] > 0
        assert second["last"][:4].isdigit() and "T" in second["last"]
        assert kept(c) == [{"workflow": "counter", "zone": "so", "key": "", "count": 2}]
        # Another workflow's zone at the same path has a state of its own.
        assert go(c, counter("other"))["s"] == 1.0


def test_each_key_keeps_its_own_and_reset_starts_again(tmp_path):
    with app_client(tmp_path) as c:
        d = counter()
        go(c, d, key="a")
        go(c, d, key="a")
        assert go(c, d, key="b")["s"] == 1.0
        assert go(c, d, key="a")["s"] == 3.0
        again = go(c, d, key="a", reset=True)
        assert again["s"] == 1.0 and again["n"] == 0 and again["last"] == ""
        assert go(c, d, key="a")["s"] == 2.0


def test_a_failed_skipped_or_viewer_run_keeps_nothing(tmp_path):
    with app_client(tmp_path) as c:
        d = counter()
        go(c, d)
        failed = go(c, d, text="x")
        assert "JSON" in failed["error"] or "json" in failed["error"]
        # Skip passes the kept state through, and keeps nothing, so Since Last Run grows.
        skipped = go(c, d, skip=True)
        assert skipped["s"] == 1.0 and skipped["n"] == 0
        go(c, d, viewer="add")  # Run to Here reads it, and keeps nothing
        assert go(c, d)["s"] == 2.0


def test_a_second_run_of_a_state_waits_for_the_first_to_save(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        where = ("counter", "so", "")

        async def two() -> dict | None:
            first, second = RunState(ops, None, True), RunState(ops, None, True)
            assert await first.read(where) is None
            waiting = asyncio.ensure_future(second.read(where))
            await asyncio.sleep(0.05)
            assert not waiting.done()
            first.put(where, {"values": {"s": 5.0}, "at": time.time(), "count": 1})
            await first.save()
            first.release()
            got = await waiting
            second.release()
            return got

        got = on_loop(c, two)
        assert got is not None and got["values"] == {"s": 5.0} and got["count"] == 1
        # No run holds or waits for it: its turn isn't kept in memory.
        assert ops.zone_state._turns == {} and ops.zone_state._wanted == {}


def test_two_calls_at_once_in_one_run_each_take_up_where_the_other_left_off(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        where = ("counter", "so", "")

        async def at_once() -> int:
            run = RunState(ops, None, True)

            async def call(inner: bool = False) -> None:
                async with run.using(where):
                    last = await run.read(where)
                    await asyncio.sleep(0.02)
                    if inner:  # a call inside this one (a tool its body calls) doesn't wait
                        await call()
                    count = (last or {"count": 0})["count"] + 1
                    run.put(where, {"values": {}, "at": time.time(), "count": count})

            await asyncio.wait_for(asyncio.gather(call(), call()), 5)
            await asyncio.wait_for(call(inner=True), 5)
            run.release()
            return run.pending[where]["count"]

        # Neither lost: 1, 2; then a call inside one, which takes up where 2 left off (3), and
        # the outer call's own put, from what it read (3).
        assert on_loop(c, at_once) == 3


def test_a_run_holding_a_deleted_workflow_s_state_keeps_nothing(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        assert c.put("/api/workflows/counter", json=counter()).json()["ok"]
        where = ("counter", "so", "")

        async def holding() -> None:
            run = RunState(ops, None, True)
            await run.read(where)
            await asyncio.to_thread(c.delete, "/api/workflows/counter")
            await asyncio.sleep(0.2)
            run.put(where, {"values": {"s": 1.0}, "at": time.time(), "count": 1})
            await run.save()
            run.release()

        on_loop(c, holding)
        assert kept(c) == []


def nested(wf_id: str = "nested", inside: bool = True) -> dict:
    """Counter's group as G, placed in the root as `inst` (or not)."""
    d = counter(wf_id)
    nodes = [node("inst", "core.group", group="G"), OUT] if inside else [OUT]
    links = [link("inst", "s", "out", "s")] if inside else []
    root = group(nodes, links, [], [sock("s", "float")])
    return {**d, "groups": {"root": root, "G": d["groups"]["root"]}}


def test_a_group_run_on_its_own_keeps_its_zones_apart_and_a_save_drops_those_gone(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        assert c.put("/api/workflows/nested", json=nested()).json()["ok"]
        assert go(c, nested())["s"] == 1.0

        async def alone() -> None:
            run = ops.start_run(ops.runnable("lib:nested:G"))[0]
            assert run is not None
            await run.finished_event.wait()
            assert run.status == "succeeded", run.error

        on_loop(c, alone)
        assert sorted(r["zone"] for r in kept(c)) == ["G>so", "inst/so"]
        # The instance deleted: its state goes as the workflow's saved; the group's stays.
        assert c.put("/api/workflows/nested", json=nested(inside=False)).json()["ok"]
        on_loop(c, asyncio.sleep, 0.2)
        assert [r["zone"] for r in kept(c)] == ["G>so"]
        alone_only = nested(inside=False)
        del alone_only["groups"]["G"]
        assert c.put("/api/workflows/nested", json=alone_only).json()["ok"]
        on_loop(c, asyncio.sleep, 0.2)
        assert kept(c) == []


def test_zone_paths_go_through_instances_and_keep_missing_groups_states():
    wf = Workflow.model_validate(nested())
    assert zone_paths(wf, set()) == ({"inst/so", "G>so"}, set())
    linked = nested()
    linked["groups"]["root"]["nodes"][0]["group"] = "lib:gone:root"
    linked["groups"]["lib:gone:root"] = {"name": "Gone", "link": {"workflow": "gone"}}
    zones, unknown = zone_paths(Workflow.model_validate(linked), {"lib:gone:root"})
    assert zones == {"G>so"} and unknown == {"inst/"}


def test_a_kept_value_follows_its_item_s_type():
    node = cast(FlatNode, SimpleNamespace(outputs={"a": "string", "b": "int", "c": "image"}))
    last = {"values": {"a": 2.5, "b": "abc", "c": [1]}, "types": {"a": "float", "b": "string"}}
    assert _carried(node, "a", last, "") == "2.5"  # converted as a link would
    assert _carried(node, "b", last, 7) == 7  # can't be: its starting value
    assert _carried(node, "c", last, None) == [1]  # kept before types were: as it was
    assert _carried(node, "d", last, "new") == "new"  # added since
    last["types"]["c"] = "json"
    assert _carried(node, "c", last, None) is None  # JSON can't be a picture


def test_a_picture_a_state_keeps_isn_t_swept(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        made = ops.keep_image(picture())
        where = ("counter", "so", "")
        on_loop(c, ops.zone_state.put, {where: {"values": {"p": made}, "at": 0.0, "count": 1}})
        path = ops.image_file(made)
        aged(path, images.KEEP_SECONDS + 60)
        assert on_loop(c, ops.sweep_images) == 0 and path.is_file()
        on_loop(c, ops.zone_state.reset, "counter", None, None)
        aged(path, images.KEEP_SECONDS + 60)
        assert on_loop(c, ops.sweep_images) == 1 and not path.exists()


def test_a_state_goes_with_its_workflow(tmp_path):
    with app_client(tmp_path) as c:
        d = counter()
        assert c.put("/api/workflows/counter", json=d).json()["ok"]
        go(c, d)
        go(c, counter("unsaved"))
        assert c.delete("/api/workflows/counter").status_code == 200
        on_loop(c, asyncio.sleep, 0.2)
        assert [r["workflow"] for r in kept(c)] == ["unsaved"]
        # One whose workflow went while it couldn't be dropped goes at start-up.
        on_loop(c, state(c).ops.sweep_zone_state)
        assert kept(c) == []


def test_states_are_listed_and_reset_by_workflow_zone_and_key(tmp_path):
    with app_client(tmp_path) as c:
        heard: list[dict] = []
        state(c).ops.listeners.add(lambda e: heard.append(e) if e["what"] == "zone_state" else None)
        d = counter()
        for key in ("a", "a", "b", ""):
            go(c, d, key=key)
        assert heard[-1]["action"] == "saved" and heard[-1]["states"] == [{"zone": "so", "key": ""}]
        assert heard[-1]["by"]["kind"] == "run"
        found = c.get("/api/workflows/counter/zone-state").json()
        listed = found["states"]
        assert found["total"] == 3
        assert [(s["zone"], s["key"], s["run_count"]) for s in listed] == [
            ("so", "", 1),
            ("so", "a", 2),
            ("so", "b", 1),
        ]
        assert listed[1]["values"]["s"] == 2.0 and "T" in listed[1]["last_run"]
        listing = "/api/workflows/counter/zone-state"
        assert c.get(f"{listing}?zone=x").json() == {"states": [], "total": 0}
        # A page, and how many there are: past the end, none.
        page = c.get(f"{listing}?zone=so&limit=1&start=1").json()
        assert [s["key"] for s in page["states"]] == ["a"] and page["total"] == 3
        assert c.get(f"{listing}?limit=2").json()["total"] == 3
        assert c.get(f"{listing}?start=5").json() == {"states": [], "total": 3}
        assert c.get(f"{listing}?limit=0").status_code == 400

        reset = c.post("/api/workflows/counter/zone-state/reset", json={"zone": "so", "key": "a"})
        assert reset.json() == {"ok": True, "reset": 1}
        assert heard[-1]["action"] == "reset" and heard[-1]["key"] == "a"
        assert go(c, d, key="a")["s"] == 1.0
        # Every key of every zone.
        assert c.post("/api/workflows/counter/zone-state/reset", json={}).json()["reset"] == 3
        assert c.get("/api/workflows/counter/zone-state").json()["states"] == []
        bad = c.post("/api/workflows/%20/zone-state/reset", json={})
        assert bad.status_code == 400


def lister(target: str, all_keys: bool = True, key: str = "") -> dict:
    """Resets `target`'s zone `so` (one key, with All Keys off), then lists what's left."""
    nodes = [
        node(
            "r",
            "workflows.reset_zone_state",
            values={"workflow": target, "zone": "so", "all_keys": all_keys, "key": key},
        ),
        node("l", "workflows.list_zone_state"),
        OUT,
    ]
    links = [
        link("r", "workflow", "l", "workflow"),
        link("r", "reset", "out", "reset"),
        link("l", "states", "out", "states"),
        link("l", "total", "out", "total"),
    ]
    outputs = [sock("reset", "int"), sock("states", "json"), sock("total", "int")]
    return {
        "id": "lister",
        "name": "Lister",
        "root": "root",
        "groups": {"root": group(nodes, links, [], outputs)},
    }


def test_the_nodes_list_and_reset_another_workflow_s_states(tmp_path):
    with app_client(tmp_path) as c:
        d = counter()
        for key in ("a", "b"):
            go(c, d, key=key)
        one = go(c, lister("counter", all_keys=False, key="a"))
        assert one["reset"] == 1 and [s["key"] for s in one["states"]] == ["b"]
        assert one["total"] == 1
        rest = go(c, lister("counter"))
        assert rest == {"reset": 1, "states": [], "total": 0}
