"""The activity log: runs' outcomes, node messages and the event socket, activity records, and the
rotated log files (docs/editors/info.md, docs/architecture/logging.md)."""

from __future__ import annotations

import asyncio
import gzip
import json
import os
import time

from fastapi.testclient import TestClient
from helpers import OUT, group, link, node, sock, state, workflow
from test_operations import client, doc, one, root, run
from test_queue import GATES, gated

from jig.activity import ACTIVITY_FILE, ENGINE_FILE, Limits, LogFiles, summarize
from jig.app import create_app
from jig.log import EngineLog
from jig.paths import Paths
from jig.runs import RunManager


def _client(tmp_path, **kw):
    return TestClient(create_app(static_dir=tmp_path / "none", paths=Paths.under(tmp_path), **kw))


def _wf():
    return workflow(
        {
            "root": group(
                [node("v", "input.value", values={"value": 2.0}), OUT],
                [link("v", "value", "out", "r")],
                outputs=[sock("r", "float", "Answer")],
            )
        }
    ).dump()


def _run(client, body):
    res = client.post("/api/run", json=body).json()
    assert res["ok"], res
    with client.websocket_connect(f"/api/runs/{res['run']}") as ws:
        while ws.receive_json()["type"] != "done":
            pass
    return res["run"]


def activity(tmp_path) -> list[dict]:
    text = (tmp_path / "logs" / ACTIVITY_FILE).read_text()
    return [json.loads(line) for line in text.splitlines()]


def test_runs_log_their_outcome_results_and_node_messages():
    async def go():
        GATES["e"] = asyncio.Event()
        GATES["e"].set()
        log = EngineLog()
        runs = RunManager(log=log)
        plan = gated("e")
        runs.submit(
            plan,
            workflow={"id": "wf", "name": "Flow"},
            outputs=[{"id": "r", "name": "Result", "type": "float"}],
        )
        await runs.idle()
        return list(log.entries)

    entries = asyncio.run(go())
    levels = [e["level"] for e in entries]
    assert levels == ["info", "info", "result"]
    assert entries[0]["message"] == "gate e opened" and entries[0]["label"] == "Gate"
    assert entries[1]["message"].startswith("“Flow” finished in")
    assert entries[2]["outputs"] == [{"id": "r", "name": "Result", "type": "float", "value": 1.0}]
    assert all(e["workflow"] == {"id": "wf", "name": "Flow"} for e in entries)


def test_events_socket_sends_the_log_and_queue_then_changes(tmp_path):
    client = _client(tmp_path)
    with client.websocket_connect("/api/events") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello" and hello["queue"] == []
        run_id = _run(client, {"workflow": _wf()})
        seen = []

        def is_result(m):
            return m["type"] == "log" and m["entry"]["level"] == "result"

        while not any(is_result(m) for m in seen):
            seen.append(ws.receive_json())
        result = next(m["entry"] for m in seen if is_result(m))
        assert result["outputs"][0]["name"] == "Answer" and result["outputs"][0]["value"] == 2.0
        assert result["run"] == run_id
        while not any(m["type"] == "queue" for m in seen):
            seen.append(ws.receive_json())
    queue = client.get("/api/queue").json()["runs"]
    assert [(r["id"], r["status"]) for r in queue] == [(run_id, "succeeded")]
    assert client.delete("/api/queue").json() == {"ok": True}
    assert client.get("/api/queue").json()["runs"] == []


def test_compile_issues_and_saves_are_logged(tmp_path):
    client = _client(tmp_path)
    bad = workflow(
        {
            "root": group(
                [node("s", "input.string"), node("m", "math.math"), OUT],
                [link("s", "string", "m", "a"), link("m", "result", "out", "r")],
                outputs=[sock("r", "float")],
            )
        }
    ).dump()
    assert client.post("/api/run", json={"workflow": bad}).json()["ok"] is False
    client.put("/api/workflows/wf", json=_wf())
    entries = client.get("/api/log").json()["entries"]
    assert entries[0]["level"] == "error" and entries[0]["node"] == "m"
    assert entries[-1]["message"] == "Saved the new workflow “Test”"
    assert client.delete("/api/log").json() == {"ok": True}
    assert client.get("/api/log").json()["entries"] == []


