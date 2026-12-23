"""Skills as helpers: a loaded skill lends its tools, nodes or workflows, for the rest of the turn
(docs/ai/skills/how-skills-work.md#skills-as-helpers)."""

from __future__ import annotations

import json

from helpers import state
from test_agents import Model, call, client, run_agent, say

from jig import agents


def make_skill(c, tools: list) -> dict:
    made = c.post(
        "/api/skills",
        json={"name": "Measure", "description": "Measure text", "instructions": "Count it."},
    ).json()
    res = c.patch(f"/api/skills/{made['key']}", json={"tools": tools})
    assert res.status_code == 200, res.text
    return res.json()


def test_a_loaded_skill_lends_its_tools_for_the_rest_of_the_turn(tmp_path, monkeypatch):
    model = Model(
        monkeypatch,
        call("load_skill", name="Measure"),
        call("string_length", string="purr"),
        say("4"),
    )
    with client(tmp_path) as c:
        skill = make_skill(c, [{"kind": "node", "ref": "text.length"}])
        out, events = run_agent(c, [], skills=[{"kind": "skill", "ref": skill["key"]}])
    # Not offered until the skill is loaded, then offered with its instructions.
    assert model.tools(0) == ["load_skill"]
    assert model.tools(1) == ["load_skill", "string_length"]
    loaded = model.requests[1]["messages"][-1]["content"]
    assert loaded.startswith("Count it.") and "string_length" in loaded
    assert json.loads(model.requests[2]["messages"][-1]["content"]) == {"Length": 4}
    assert out["reply"] == "4"
    (result, *_) = [e for e in events if e["type"] == "tool_result"]
    assert result["result"] == "Loaded Measure, with 1 tool"


def test_a_skills_tools_are_kept_briefly_in_its_skill_md(tmp_path):
    with client(tmp_path) as c:
        tools = [
            {"kind": "node", "ref": "text.length"},
            {"kind": "workflow", "ref": "lib:wf:root"},
            {"kind": "node", "ref": "file.save_text", "approval": "ask", "set": {"file": "a.txt"}},
            {"kind": "category", "ref": "Text"},
        ]
        skill = make_skill(c, tools)
        assert skill["tools"] == tools
        md = state(c).ops.skills.get(skill["key"]).path.read_text()
    # A plain node and workflow as one text each, as a SKILL.md made elsewhere names them.
    assert '  - "node:text.length"\n  - "lib:wf:root"\n' in md
    assert '  - {"kind": "node", "ref": "file.save_text", "set"' in md
    meta, _ = agents.parse_skill(md)
    assert meta["tools"][3] == {"kind": "category", "ref": "Text"}


def test_a_lent_tool_isnt_offered_twice_nor_always_allowed(tmp_path, monkeypatch):
    model = Model(
        monkeypatch,
        call("load_skill", name="Measure"),
        call("load_skill", name="Measure"),
        say("done"),
    )
    with client(tmp_path) as c:
        skill = make_skill(
            c, [{"kind": "node", "ref": "text.length"}, {"kind": "node", "ref": "no.such"}]
        )
        out, events = run_agent(
            c,
            [{"kind": "node", "ref": "text.length"}],
            skills=[{"kind": "skill", "ref": skill["key"]}],
        )
        # The agent's own String Length stays its own; the missing one is said, not offered.
        assert model.tools(1) == ["string_length", "load_skill"]
        assert model.tools(2) == ["string_length", "load_skill"]
        warned = [
            e for e in events if e["type"] == "node_log" and "no.such" in e.get("message", "")
        ]
        assert warned
        tool = agents.Tool("node:file.delete", "node", "file.delete", "Delete", lent_by="Measure")
        asked = agents.Approval("a", None, "n", "c", tool, {}, None, {"key": "k"}, {})
        assert asked.info()["can_always"] is False
