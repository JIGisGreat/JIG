"""Descriptions drafted by a model (docs/library/assets.md#drafting-a-description): an asset as
text, Get Asset Content, and the Describe Asset default run over it."""

from __future__ import annotations

import json
from pathlib import Path

from helpers import OUT, link, node, sock
from test_agents import Model, client, say
from test_assets import ADD_TEN, doc, grp, run, save

DESCRIBER = (
    Path(__file__).parents[1] / "jig" / "defaults" / "workflows" / "default-describe-asset.json"
)


def content(c, key: str, draft: dict | None = None) -> dict:
    from helpers import state

    return state(c).ops.asset_content(key, draft)


def test_a_workflow_reads_as_its_sockets_nodes_and_links(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("add", {"root": ADD_TEN}, "Add Ten"))
        got = content(c, "lib:add:root")
        assert (got["kind"], got["name"], got["description"]) == ("workflow", "Add Ten", "Adds ten")
        text = got["content"]
        assert "Inputs:\n- X (float)" in text and "Outputs:\n- Y (float)" in text
        assert "- Math" in text and "Group Input.x → Math.a" in text

        # The editor's unsaved document is read in place of the saved one.
        draft = json.loads(
            json.dumps(doc("add", {"root": {**ADD_TEN, "name": "Add Eleven"}}, "Add Eleven"))
        )
        draft["groups"]["root"]["nodes"][1]["ui"] = {"label": "Plus"}
        got = content(c, "lib:add:root", draft)
        assert got["name"] == "Add Eleven" and "Plus (Math)" in got["content"]


def test_other_kinds_read_as_their_text(tmp_path, monkeypatch):
    from jig import sharing

    # The default behaviour, for the agent.
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", DESCRIBER.parents[1])
    with client(tmp_path) as c:
        skill = c.post(
            "/api/skills", json={"name": "Tidy", "instructions": "Sort the desk."}
        ).json()
        got = content(c, skill["key"])
        assert got["kind"] == "skill" and "Sort the desk." in got["content"]
        assert (
            "Sort the drawers."
            in content(c, skill["key"], {"instructions": "Sort the drawers."})["content"]
        )

        prompt = c.post(
            "/api/prompts", json={"name": "Greet", "template": "Say hi to {who}."}
        ).json()
        got = content(c, prompt["key"])
        assert got["kind"] == "prompt" and "Say hi to {who}." in got["content"]

        agent = c.post(
            "/api/agents", json={"name": "Clerk", "values": {"agent_system": "File things."}}
        ).json()
        got = content(c, agent["key"], {"name": "Filing Clerk"})
        assert got["name"] == "Filing Clerk" and "File things." in got["content"]

        # A theme's draft is set over it and checked, as Update Theme's changes are.
        theme = c.post("/api/themes", json={"name": "Harbour", "palettes": {"primary": "teal"}})
        key = theme.json()["key"]
        got = content(c, key, {"dark": {"bg-base": "slate-950"}})
        assert "primary: teal" in got["content"] and "bg-base: slate-950" in got["content"]
        for wrong in ({"dark": {"bg-nope": "slate-950"}}, {"palettes": {"primary": "tartan"}}):
            res = c.post("/api/assets/describe", json={"key": key, "draft": wrong})
            assert res.status_code == 400, res.text
        assert c.post("/api/assets/describe", json={"key": "image:nope"}).status_code == 400
        bad = {"key": agent["key"], "draft": {"name": ["not", "a", "name"]}}
        assert c.post("/api/assets/describe", json=bad).status_code == 400


def test_describe_asset_drafts_a_description_unsaved(tmp_path, monkeypatch):
    model = Model(monkeypatch, say('"Adds ten to a number and returns it."\n'))
    with client(tmp_path) as c:
        save(c, doc("add", {"root": ADD_TEN}, "Add Ten"))
        # Missing until Restore Defaults adds it.
        r = c.post("/api/assets/describe", json={"key": "lib:add:root"})
        assert r.status_code == 404 and "Describe Asset" in r.json()["detail"]

        save(c, json.loads(DESCRIBER.read_text()))
        c.put("/api/models/defaults/chat", json={"model": "ollama:tiny"})
        r = c.post("/api/assets/describe", json={"key": "lib:add:root"})
        assert r.status_code == 200, r.text
        assert r.json()["description"] == "Adds ten to a number and returns it."
        # Nothing saved.
        assert (
            c.get("/api/workflows/add").json()["groups"]["root"]["asset"]["description"]
            == "Adds ten"
        )
    (asked,) = model.requests
    assert asked["model"] == "tiny"
    sent = asked["messages"][-1]["content"]
    assert "named “Add Ten”" in sent and "Adds ten" in sent and "Group Input.x → Math.a" in sent


def test_get_asset_content_node(tmp_path):
    with client(tmp_path) as c:
        save(c, doc("add", {"root": ADD_TEN}, "Add Ten"))
        reader = grp(
            [node("g", "assets.get_content", values={"asset": "lib:add:root"}), OUT],
            [link("g", "content", "out", "text"), link("g", "kind", "out", "kind")],
            outputs=[sock("text", "string", "Text"), sock("kind", "string", "Kind")],
        )
        done = run(c, doc("r", {"root": reader}))
        assert done["status"] == "succeeded", done
        assert done["outputs"]["kind"] == "workflow"
        assert "Outputs:\n- Y (float)" in done["outputs"]["text"]
