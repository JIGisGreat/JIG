"""Secrets (docs/library/sharing/exporting.md#secrets): what's typed on a node's secret inputs (a
Git token, Secret Headers, Run Command's Environment) isn't in a workflow's export or a shared
package, on a workflow's nodes, an agent's tool entries or a skill's; the export says what it left
out, and so does Inspect, to whoever imports it. A backup keeps them, and a link is a link."""

from __future__ import annotations

import json
import zipfile

from helpers import link, node, state
from test_agents import make_agent
from test_import_export import client, doc
from test_import_list import ok

SECRETS = ("ghp_TOKEN", "Bearer KEY", "hunter2", "sk-AGENT", "sk-SKILL")


def item(iid: str, name: str) -> dict:
    return {"id": iid, "name": name, "type": "string"}


def workflow() -> dict:
    push = node("push", "git.push", values={"token": "ghp_TOKEN", "folder": "repo"})
    push["ui"] = {"label": "Publish"}
    request = node(
        "req",
        "web.request",
        values={"url": "https://example.org", "h1": "Bearer KEY"},
        items={"secret_headers": [item("h1", "Authorization")]},
    )
    command = node(
        "cmd",
        "system.run_command",
        values={"command": "deploy", "v1": "hunter2"},
        items={"variables": [item("v1", "PASSWORD")]},
    )
    # Linked rather than typed: nothing to leave out.
    linked = node("pull", "git.pull", values={"folder": "repo"})
    get = node("env", "system.get_variable", values={"name": "TOKEN"})
    return doc(
        "main",
        "Deploy",
        nodes=[push, request, command, linked, get],
        links=[link("env", "value", "pull", "token")],
    )


SKILL = """---
id: helper
name: Pusher
description: Does things
tools:
  - {"kind": "node", "ref": "git.push", "set": {"token": "sk-SKILL", "folder": "x"}}
---
Push it.
"""


def setup(c, tmp_path) -> str:
    """The workflow, an agent and a skill with secrets typed; the agent's key."""
    ok(c.put("/api/workflows/main", json=workflow()))
    entry = {"kind": "node", "ref": "git.clone", "set": {"token": "sk-AGENT", "url": "u"}}
    agent = make_agent(c, [entry])
    folder = tmp_path / "data" / "skills" / "helper"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(SKILL)
    return f"agent:{agent['id']}"


def written(path) -> str:
    with zipfile.ZipFile(path) as z:
        return "".join(z.read(n).decode() for n in z.namelist())


def test_secrets_typed_on_nodes_are_left_out_and_listed(tmp_path):
    c = client(tmp_path)
    agent = setup(c, tmp_path)
    body = {"workflows": ["main"], "items": [agent, "skill:helper"], "path": "out.jig"}
    done = ok(c.post("/api/export", json=body))
    assert sorted(done["left_out"]) == [
        "“Deploy”: HTTP Request › Secret Headers › Authorization",
        "“Deploy”: Publish › Token",
        "“Deploy”: Run Command › Environment › PASSWORD",
        "“Helper”: Git Clone › Token",
        "“Pusher”: Git Push › Token",
    ]
    text = written(done["path"])
    assert not [s for s in SECRETS if s in text]
    # What isn't secret stays, the link and the skill's other settings too.
    assert '"folder": "repo"' in text or '"folder":"repo"' in text
    assert "Push it." in text and '"folder": "x"' in text
    # Whoever imports it is told what to type.
    seen = ok(c.post("/api/import/inspect", json={"path": done["path"]}))
    assert sorted(seen["left_out"]) == sorted(done["left_out"])
    # The saved workflow is as it was.
    nodes = state(c).ops.library.load("main").groups["root"].nodes
    assert next(n for n in nodes if n.id == "push").values["token"] == "ghp_TOKEN"


def test_a_shared_package_leaves_them_out_and_a_backup_keeps_them(tmp_path):
    c = client(tmp_path)
    setup(c, tmp_path)
    meta = {"description": "Deploys", "author": "Me", "licence": "MIT"}
    wf = workflow()
    wf["groups"]["root"]["asset"] = meta
    ok(c.put("/api/workflows/main", json=wf))
    share = {"kind": "share", "items": ["lib:main:root"], "path": "s.jig"}
    done = ok(c.post("/api/export", json=share))
    assert len(done["left_out"]) == 3
    assert "ghp_TOKEN" not in written(done["path"])
    backup = ok(c.post("/api/backup", json={"path": "b.jig"}))
    assert "left_out" not in backup
    assert all(s in written(backup["path"]) for s in SECRETS)


def test_a_package_without_secrets_says_nothing_and_a_manifest_is_cut(tmp_path):
    c = client(tmp_path)
    ok(c.put("/api/workflows/plain", json=doc("plain", "Plain")))
    done = ok(c.post("/api/export", json={"workflows": ["plain"], "path": "p.jig"}))
    assert "left_out" not in done
    assert ok(c.post("/api/import/inspect", json={"path": done["path"]}))["left_out"] == []
    # The manifest is the sender's: Inspect shows strings only, so many and so long.
    from jig import sharing

    told = {sharing.LEFT_OUT: ["x" * 1000, 5, *["y"] * 300]}
    shown = sharing.left_out(told)
    assert len(shown) == 200 and len(shown[0]) == 300 and 5 not in shown
    assert sharing.left_out({sharing.LEFT_OUT: "z"}) == [] == sharing.left_out({})
    assert json.loads(json.dumps(shown)) == shown
