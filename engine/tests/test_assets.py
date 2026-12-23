"""Assets, catalogues and linked workflows (docs/graph/groups.md#linked-workflows,
docs/library/assets.md)."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from helpers import IN, OUT, link, node, sock

from jig.app import create_app
from jig.library import link_key, parse_key
from jig.paths import Paths


def doc(wf_id: str, groups: dict, name: str | None = None) -> dict:
    return {"id": wf_id, "name": name or wf_id, "root": "root", "groups": groups}


def grp(nodes, links, inputs=None, outputs=None, name="g", **extra) -> dict:
    return {
        "name": name,
        "interface": {"inputs": inputs or [], "outputs": outputs or []},
        "nodes": nodes,
        "links": links,
        **extra,
    }


# Source: "Add Ten" adds 10 to its input. Its root is marked as an asset, and so is a group
# inside it that wraps a nested local group.
ADD_TEN = grp(
    [
        IN,
        node("add", "math.math", values={"operation": "add", "b": 10}),
        OUT,
    ],
    [link("in", "x", "add", "a"), link("add", "result", "out", "y")],
    inputs=[sock("x", "float", "X", 1)],
    outputs=[sock("y", "float", "Y")],
    name="Add Ten",
    asset={"description": "Adds ten", "tags": ["math"]},
)


INNER = grp(
    [IN, node("dbl", "math.math", values={"operation": "multiply", "b": 2}), OUT],
    [link("in", "x", "dbl", "a"), link("dbl", "result", "out", "y")],
    inputs=[sock("x", "float", "X", 0)],
    outputs=[sock("y", "float", "Y")],
    name="Double",
)


WRAP = grp(
    [IN, node("i", "core.group", group="g_inner"), OUT],
    [link("in", "x", "i", "x"), link("i", "y", "out", "y")],
    inputs=[sock("x", "float", "X", 0)],
    outputs=[sock("y", "float", "Y")],
    name="Wrapped Double",
    asset={"catalogue": "cat-1"},
)


def stub(wf: str, gid: str, name="", inputs=None, outputs=None) -> dict:
    return grp([], [], inputs, outputs, name=name, link={"workflow": wf, "group": gid})


def user(key: str, value=5) -> dict:
    """A workflow whose root runs a linked instance of `key` on `value`."""
    parsed = parse_key(key)
    assert parsed is not None
    wf, gid = parsed
    return doc(
        "user",
        {
            "root": grp(
                [node("inst", "core.group", group=key, values={"x": value}), OUT],
                [link("inst", "y", "out", "r")],
                outputs=[sock("r", "float", "R")],
            ),
            key: stub(wf, gid, "Linked", [sock("x", "float", "X")], [sock("y", "float", "Y")]),
        },
    )


def client(tmp_path) -> TestClient:
    return TestClient(create_app(static_dir=tmp_path, paths=Paths.under(tmp_path)))


def save(c: TestClient, d: dict) -> None:
    assert c.put(f"/api/workflows/{d['id']}", json=d).status_code == 200


def run(c: TestClient, d: dict) -> dict:
    body = c.post("/api/run", json={"workflow": d}).json()
    if not body["ok"]:
        return body
    out: dict = {}
    with c.websocket_connect(f"/api/runs/{body['run']}") as ws:
        while (e := ws.receive_json())["type"] != "done":
            if e["type"] == "result":
                out = e["outputs"]
    return {**e, "outputs": out}


def test_link_keys():
    assert parse_key(link_key("wf-1", "g_2")) == ("wf-1", "g_2")
    assert parse_key("g_local") is None
    assert parse_key("lib:broken") is None


def test_linked_instance_runs_from_the_saved_source(tmp_path):
    c = client(tmp_path)
    save(c, doc("src", {"root": ADD_TEN}, "Add Ten"))
    done = run(c, user(link_key("src", "root"), 5))
    assert done["status"] == "succeeded"
    assert done["outputs"]["r"] == 15

    # Edit and save the source: the link follows it.
    changed = {**ADD_TEN, "nodes": [IN, {**ADD_TEN["nodes"][1], "values": {"b": 100}}, OUT]}
    save(c, doc("src", {"root": changed}, "Add Ten"))
    assert run(c, user(link_key("src", "root"), 5))["outputs"]["r"] == 105


def test_nested_groups_of_a_linked_group_come_along(tmp_path):
    c = client(tmp_path)
    save(c, doc("lib", {"root": grp([OUT], []), "g_wrap": WRAP, "g_inner": INNER}))
    key = link_key("lib", "g_wrap")
    found = c.post("/api/links", json={"workflow": "user", "keys": [key]}).json()
    assert set(found["groups"]) == {key, "lib:lib:g_inner"}
    assert found["groups"][key]["nodes"][1]["group"] == "lib:lib:g_inner"
    assert found["groups"][key]["link"] == {"workflow": "lib", "group": "g_wrap"}
    assert found["groups"][key]["asset"] is None
    assert run(c, user(key, 4))["outputs"]["r"] == 8


def test_missing_source_fails_only_when_needed(tmp_path):
    c = client(tmp_path)
    key = link_key("gone", "root")
    body = c.post("/api/run", json={"workflow": user(key)}).json()
    assert not body["ok"]
    assert any("missing" in i["message"] and i["path"] == "inst" for i in body["issues"])

    # Not linked toward the Output: it doesn't block the run.
    d = user(key)
    d["groups"]["root"]["links"] = []
    assert c.post("/api/run", json={"workflow": d}).json()["ok"]

    found = c.post("/api/links", json={"workflow": "user", "keys": [key]}).json()
    assert found["groups"] == {} and key in found["missing"]
    # Why, as a message the editor translates.
    assert found["missing_said"][key]["id"] == "the workflow it's linked from is missing"


def test_a_cycle_through_another_workflow_is_rejected(tmp_path):
    """Refused as it's saved; one already on disk (before this) is still refused as it runs."""
    c = client(tmp_path)

    # "b" links the root of "a"; "a" links the root of "b".
    def calls(other: str, out: str, into: str) -> dict:
        key = f"lib:{other}:root"
        return grp(
            [node("i", "core.group", group=key), OUT],
            [link("i", out, "out", into)],
            outputs=[sock(into, "float")],
        )

    a = doc(
        "a",
        {
            "root": calls("b", "y", "r"),
            "lib:b:root": stub("b", "root", "B", [], [sock("y", "float")]),
        },
    )
    b = doc(
        "b",
        {
            "root": calls("a", "r", "y"),
            "lib:a:root": stub("a", "root", "A", [], [sock("r", "float")]),
        },
    )
    save(c, a)
    refused = c.put("/api/workflows/b", json=b)
    assert refused.status_code == 400 and "contain itself" in refused.json()["detail"]
    body = c.post("/api/run", json={"workflow": b}).json()
    assert not body["ok"]
    assert any("contains itself" in i["message"] for i in body["issues"])
    # Written by hand before it was refused, it's there to be read.
    (tmp_path / "data" / "workflows" / "b.json").write_text(json.dumps(b))
    # Resolving from "a": b's link back to a's root is a's own root, not another copy.
    found = c.post("/api/links", json={"workflow": "a", "keys": ["lib:b:root"]}).json()
    assert found["groups"]["lib:b:root"]["nodes"][0]["group"] == "root"