def test_saving_what_is_saved_records_nothing(tmp_path):
    client = _client(tmp_path)
    events = []
    state(client).ops.listeners.add(events.append)
    wf = _wf()
    answer = client.put("/api/workflows/wf", json=wf).json()
    assert answer["ok"] and answer["saved"] is True and "revision" in answer
    path = tmp_path / "data" / "workflows" / "wf.json"
    written = path.stat().st_mtime_ns
    answer = client.put("/api/workflows/wf", json=wf).json()
    assert answer["ok"] and answer["saved"] is False and "revision" in answer
    saves = [e for e in client.get("/api/log").json()["entries"] if "Saved" in e["message"]]
    assert len(saves) == 1 and len(events) == 1
    assert path.stat().st_mtime_ns == written


def test_a_save_says_what_changed(tmp_path):
    client = _client(tmp_path)
    client.put("/api/workflows/wf", json=_wf())
    wf = _wf()
    nodes, links = wf["groups"]["root"]["nodes"], wf["groups"]["root"]["links"]
    nodes[0]["values"] = {"value": 3.0}
    nodes[0]["position"] = [40, 0]
    nodes += [node("m", "math.math"), node("m2", "math.math"), node("s", "input.string")]
    links += [link("v", "value", "m", "a"), link("m", "result", "m2", "a")]
    wf["groups"]["root"]["interface"]["inputs"] = [sock("p", "string", "Path")]
    wf["name"] = "Sums"
    client.put("/api/workflows/wf", json=wf)
    assert client.get("/api/log").json()["entries"][-1]["message"] == (
        "Saved “Sums”: renamed it from “Test”, added 2 Math nodes, String, the input “Path” and "
        "2 links, changed a value, moved a node"
    )
    del nodes[2:]
    del links[1:]
    nodes[1]["ui"] = {"label": "Add", "colour": "#f00"}
    nodes[0]["mute"] = True
    client.put("/api/workflows/wf", json=wf)
    assert client.get("/api/log").json()["entries"][-1]["message"] == (
        "Saved “Sums”: removed 2 Math nodes, String and 2 links, changed how a node looks, "
        "renamed a node, muted a node"
    )
    wf["catalogue"] = "c1"
    client.put("/api/workflows/wf", json=wf)
    assert client.get("/api/log").json()["entries"][-1]["message"] == (
        "Saved “Sums”: changed its settings"
    )


def test_annotations_are_kept_layout_only_and_logged(tmp_path):
    # docs/editors/annotations.md#in-the-node-editor: kept with the group, unset fields left out.
    client = _client(tmp_path)
    client.put("/api/workflows/wf", json=_wf())
    wf = _wf()
    wf["groups"]["root"]["annotations"] = [
        {"id": "an_1", "points": [0, 0, 10, 5]},
        {"id": "an_2", "points": [1, 1, 1, 1], "colour": "red", "thickness": 6},
    ]
    client.put("/api/workflows/wf", json=wf)
    assert client.get("/api/log").json()["entries"][-1]["message"] == (
        "Saved “Test”: changed its annotations"
    )
    saved = client.get("/api/workflows/wf").json()["groups"]["root"]["annotations"]
    assert saved == [
        {"id": "an_1", "points": [0, 0, 10, 5]},
        {"id": "an_2", "points": [1, 1, 1, 1], "colour": "red", "thickness": 6},
    ]
    wf["groups"]["root"]["annotations"] = []
    client.put("/api/workflows/wf", json=wf)
    assert "annotations" not in client.get("/api/workflows/wf").json()["groups"]["root"]


def test_log_node_writes_to_info_as_its_node(tmp_path):
    c = client(tmp_path)
    one(c, "system.log", {"message": "Hello from a workflow", "level": "warning"}, "message")
    entry = next(
        e for e in c.get("/api/log").json()["entries"] if e["message"] == "Hello from a workflow"
    )
    assert entry["level"] == "warning" and entry["label"] == "Log"
    assert entry["workflow"]["name"] == "Ops"


