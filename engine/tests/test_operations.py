"""Operations and parity (docs/architecture/operations/README.md): catalogues, change announcements
and the operation nodes."""

from __future__ import annotations

import httpx2 as httpx
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from helpers import OUT, link, node, sock

from jig.app import create_app
from jig.operations import NOT_OPERATIONS, PARITY, Operations
from jig.operations.base import OperationsBase
from jig.paths import Paths
from jig.providers import ollama
from jig.registry import default_registry


def client(tmp_path, environ: dict | None = None) -> TestClient:
    return TestClient(
        create_app(
            static_dir=tmp_path,
            paths=Paths.under(tmp_path),
            environ={} if environ is None else environ,
            log_stderr=False,
        )
    )


def root(nodes: list, links: list, outputs: list) -> dict:
    return {
        "name": "Ops",
        "interface": {"inputs": [], "outputs": outputs},
        "nodes": [*nodes, OUT],
        "links": links,
    }


def doc(wf_id: str, name: str, group: dict) -> dict:
    return {"id": wf_id, "name": name, "root": "root", "groups": {"root": group}}


def run(c: TestClient, d: dict, cache: str = "off") -> dict:
    body = c.post("/api/run", json={"workflow": d, "cache": cache}).json()
    assert body["ok"], body
    out: dict = {}
    with c.websocket_connect(f"/api/runs/{body['run']}") as ws:
        while (e := ws.receive_json())["type"] != "done":
            if e["type"] == "result":
                out = e["outputs"]
            if e["type"] == "node_error":
                out = {"error": e["message"]}
    return {**e, "outputs": out, "run": body["run"]}


def one(c: TestClient, type_: str, values: dict, output: str, out_type: str = "string") -> dict:
    """Run a workflow of one node whose `output` feeds the Output."""
    d = doc(
        "ops",
        "Ops",
        root(
            [node("n", type_, values=values)],
            [link("n", output, "out", "r")],
            [sock("r", out_type, "R")],
        ),
    )
    return run(c, d)


def test_catalogues_are_made_with_parents_and_free_names(tmp_path):
    c = client(tmp_path)
    made = c.post("/api/catalogues", json={"path": "Text/Summaries"}).json()
    assert {x["path"] for x in made["catalogues"]} == {"Text", "Text/Summaries"}
    # The same path again is the same catalogue, unless a new one is asked for.
    again = c.post("/api/catalogues", json={"path": "Text/Summaries"}).json()
    assert again["catalogue"]["id"] == made["catalogue"]["id"]
    fresh = c.post("/api/catalogues", json={"path": "Text/Summaries", "unique": True}).json()
    assert fresh["catalogue"]["path"] == "Text/Summaries.001"


def test_renaming_and_moving_catalogues_moves_whats_inside(tmp_path):
    c = client(tmp_path)
    inner = c.post("/api/catalogues", json={"path": "Text/Summaries/Short"}).json()["catalogue"]
    text = next(x for x in c.get("/api/assets").json()["catalogues"] if x["path"] == "Text")
    c.post("/api/catalogues", json={"path": "Writing"})

    renamed = c.patch(f"/api/catalogues/{text['id']}", json={"name": "Prose"}).json()
    paths = {x["path"] for x in renamed["catalogues"]}
    assert {"Prose", "Prose/Summaries", "Prose/Summaries/Short"} <= paths

    # Renaming onto a sibling's name picks a free one, as in Blender.
    clash = c.patch(f"/api/catalogues/{text['id']}", json={"name": "Writing"}).json()
    assert clash["catalogue"]["path"] == "Writing.001"

    moved = c.patch(f"/api/catalogues/{inner['id']}", json={"parent": None}).json()
    assert moved["catalogue"]["path"] == "Short"
    # Not into itself, or into something inside it.
    assert c.patch(f"/api/catalogues/{text['id']}", json={"parent": text["id"]}).status_code == 400


def test_deleting_a_catalogue_deletes_whats_inside_it(tmp_path):
    c = client(tmp_path)
    c.post("/api/catalogues", json={"path": "A/B/C"})
    c.post("/api/catalogues", json={"path": "Other"})
    a = next(x for x in c.get("/api/assets").json()["catalogues"] if x["path"] == "A")
    left = c.delete(f"/api/catalogues/{a['id']}").json()["catalogues"]
    assert [x["path"] for x in left] == ["Other"]
    assert c.delete("/api/catalogues/nope").status_code == 404


def test_changes_are_announced_on_the_event_socket(tmp_path):
    c = client(tmp_path)
    with c.websocket_connect("/api/events") as ws:
        assert ws.receive_json()["type"] == "hello"
        c.post("/api/catalogues", json={"path": "Math"})
        seen = []
        while not any(m.get("what") == "catalogues" for m in seen):
            seen.append(ws.receive_json())
        c.put(
            "/api/workflows/w",
            json=doc("w", "W", root([], [], [])),
            headers={"x-jig-client": "tab-1"},
        )
        while not any(m.get("what") == "workflow" for m in seen):
            seen.append(ws.receive_json())
    change = next(m for m in seen if m.get("what") == "workflow")
    assert change["id"] == "w" and change["action"] == "saved"
    # The editor tab that made it, so that tab can tell its own changes from others'.
    assert change["by"]["kind"] == "user" and change["by"]["client"] == "tab-1"