def test_asset_index_and_catalogues(tmp_path):
    c = client(tmp_path)
    save(c, doc("src", {"root": ADD_TEN}, "Add Ten"))
    save(c, doc("lib", {"root": grp([OUT], []), "g_wrap": WRAP, "g_inner": INNER}, "Library"))
    save(c, user(link_key("src", "root")) | {"name": "User"})
    body = c.get("/api/assets").json()
    by_name = {a["name"]: a for a in body["assets"]}
    assert set(by_name) == {"Add Ten", "Wrapped Double"}  # unmarked groups aren't assets
    add = by_name["Add Ten"]
    assert add["key"] == "lib:src:root" and add["root"] and add["type"] == "workflow"
    assert add["description"] == "Adds ten" and add["tags"] == ["math"]
    assert add["interface"]["inputs"][0]["name"] == "X"
    assert by_name["Wrapped Double"]["catalogue"] == "cat-1"
    assert by_name["Wrapped Double"]["workflow"] == {"id": "lib", "name": "Library"}
    assert body["catalogues"] == []

    made = c.post("/api/catalogues", json={"path": " Math / Basic "}).json()
    assert made["catalogue"]["path"] == "Math/Basic"
    # Parents are made too (catalogue operations are tested in test_operations.py).
    assert {x["path"] for x in c.get("/api/assets").json()["catalogues"]} == {"Math", "Math/Basic"}
    assert c.post("/api/catalogues", json={"path": " / "}).status_code == 400


def test_uses_lists_linked_workflows_transitively(tmp_path):
    c = client(tmp_path)
    save(c, doc("src", {"root": ADD_TEN}, "Add Ten"))
    mid = user(link_key("src", "root"))
    mid = {**mid, "id": "mid", "name": "Mid"}
    mid["groups"]["root"]["asset"] = {}
    save(c, mid)
    by_name = {a["name"]: a for a in c.get("/api/assets").json()["assets"]}
    assert by_name["Mid"]["uses"] == ["src"]
    assert by_name["Add Ten"]["uses"] == []


