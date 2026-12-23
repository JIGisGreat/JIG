"""What JIG ships as its defaults (docs/library/sharing/defaults.md): the content itself, ready for
a public install, and the shipped workspaces seeded as workspace assets
(docs/editors/window/workspaces.md#adding-a-workspace)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from helpers import state
from test_import_export import client

REAL = Path(__file__).parents[1] / "jig" / "defaults"
# The only addresses the defaults may link to: examples and JIG's own website (JIG Help's prompt
# names its docs), never a real person's or tester's site.
EXAMPLE_HOSTS = {"example.org", "example.com", "mywebsite.com", "docs.jigisgreat.ca"}
WORKSPACES = "7a1e0c55-2b6d-4f0e-9c4a-5e0b5e0b5e0b"


@pytest.fixture(name="real")
def real_defaults(monkeypatch):
    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", REAL)
    return REAL


def _texts() -> list[tuple[str, str]]:
    return [
        (p.name, p.read_text()) for p in sorted(REAL.rglob("*")) if p.suffix in (".json", ".md")
    ]


def test_no_testers_tooling_ships():
    """The v0.1 testers' feedback tooling, their docs site and the developer's own model and
    licence are gone, and nothing links anywhere but an example's address."""
    for name, text in _texts():
        for word in ("gemma4", "CC-BY-SA", "©", "Feedback Setup"):
            assert word not in text, (name, word)
        for host in re.findall(r"https?://([\w.-]+)", text):
            assert host in EXAMPLE_HOSTS, (name, host)
    paths = [c["path"] for c in json.loads((REAL / "catalogues.json").read_text())["catalogues"]]
    assert "Testing" not in paths
    gone = ("feedback-setup", "user-feedback", "default-feedback", "default-user-feedback")
    for did in (*gone, "default-clone-jig-repo", "default-set-git-variables"):
        assert not list(REAL.rglob(f"{did}.*")), did


def test_every_shipped_asset_is_jigs_under_cc0(tmp_path, real):
    """Share Assets asks for no author or licence on JIG's own (built-in themes aren't shared)."""
    c = client(tmp_path)
    assets = [a for a in c.get("/api/assets").json()["assets"] if not a.get("built_in")]
    assert len(assets) > 30
    for a in assets:
        if a["type"] in ("theme", "font"):
            continue
        assert (a.get("author"), a.get("licence")) == ("JIG", "CC0-1.0"), a["key"]


def test_shipped_workflows_are_marked_so_pickers_can_group_them(tmp_path, real):
    from test_automations import doubler, save

    c = client(tmp_path)
    mine = save(c, "mine", "Mine", doubler())
    flows = {a["key"]: a for a in c.get("/api/assets").json()["assets"] if a["type"] == "workflow"}
    assert flows["lib:default-name-chat:root"]["shipped"] is True
    assert "shipped" not in flows[mine]


def test_the_files_folder_is_made_on_first_start_and_the_files_workspace_opens_it(tmp_path, real):
    c = client(tmp_path)
    assert state(c).ops.paths.files.is_dir()
    files = c.get("/api/workspaces/ws-files").json()
    assert files["root"]["a"]["spaces"]["files"]["path"] is None


def test_shipped_workspaces_save_no_catalogue(real):
    """A workspace opened on a catalogue would file new things in it (a theme in AI)."""
    for path in (REAL / "workspaces").glob("*.json"):
        text = path.read_text()
        doc = json.loads(text)
        assert doc["catalogue"] == WORKSPACES, path.name
        ids = [c["id"] for c in json.loads((REAL / "catalogues.json").read_text())["catalogues"]]
        for cid in ids:
            if cid != WORKSPACES:
                assert cid not in text, (path.name, cid)


def test_jigs_own_automations_run_nightly_in_the_systems_zone_off_the_calendar(tmp_path, real):
    c = client(tmp_path)
    autos = c.get("/api/automations").json()["automations"]
    assert {a["id"] for a in autos} == {"clear-old-branches", "clear-temporary-chats"}
    for a in autos:
        assert "every hour" not in a["description"]
        assert all(t.get("timezone", "") == "" for t in a["triggers"])
    week = c.get("/api/agenda", params={"start": "2030-01-01", "end": "2030-01-07"}).json()
    assert not [i for i in week["items"] if i["kind"] == "automation"]


def test_summarize_with_no_model_uses_the_default_chat_model(tmp_path, monkeypatch, real):
    """The Assistant's Summarize tool and Summarize Text's own runs work on any install."""
    from test_agents import Model, say
    from test_agents import client as agents_client
    from test_assets import run

    model = Model(monkeypatch, say("Short."))
    with agents_client(tmp_path) as c:
        c.put("/api/models/defaults/chat", json={"model": "ollama:tiny"})
        summarize = c.get("/api/workflows/default-summarize").json()
        inputs = summarize["groups"]["root"]["interface"]["inputs"]
        assert inputs[0]["id"] == "model" and not inputs[0]["default"]
        inputs[1]["default"] = "A long text."
        done = run(c, summarize)
        assert done["status"] == "succeeded", done
        assert done["outputs"]["summary"] == "Short."
    assert model.requests[0]["model"] == "tiny"


def test_every_shipped_agents_tools_can_be_used(tmp_path, real):
    """A shipped tool that a model can't be given (an input it can't fill, left unset) is left
    out of the agent's tools: none may be."""
    c = client(tmp_path)
    agents = [a["id"] for a in c.get("/api/agents").json()["agents"]]
    assert "assistant" in agents
    for aid in agents:
        entries = c.get(f"/api/agents/{aid}").json()["values"].get("agent_tools") or []
        tools = c.post("/api/tools", json={"tools": entries}).json()["tools"]
        assert all(t["available"] for t in tools), [
            (aid, t["label"], t.get("why")) for t in tools if not t["available"]
        ]


def test_the_assistants_summarize_tool_uses_the_default_chat_model(tmp_path, monkeypatch, real):
    from test_agents import Model, call, say, send, wait_run
    from test_agents import client as agents_client

    asked = call("summarize_text", text="A long text.")
    model = Model(monkeypatch, asked, say("Short."), say("Done."))
    with agents_client(tmp_path) as c:
        c.put("/api/models/defaults/chat", json={"model": "ollama:small"})
        chat = c.post("/api/chats", json={"agent": "agent:assistant"}).json()
        wait_run(c, send(c, chat["id"], "Summarize this")["run"])
    assert "summarize_text" in model.tools(0)
    assert [r["model"] for r in model.requests[:3]] == ["small", "small", "small"]
    assert "A long text." in model.requests[1]["messages"][-1]["content"]