def test_an_operation_node_changes_data_and_says_which_run_did_it(tmp_path):
    c = client(tmp_path)
    done = one(c, "assets.add_catalogue", {"path": "Made/By Node"}, "path")
    assert done["status"] == "succeeded"
    assert done["outputs"]["r"] == "Made/By Node"
    assert "Made/By Node" in {x["path"] for x in c.get("/api/assets").json()["catalogues"]}
    entry = next(
        e for e in c.get("/api/log").json()["entries"] if "Added the catalogue" in e["message"]
    )
    assert entry["by"]["kind"] == "run" and entry["by"]["run"] == done["run"]
    assert entry["by"]["text"] == "“Ops” › Add Catalogue"


def test_operation_nodes_have_side_effects_and_arent_cached(tmp_path):
    reg = default_registry()
    for type_ in ("assets.add_catalogue", "workflows.delete", "system.set_variable"):
        spec = reg.nodes[type_]
        assert spec.side_effects and not spec.cache
    desc = {n["id"]: n for n in reg.descriptor()["nodes"]}
    assert desc["file.save_text"]["side_effects"] == "Writes a file"
    assert "side_effects" not in desc["math.math"]
    assert not reg.nodes["workflows.list"].cache  # reads data that can change


def test_workflow_nodes_list_get_and_delete(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/keep", json=doc("keep", "Keep", root([], [], [])))
    c.put("/api/workflows/gone", json=doc("gone", "Gone", root([], [], [])))
    listed = one(c, "workflows.list", {}, "count", "int")
    assert listed["outputs"]["r"] == 2
    got = one(c, "workflows.get", {"workflow": "keep"}, "name")
    assert got["outputs"]["r"] == "Keep"
    deleted = one(c, "workflows.delete", {"workflow": "gone"}, "workflow")
    assert deleted["outputs"]["r"] == "gone"
    assert [w["id"] for w in c.get("/api/workflows").json()] == ["keep"]
    missing = one(c, "workflows.get", {"workflow": "gone"}, "name")
    assert missing["status"] == "failed" and "no saved workflow" in missing["outputs"]["error"]


def test_asset_nodes_mark_set_metadata_and_clear(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/src", json=doc("src", "Source", root([], [], [])))
    marked = one(c, "assets.mark", {"asset": "src"}, "key")
    assert marked["outputs"]["r"] == "lib:src:root"
    one(
        c,
        "assets.set_metadata",
        {
            "asset": "lib:src:root",
            "description": "Does it",
            "catalogue": "Tools/Text",
            "tags": "a, b",
        },
        "key",
    )
    (asset,) = c.get("/api/assets").json()["assets"]
    paths = {x["id"]: x["path"] for x in c.get("/api/assets").json()["catalogues"]}
    assert asset["description"] == "Does it" and asset["tags"] == ["a", "b"]
    assert paths[asset["catalogue"]] == "Tools/Text"
    # Empty fields leave what's there.
    one(c, "assets.set_metadata", {"asset": "src", "author": "Me"}, "key")
    (asset,) = c.get("/api/assets").json()["assets"]
    assert asset["description"] == "Does it" and asset["author"] == "Me"
    listed = one(c, "assets.list", {"catalogue": "Tools"}, "count", "int")
    assert listed["outputs"]["r"] == 1
    one(c, "assets.clear", {"asset": "lib:src:root"}, "key")
    assert c.get("/api/assets").json()["assets"] == []


def test_list_models_node_uses_the_same_client(tmp_path, monkeypatch):
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/api/show":  # what each is for
            return httpx.Response(200, json={"capabilities": ["completion"]})
        assert req.url.path == "/api/tags"
        return httpx.Response(200, json={"models": [{"name": "b:1"}, {"name": "a:7b"}]})

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handler))
    # The engine's own loop, as it runs: a request's ends with it, and a run still going too.
    with client(tmp_path) as c:
        done = one(c, "ai.list_models", {}, "values", "json")
    assert done["outputs"]["r"] == ["ollama:a:7b", "ollama:b:1"]


def test_each_operation_is_in_one_part():
    """`Operations` joins a part per domain; a name in two parts would silently hide one."""
    seen: dict[str, str] = {}
    for part in Operations.__mro__:
        if part in (Operations, object):
            continue
        for name in vars(part):
            if not name.startswith("__") and name in seen:
                raise AssertionError(f"{name} is in both {seen[name]} and {part.__name__}")
            seen.setdefault(name, part.__name__)
    assert OperationsBase in Operations.__mro__


def test_every_data_endpoint_has_a_node_or_a_reason(tmp_path):
    app = create_app(static_dir=tmp_path, paths=Paths.under(tmp_path), environ={}, log_stderr=False)
    routes = {
        f"{m} {r.path}"
        for r in app.routes
        if isinstance(r, APIRoute) and r.path.startswith("/api/")
        for m in (r.methods or set()) - {"HEAD", "OPTIONS"}
    }
    listed = {e for cap in PARITY for e in cap.api}
    assert listed <= routes, f"PARITY names endpoints that don't exist: {listed - routes}"
    assert set(NOT_OPERATIONS) <= routes, set(NOT_OPERATIONS) - routes
    unlisted = routes - listed - set(NOT_OPERATIONS)
    assert not unlisted, f"endpoints missing from PARITY (operations/parity.py): {sorted(unlisted)}"
    reg = default_registry()
    for cap in PARITY:
        assert cap.nodes or cap.why_no_node, f"{cap.name}: needs a node, or why it has none"
        for n in cap.nodes:
            assert n in reg.nodes, f"{cap.name}: no node {n!r}"