def test_patch_a_saved_group(tmp_path):
    c = client(tmp_path)
    save(c, doc("src", {"root": ADD_TEN}, "Add Ten"))
    asset = {"description": "New", "author": "Me"}
    r = c.patch("/api/workflows/src/groups/root", json={"asset": asset})
    assert r.status_code == 200
    saved = c.get("/api/workflows/src").json()
    assert saved["groups"]["root"]["asset"]["author"] == "Me"
    assert len(saved["groups"]["root"]["nodes"]) == len(ADD_TEN["nodes"])

    # Renaming the root renames the workflow.
    c.patch("/api/workflows/src/groups/root", json={"name": "Plus Ten"})
    assert c.get("/api/workflows/src").json()["name"] == "Plus Ten"
    assert c.get("/api/workflows/src").json()["groups"]["root"]["asset"]["author"] == "Me"

    # null clears the asset; sending nothing leaves it alone.
    c.patch("/api/workflows/src/groups/root", json={"asset": None})
    assert c.get("/api/workflows/src").json()["groups"]["root"]["asset"] is None
    assert c.get("/api/assets").json()["assets"] == []
    assert c.patch("/api/workflows/src/groups/nope", json={}).status_code == 404
    assert c.patch("/api/workflows/none/groups/root", json={}).status_code == 404


DEFAULTS = {
    "JIG_ASSET_AUTHOR": "Ada",
    "JIG_ASSET_LICENCE": "CC-BY-4.0",
    "JIG_ASSET_COPYRIGHT": "© 2026 Ada",
}


def test_marking_as_an_asset_fills_in_the_defaults(tmp_path):
    """Preferences' Author, Licence and Copyright (docs/library/assets.md#defaults) fill what a
    mark doesn't give, for every kind; what it gives, even empty, is kept."""
    from test_agents import make_agent

    c = TestClient(
        create_app(
            static_dir=tmp_path,
            paths=Paths.under(tmp_path),
            environ=dict(DEFAULTS),
            log_stderr=False,
        )
    )
    want = {"author": "Ada", "licence": "CC-BY-4.0", "copyright": "© 2026 Ada"}

    def meta(a: dict) -> dict:
        return {k: a[k] for k in want}

    # A saved workflow's group: given nothing, then given an author and an empty licence.
    plain = {k: v for k, v in ADD_TEN.items() if k != "asset"}
    save(c, doc("a", {"root": plain}, "A"))
    save(c, doc("b", {"root": plain}, "B"))
    c.patch("/api/workflows/a/groups/root", json={"asset": {}})
    c.patch("/api/workflows/b/groups/root", json={"asset": {"author": "Bo", "licence": ""}})
    assets = {x["key"]: x for x in c.get("/api/assets").json()["assets"]}
    assert meta(assets["lib:a:root"]) == want
    assert meta(assets["lib:b:root"]) == {**want, "author": "Bo", "licence": ""}
    # Changing an asset leaves its emptied fields empty.
    c.patch("/api/workflows/a/groups/root", json={"asset": {"description": "x"}})
    a = c.get("/api/workflows/a").json()["groups"]["root"]["asset"]
    assert a["author"] == "" and a["description"] == "x"

    # An agent (an asset when made), a dashboard and a widget, marked as the editor does and by
    # the node.
    agent = make_agent(c)
    assert meta(agent) == want
    c.patch(f"/api/agents/{agent['id']}", json={"asset": False})
    marked = c.patch(f"/api/agents/{agent['id']}", json={"asset": True}).json()
    assert meta(marked) == want
    board = c.post("/api/dashboards", json={"name": "Board", "asset": True}).json()
    assert meta(board) == want
    widget = c.post("/api/layouts", json={"name": "W"}).json()
    one = c.patch(f"/api/layouts/{widget['id']}", json={"asset": {"licence": "MIT"}}).json()
    assert meta(one) == {**want, "licence": "MIT"}
    c.patch(f"/api/agents/{agent['id']}", json={"asset": False})
    mark = grp(
        [node("n", "assets.mark", values={"asset": agent["key"]}), OUT],
        [link("n", "key", "out", "k")],
        outputs=[sock("k", "string", "K")],
    )
    done = run(c, doc("m", {"root": mark}))
    assert done["outputs"].get("k") == agent["key"], done
    assert meta(c.get(f"/api/agents/{agent['id']}").json()) == want

    # Prompts and skills are always assets: new ones get them, and keep a copyright.
    prompt = c.post("/api/prompts", json={"name": "P"}).json()
    skill = c.post("/api/skills", json={"name": "S"}).json()
    assert meta(prompt) == want and meta(skill) == want
    pid = prompt["key"].removeprefix("prompt:")
    changed = c.patch(f"/api/prompts/{pid}", json={"copyright": "Mine"}).json()
    assert changed["copyright"] == "Mine"
    sid = skill["key"].removeprefix("skill:")
    changed = c.patch(f"/api/skills/{sid}", json={"copyright": "Mine"}).json()
    assert changed["copyright"] == "Mine"

    # Set in Preferences while the engine runs, it's used at once.
    c.put("/api/environment/JIG_ASSET_AUTHOR", json={"value": "Cy"})
    assert c.post("/api/prompts", json={"name": "Q"}).json()["author"] == "Cy"
