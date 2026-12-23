"""Only node editor runs use the result cache; reused nodes never start; results can be cleared
by workflow and by node (docs/graph/execution/caching-and-live-runs.md#caching)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from helpers import OUT, group, link, node, sock, workflow
from test_automations import app_client, doubler, queue, save, wait_done
from test_run_workflow import caller


def _wf(wf_id: str = "w") -> dict:
    return workflow(
        {
            "root": group(
                [node("v", "input.value", values={"value": 1.5}), OUT],
                [link("v", "value", "out", "r")],
                outputs=[sock("r", "float")],
            )
        }
    ).dump() | {"id": wf_id}


def events(c: TestClient, body: dict) -> list[dict]:
    res = c.post("/api/run", json=body).json()
    assert res["ok"], res
    with c.websocket_connect(f"/api/runs/{res['run']}") as ws:
        out: list[dict] = []
        while not out or out[-1]["type"] != "done":
            out.append(ws.receive_json())
    return out


def started(evs: list[dict]) -> list[str]:
    return [e["node"] for e in evs if e["type"] == "node_started"]


def cached(evs: list[dict]) -> list[str]:
    return [e["node"] for e in evs if e["type"] == "node_finished" and e.get("cached")]


def test_runs_without_a_mode_neither_read_nor_store(tmp_path):
    with app_client(tmp_path) as c:
        events(c, {"workflow": _wf(), "cache": "reuse"})
        evs = events(c, {"workflow": _wf()})
        assert cached(evs) == [] and started(evs) == ["v"]
        c.delete("/api/cache")
        events(c, {"workflow": _wf()})
        assert c.get("/api/cache").json()["entries"] == 0


def test_a_reused_node_never_starts(tmp_path):
    with app_client(tmp_path) as c:
        first = events(c, {"workflow": _wf(), "cache": "reuse"})
        assert started(first) == ["v"]
        again = events(c, {"workflow": _wf(), "cache": "reuse"})
        assert cached(again) == ["v"] and started(again) == []


def test_results_are_cleared_by_workflow_and_by_node(tmp_path):
    with app_client(tmp_path) as c:
        events(c, {"workflow": _wf("a"), "cache": "reuse"})
        other = _wf("b")
        other["groups"]["root"]["nodes"][0]["values"]["value"] = 2.5
        events(c, {"workflow": other, "cache": "reuse"})
        assert c.get("/api/cache", params={"workflow": "a"}).json()["workflow_entries"] == 1
        assert c.delete("/api/cache", params={"workflow": "a", "node": "x"}).json()["cleared"] == 0
        assert c.delete("/api/cache", params={"workflow": "a", "node": "v"}).json()["cleared"] == 1
        info = c.get("/api/cache", params={"workflow": "b"}).json()
        assert info["entries"] == 1 and info["workflow_entries"] == 1
        assert c.delete("/api/cache", params={"workflow": "b"}).json()["cleared"] == 1
        empty = c.get("/api/cache").json()
        assert empty["entries"] == 0 and empty["max_bytes"] > 0


def test_runs_started_by_a_run_follow_its_mode(tmp_path):
    """Run Workflow's run reuses results when the node editor run that started it does, and
    runs fresh otherwise."""
    with app_client(tmp_path) as c:
        key = save(c, "dbl", "Doubler", doubler())
        doc = {"id": "caller", "name": "Caller", "root": "root", "groups": {"root": caller(key)}}
        for mode in ("reuse", "reuse", None):
            body = {"workflow": doc} | ({"cache": mode} if mode else {})
            parent = c.post("/api/run", json=body).json()["run"]
            assert wait_done(c, parent)["status"] == "succeeded"
        children = [r for r in queue(c).values() if r["source"].get("kind") == "run"]
        assert sorted(r["cache"] for r in children) == ["off", "reuse", "reuse"]
        assert sorted(r["cached"] for r in children) == [0, 0, 1]