def test_get_activity_finds_runs_and_failures(tmp_path):
    c = client(tmp_path)
    one(c, "workflows.get", {"workflow": "nope"}, "name")  # fails
    found = one(c, "system.get_activity", {"kind": "run", "failures": True}, "count", "int")
    assert found["outputs"]["r"] == 1


def test_each_node_is_recorded_with_inputs_outputs_and_time(tmp_path):
    c = client(tmp_path)
    d = doc(
        "m",
        "Maths",
        root(
            [node("add", "math.math", values={"operation": "add", "a": 2, "b": 3})],
            [link("add", "result", "out", "r")],
            [sock("r", "float", "R")],
        ),
    )
    first = run(c, d, "reuse")
    nodes = c.get(f"/api/runs/{first['run']}/activity").json()["nodes"]
    (add,) = nodes
    assert add["label"] == "Math" and add["inputs"]["a"] == 2 and add["outputs"]["result"] == 5
    assert add["duration_ms"] >= 0 and "cached" not in add
    second = run(c, d, "reuse")
    (again,) = c.get(f"/api/runs/{second['run']}/activity").json()["nodes"]
    assert again["cached"] is True
    records = activity(tmp_path)
    runs = [r for r in records if r["kind"] == "run"]
    assert [r["status"] for r in runs] == ["succeeded", "succeeded"]
    assert runs[0]["source"] == {"kind": "user"} and runs[0]["workflow"]["name"] == "Maths"
    assert sum(r["kind"] == "node" for r in records) == 2
    assert any(r["kind"] == "log" and "finished" in r["message"] for r in records)
    assert "INFO" in (tmp_path / "logs" / "jig.log").read_text()


def test_large_values_are_cut():
    assert summarize("x" * 10) == "x" * 10
    cut = summarize("x" * 5000, limit=100)
    assert cut.startswith("x" * 100) and "5,000 characters" in cut
    assert "characters of JSON" in summarize(list(range(2000)), limit=50)


def test_log_files_rotate_compress_and_keep_a_few(tmp_path):
    files = LogFiles(tmp_path, activity=Limits(0.001, 3, 30))  # about 1 KB a file
    for i in range(200):
        files.record({"kind": "test", "i": i, "pad": "." * 50})
    files.close()
    rotated = sorted(p.name for p in tmp_path.glob(f"{ACTIVITY_FILE}.*.gz"))
    assert rotated == [f"{ACTIVITY_FILE}.{n}.gz" for n in (1, 2, 3)]
    with gzip.open(tmp_path / f"{ACTIVITY_FILE}.1.gz", "rt") as f:
        assert json.loads(f.readline())["kind"] == "test"
    # The newest records are in the current file.
    assert files.read()[-1]["i"] == 199


def test_activity_is_kept_longer_than_the_engine_log(tmp_path):
    env = {"JIG_LOG_DAYS": "5", "JIG_ACTIVITY_KEEP": "40"}
    files = LogFiles.from_env(tmp_path, env, stderr=False)
    assert files.limits[ENGINE_FILE] == Limits(10, 10, 5)
    assert files.limits[ACTIVITY_FILE] == Limits(10, 40, 365)
    files.close()
    # A rotated file goes after its own log's days.
    old = time.time() - 10 * 86_400
    for name in (ENGINE_FILE, ACTIVITY_FILE):
        (tmp_path / f"{name}.1.gz").write_bytes(b"")
        os.utime(tmp_path / f"{name}.1.gz", (old, old))
    LogFiles.from_env(tmp_path, env, stderr=False).close()
    assert sorted(p.name for p in tmp_path.glob("*.gz")) == [f"{ACTIVITY_FILE}.1.gz"]


def test_logs_endpoint_reports_the_folder(tmp_path):
    c = client(tmp_path)
    c.post("/api/catalogues", json={"path": "X"})
    body = c.get("/api/logs").json()
    assert body["folder"] == str(tmp_path / "logs")
    assert body["bytes"] > 0 and ACTIVITY_FILE in body["files"]
    assert body["limits"][ACTIVITY_FILE] == {"max_mb": 10, "keep": 100, "days": 365}
