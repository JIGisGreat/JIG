from fastapi.testclient import TestClient
from helpers import OUT, group, link, node, sock, workflow

from jig.app import create_app
from jig.paths import Paths


def _client(tmp_path):
    return TestClient(create_app(static_dir=tmp_path / "none", paths=Paths.under(tmp_path)))


def _wf(**kw):
    return (
        workflow(
            {
                "root": group(
                    [node("v", "input.value", values={"value": 1.5}), OUT],
                    [link("v", "value", "out", "r")],
                    outputs=[sock("r", "float")],
                )
            }
        ).dump()
        | kw
    )


def test_run_streams_events_over_websocket(tmp_path):
    client = _client(tmp_path)
    res = client.post("/api/run", json={"workflow": _wf()}).json()
    assert res["ok"]
    with client.websocket_connect(f"/api/runs/{res['run']}") as ws:
        events = []
        while not events or events[-1]["type"] != "done":
            events.append(ws.receive_json())
    types = [e["type"] for e in events]
    assert types[0] == "run_started" and types[-1] == "done"
    assert next(e for e in events if e["type"] == "result")["outputs"] == {"r": 1.5}
    assert events[-1]["status"] == "succeeded"
    assert [e["seq"] for e in events] == list(range(len(events)))


def test_run_with_errors_is_refused_with_issues(tmp_path):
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
    res = client.post("/api/run", json={"workflow": bad}).json()
    assert res["ok"] is False
    assert res["issues"][0]["node"] == "m" and res["issues"][0]["socket"] == "a"


def test_validate(tmp_path):
    res = _client(tmp_path).post("/api/validate", json=_wf()).json()
    assert res == {"ok": True, "issues": [], "nodes": ["v"]}


def test_unknown_run_websocket_closes(tmp_path):
    client = _client(tmp_path)
    with client.websocket_connect("/api/runs/nope") as ws:
        msg = ws.receive()
        assert msg["type"] == "websocket.close" and msg["code"] == 4404


def test_workflow_crud(tmp_path):
    client = _client(tmp_path)
    assert client.get("/api/workflows").json() == []
    wf = _wf(name="My flow")
    answer = client.put("/api/workflows/wf", json=wf).json()
    assert answer["ok"] and answer["saved"] is True and "revision" in answer
    listed = client.get("/api/workflows").json()
    assert [(w["id"], w["name"]) for w in listed] == [("wf", "My flow")]
    assert client.get("/api/workflows/wf").json() == wf
    assert client.put("/api/workflows/other", json=wf).status_code == 400
    assert client.get("/api/workflows/..%2Fetc").status_code in (400, 404)
    assert client.delete("/api/workflows/wf").json() == {"ok": True}
    assert client.get("/api/workflows/wf").status_code == 404


def test_invalid_document_is_rejected(tmp_path):
    res = _client(tmp_path).post("/api/validate", json={"id": "x", "root": "missing", "groups": {}})
    assert res.status_code == 422


def _events(client, body):
    res = client.post("/api/run", json=body).json()
    assert res["ok"], res
    with client.websocket_connect(f"/api/runs/{res['run']}") as ws:
        events = []
        while not events or events[-1]["type"] != "done":
            events.append(ws.receive_json())
    return events


def _cached(events):
    return [e["node"] for e in events if e["type"] == "node_finished" and e.get("cached")]


def test_runs_share_the_result_cache(tmp_path):
    client = _client(tmp_path)
    reuse = {"workflow": _wf(), "cache": "reuse"}
    assert _cached(_events(client, reuse)) == []
    assert _cached(_events(client, reuse)) == ["v"]
    assert _cached(_events(client, {**reuse, "cache": "refresh"})) == []
    assert client.delete("/api/cache").json() == {"ok": True, "cleared": 1}
    assert _cached(_events(client, reuse)) == []


def test_viewer_run(tmp_path):
    wf = workflow(
        {
            "root": group(
                [node("v", "input.value", values={"value": 4.0}), node("p", "utility.preview")],
                [link("v", "value", "p", "value")],
            )
        }
    ).dump()
    events = _events(_client(tmp_path), {"workflow": wf, "viewer": "p"})
    assert {"type": "preview", "node": "p", "value": 4.0}.items() <= next(
        e for e in events if e["type"] == "preview"
    ).items()
    assert events[-1]["status"] == "succeeded"
