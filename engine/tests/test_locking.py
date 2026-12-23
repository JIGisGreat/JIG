"""Locked workflows (docs/graph/model.md#locked-workflows)."""

from __future__ import annotations

from helpers import link, node, sock, state
from test_import_export import client, doc, run

HEADERS = {"x-jig-client": "tab-1"}


def test_a_locked_workflow_refuses_changes_until_the_user_unlocks_it(tmp_path):
    c = client(tmp_path)
    assert c.put("/api/workflows/w", json=doc("w", "Mine")).status_code == 200
    assert "locked" not in c.get("/api/workflows/w").json()  # saved only when true

    locked = c.post("/api/workflows/w/lock").json()
    assert locked == {"ok": True, "changed": True, "revision": locked["revision"]}
    assert c.get("/api/workflows/w").json()["locked"] is True
    assert c.get("/api/workflows").json()[0]["locked"] is True

    # Saving over it, renaming, marking as an asset and deleting are all refused.
    r = c.put("/api/workflows/w", json=doc("w", "Changed"))
    assert r.status_code == 423 and "locked" in r.json()["detail"]
    assert c.patch("/api/workflows/w/groups/root", json={"name": "X"}).status_code == 423
    assert c.patch("/api/workflows/w/groups/root", json={"asset": {}}).status_code == 423
    assert c.delete("/api/workflows/w").status_code == 423
    assert c.get("/api/workflows/w").json()["name"] == "Mine"

    # It still runs.
    assert run(c, doc("w", "Mine", locked=True))["status"] == "succeeded"

    # Unlocking needs the editor: its client header and the user's confirmation.
    assert c.post("/api/workflows/w/unlock", json={"confirm": True}).status_code == 400
    assert c.post("/api/workflows/w/unlock", json={}, headers=HEADERS).status_code == 400
    r = c.post("/api/workflows/w/unlock", json={"confirm": True}, headers=HEADERS)
    assert r.json() == {"ok": True, "changed": True, "revision": r.json()["revision"]}
    assert c.put("/api/workflows/w", json=doc("w", "Changed")).status_code == 200


def test_saving_a_document_marked_locked_locks_it(tmp_path):
    c = client(tmp_path)
    assert c.put("/api/workflows/w", json=doc("w", locked=True)).status_code == 200
    assert c.put("/api/workflows/w", json=doc("w")).status_code == 423


def test_the_lock_node_locks_and_nothing_can_unlock(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/target", json=doc("target", "Target"))
    locker = doc(
        "locker",
        "Locker",
        [node("n", "workflows.lock", values={"workflow": "target"})],
        [link("n", "changed", "out", "r")],
        [sock("r", "bool", "R")],
    )
    assert run(c, locker)["outputs"] == {"r": True}
    assert c.get("/api/workflows/target").json()["locked"] is True
    assert run(c, locker)["outputs"] == {"r": False}  # already locked
    # It outputs the workflow it locked, to link to the next step (B35).
    named = doc(
        "named",
        "Named",
        [node("n", "workflows.lock", values={"workflow": "target"})],
        [link("n", "workflow", "out", "r")],
        [sock("r", "string", "R")],
    )
    assert run(c, named)["outputs"] == {"r": "target"}

    # Nodes can't change it either.
    deleter = doc(
        "deleter",
        "Deleter",
        [node("n", "workflows.delete", values={"workflow": "target"})],
        [link("n", "workflow", "out", "r")],
        [sock("r", "string", "R")],
    )
    assert "locked" in run(c, deleter)["outputs"]["error"]

    # There's no unlock node, and no unlock operation for nodes to call.
    nodes = c.get("/api/nodes").json()["nodes"]
    assert not any("unlock" in n["id"] for n in nodes)
    assert not hasattr(state(c).ops, "unlock_workflow")
