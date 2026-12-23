"""The shipped Building Workflows skill (docs/ai/skills/features.md#the-building-workflows-skill):
the tools it lends, its examples checked, saved and run as written, and a model making a workflow
through it from a chat."""

from __future__ import annotations

import json
import re
from pathlib import Path

from helpers import state
from test_agents import Model, call, make_agent, replied, say, send, wait_run
from test_database import app_client
from test_import_export import run

from jig import sharing

DEFAULTS = Path(sharing.__file__).parents[1] / "defaults"
SKILL = DEFAULTS / "skills" / "building-workflows" / "SKILL.md"
LENT = [
    "workflows.list",
    "workflows.get",
    "workflows.find_node_types",
    "workflows.describe_node_type",
    "workflows.check",
    "workflows.save",
    "docs.search",
    "docs.read",
]


def examples() -> list[dict]:
    return [json.loads(e) for e in re.findall(r"```json\n(.*?)\n```", SKILL.read_text(), re.S)]


def test_the_skill_lends_the_building_nodes_and_its_examples_run(tmp_path, monkeypatch):
    """Loading it lends the Workflows nodes an agent builds with and the docs; every example is
    checked OK and saved; those that need no model run to what they say; the Assistant has it."""
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", DEFAULTS)
    greeting, summary, each = examples()
    with app_client(tmp_path) as c:
        skill = c.get("/api/skills/building-workflows").json()
        assert [t["ref"] for t in skill["tools"]] == LENT
        assert skill["tools"][-1]["set"] == {"subsections": False}
        assistant = c.get("/api/agents/assistant").json()
        assert "skill:building-workflows" in [s["ref"] for s in assistant["values"]["agent_skills"]]

        ops = state(c).ops
        saved = {}
        for d in (greeting, summary, each):
            assert ops.check_workflow(d) == {"ok": True, "problems": []}, d["name"]
            done = ops.write_workflow(d)
            assert done["saved"] and not done["warnings"], done
            saved[d["name"]] = c.get(f"/api/workflows/{done['workflow']}").json()
        assert run(c, saved["Greeting"])["outputs"] == {"so_1": "Hello Ada!"}
        assert run(c, saved["Shout Each"])["outputs"] == {"so_1": ["ADA", "TIM"]}


def test_a_model_makes_a_workflow_through_the_skill(tmp_path, monkeypatch):
    """A scripted turn loads the skill, looks up a node type, checks a document with a mistake,
    mends it and saves it, so the workflow is there for the user."""
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", DEFAULTS)
    doc = examples()[0]
    wrong = json.loads(json.dumps(doc))
    wrong["groups"]["main"]["nodes"][1]["type"] = "text.formatt"
    model = Model(
        monkeypatch,
        call("load_skill", name="Building Workflows"),
        call("find_node_types", query="format text"),
        call("check_workflow", document=wrong),
        call("check_workflow", document=doc),
        call("save_workflow", document=doc),
        say("Saved Greeting."),
    )
    with app_client(tmp_path) as c:
        agent = make_agent(
            c, [], agent_skills=[{"kind": "skill", "ref": "skill:building-workflows"}]
        )
        c.patch(f"/api/agents/{agent['id']}", json={"tool_approval": "never"})
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run_id = send(c, chat["id"], "Make me a workflow that greets a name.")["run"]
        wait_run(c, run_id)
        assert replied(c, chat["id"], run_id)["messages_list"][-1]["content"] == "Saved Greeting."
        assert "Greeting" in [w["name"] for w in c.get("/api/workflows").json()]
    tools = set(model.tools(1))
    assert {"find_node_types", "describe_node_type", "check_workflow", "save_workflow"} <= tools
    assert {"list_workflows", "get_workflow", "search_docs", "read_doc"} <= tools
    found = json.dumps(model.requests[2]["messages"][-1])
    assert "text.format" in found
    checked = json.dumps(model.requests[3]["messages"][-1])
    assert "Did you mean text.format" in checked
