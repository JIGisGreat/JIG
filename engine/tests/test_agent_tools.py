"""Nodes, workflows and agents as an agent's tools, and the calls a model makes to them
(docs/ai/tools/nodes-as-tools.md)."""

from __future__ import annotations

import json

from helpers import IN, OUT, link, node, sock
from test_agents import (
    Model,
    behaviour,
    call,
    client,
    make_agent,
    own_output,
    run_agent,
    save,
    say,
    wait_run,
)

from jig import agents


def test_a_node_tool_runs_as_a_workflow_of_one_node_inside_the_run(tmp_path, monkeypatch):
    model = Model(monkeypatch, call("math", operation="multiply", value=6, value_2=7), say("42"))
    with client(tmp_path) as c:
        out, events = run_agent(c, [{"kind": "node", "ref": "math.math"}])
        assert out["reply"] == "42"
        # The model saw the tool's schema, with its two Value inputs named apart.
        schema = model.requests[0]["tools"][0]["function"]
        assert schema["name"] == "math"
        assert set(schema["parameters"]["properties"]) == {"operation", "value", "value_2", "clamp"}
        assert "multiply" in schema["parameters"]["properties"]["operation"]["enum"]
        # Its result went back to the model, and the history has the call and the result.
        tool_msg = model.requests[1]["messages"][-1]
        assert tool_msg["role"] == "tool" and json.loads(tool_msg["content"]) == {"Value": 42.0}
        assert [m["role"] for m in out["h"]] == ["user", "assistant", "tool", "assistant"]
        assert out["calls"][0]["tool"] == "math" and out["calls"][0]["ok"] is True
        # The tool's node ran inside the run, under the agent node.
        started = [e["node"] for e in events if e["type"] == "node_started"]
        assert "agent/call1/node" in started
        kinds = [e["type"] for e in events if e.get("node") == "agent"]
        assert "tool_call" in kinds and "tool_result" in kinds
        activity = c.get(f"/api/runs/{events[0]['run']}/activity").json()
        nested = next(r for r in activity["nodes"] if r["node"] == "agent/call1/node")
        assert nested["type"] == "math.math" and nested["outputs"] == {"result": 42.0}


def test_json_a_model_writes_as_text_is_read_for_a_json_input(tmp_path, monkeypatch):
    """Models often write an object or a list as JSON text (Headers, Arguments): it's read as
    one, and text that isn't JSON is left as text."""
    Model(
        monkeypatch,
        call("list_length", format="list", list='["a", "b", "c"]'),
        say("3"),
    )
    with client(tmp_path) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "data.list_length"}])
        assert out["calls"][0]["ok"] is True
        assert json.loads(out["h"][2]["content"]) == {"Length": 3}
    p = agents.Param(name="headers", socket="headers", type="json")
    assert agents.argument(p, '{"Accept": "text/html"}') == {"Accept": "text/html"}
    assert agents.argument(p, "[not json") == "[not json"
    assert agents.argument(agents.Param(name="t", socket="t", type="string"), "[1]") == "[1]"


def test_an_update_tool_without_changes_is_told_it_did_nothing(tmp_path, monkeypatch):
    """With no field picked, an Update tool's Changes is an object it requires: a call that
    leaves it out changed nothing, so it's refused rather than said to be done."""
    model = Model(monkeypatch, call("update_layout", layout="layout:x"), say("Done"))
    with client(tmp_path) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "layouts.update"}])
        schema = model.requests[0]["tools"][0]["function"]["parameters"]
        assert schema["properties"]["changes"]["type"] == "object"
        assert "changes" in schema["required"]
        assert out["calls"][0]["ok"] is False
        assert (
            "needs 'changes', so nothing was done" in model.requests[1]["messages"][-1]["content"]
        )


def test_set_inputs_are_hidden_and_secret_ones_must_be_set(tmp_path, monkeypatch):
    model = Model(monkeypatch, call("save_text", text="hello"), say("Saved"))
    with client(tmp_path) as c:
        tools = [
            {
                "kind": "node",
                "ref": "file.save_text",
                "set": {"folder": "notes", "file": "a.txt"},
                "approval": "never",
            }
        ]
        out, _ = run_agent(c, tools)
        assert out["reply"] == "Saved"
        params = model.requests[0]["tools"][0]["function"]["parameters"]["properties"]
        assert set(params) == {"text", "if_exists", "delimiter", "padding", "separator", "encoding"}
        assert (tmp_path / "files" / "notes" / "a.txt").read_text() == "hello"

        info = c.post(
            "/api/tools", json={"tools": [{"kind": "node", "ref": "system.set_variable"}]}
        )
        found = info.json()["tools"][0]
        assert found["available"] is False and "secret" in found["why"]
        assert found["why_said"]["id"] == "its input “{name}” is secret, so it has to be set"
        info = c.post("/api/tools", json={"tools": [{"kind": "node", "ref": "text.join"}]}).json()
        assert info["tools"][0]["available"] is False


def test_a_file_tool_s_file_is_the_model_s_to_give_unless_set(tmp_path):
    """Load File's and Save Text's File, empty by default since workflow version 17, isn't given
    the old default in a node tool: one the user didn't set is a parameter the model fills, so
    nothing is left at a default (docs/graph/model.md#versions-and-migration)."""
    with client(tmp_path) as c:
        tools = [{"kind": "node", "ref": "file.load"}, {"kind": "node", "ref": "file.save_text"}]
        set_one = [{"kind": "node", "ref": "file.load", "set": {"file": "a.txt"}}]
        for given, has_file in ((tools, True), (set_one, False)):
            for t in c.post("/api/tools", json={"tools": given}).json()["tools"]:
                assert ("file" in t["parameters"]["properties"]) is has_file, t["name"]
                assert "file" not in t["parameters"]["required"]


def test_a_tool_that_cant_be_used_is_said_and_the_agent_answers_without_it(tmp_path, monkeypatch):
    """A missing workflow's tool isn't sent, as before, but a warning names it (cf61)."""
    model = Model(monkeypatch, say("Done"))
    with client(tmp_path) as c:
        tools = [{"kind": "workflow", "ref": "lib:default-remember:root"}]
        out, events = run_agent(c, tools)
        assert out["reply"] == "Done" and "tools" not in model.requests[0]
        said = [e["message"] for e in events if e["type"] == "node_log"]
        assert said == [
            "“default-remember” can't be used as a tool: the workflow it runs is missing"
        ]


def test_categories_and_catalogues_bring_in_tools_once(tmp_path):
    with client(tmp_path) as c:
        found = c.post(
            "/api/tools",
            json={
                "tools": [
                    {"kind": "category", "ref": "Math", "approval": "never"},
                    {"kind": "node", "ref": "math.math", "approval": "ask"},
                ]
            },
        ).json()["tools"]
        keys = [t["key"] for t in found]
        assert keys.count("node:math.math") == 1
        # The node's own entry wins over the category's.
        assert next(t for t in found if t["key"] == "node:math.math")["approval"] == "ask"
        assert len(found) > 3 and all(t["available"] for t in found)
        assert len({t["name"] for t in found}) == len(found)

        # A catalogue brings in its workflow assets.
        cat = c.post("/api/catalogues", json={"path": "Tools/Text"}).json()["catalogue"]
        doc = {
            "id": "upper",
            "name": "Shout",
            "root": "root",
            "groups": {
                "root": {
                    "name": "Shout",
                    "asset": {"catalogue": cat["id"], "description": "Make text loud"},
                    "interface": {
                        "inputs": [sock("t", "string", "Text")],
                        "outputs": [sock("r", "string", "Loud")],
                    },
                    "nodes": [IN, node("u", "text.case", values={"case": "upper"}), OUT],
                    "links": [link("in", "t", "u", "string"), link("u", "string", "out", "r")],
                }
            },
        }
        save(c, doc)
        parent = c.post("/api/catalogues", json={"path": "Tools"}).json()["catalogue"]
        found = c.post(
            "/api/tools", json={"tools": [{"kind": "catalogue", "ref": parent["id"]}]}
        ).json()["tools"]
        assert [(t["label"], t["description"]) for t in found] == [("Shout", "Make text loud")]
        assert list(found[0]["parameters"]["properties"]) == ["text"]
        alone = c.post(
            "/api/tools",
            json={"tools": [{"kind": "catalogue", "ref": parent["id"], "children": False}]},
        ).json()["tools"]
        assert alone == []


def test_a_workflow_tool_and_an_agent_tool(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        save(
            c,
            {
                "id": "upper",
                "name": "Shout",
                "root": "root",
                "groups": {
                    "root": {
                        "name": "Shout",
                        "asset": {"description": "Make text loud"},
                        "interface": {
                            "inputs": [sock("t", "string", "Text")],
                            "outputs": [sock("r", "string", "Loud")],
                        },
                        "nodes": [IN, node("u", "text.case", values={"case": "upper"}), OUT],
                        "links": [link("in", "t", "u", "string"), link("u", "string", "out", "r")],
                    }
                },
            },
        )
        helper = make_agent(c)
        model = Model(
            monkeypatch,
            call("shout", text="hi"),
            call("helper", message="What's 2 + 2?"),
            say("Four"),  # the helper's answer, inside the call
            say("HI, and four"),
        )
        out, events = run_agent(
            c,
            [
                {"kind": "workflow", "ref": "lib:upper:root"},
                {"kind": "agent", "ref": helper["key"]},
            ],
        )
        assert out.get("reply") == "HI, and four", [e for e in events if "error" in e["type"]]
        assert json.loads(model.requests[1]["messages"][-1]["content"]) == {"Loud": "HI"}
        assert json.loads(model.requests[3]["messages"][-1]["content"]) == {"reply": "Four"}
        # The helper got the message on its own, with its own settings.
        assert model.requests[2]["model"] == "tiny"
        assert model.requests[2]["messages"][-1] == {"role": "user", "content": "What's 2 + 2?"}
        nested = {e["node"] for e in events if e["type"] == "node_started"}
        assert "agent/call2/agent" in nested


def test_a_behaviour_s_own_outputs_are_sockets_and_tool_results(tmp_path, monkeypatch):
    model = Model(
        monkeypatch, say("Hello there"), call("helper", message="Hi"), say("Hey"), say("Ok")
    )
    with client(tmp_path) as c:
        save(c, own_output(behaviour()))
        # Placed as a group, its own output is a socket like the reply.
        caller = {
            "id": "caller",
            "name": "Caller",
            "root": "root",
            "groups": {
                "root": {
                    "name": "Caller",
                    "interface": {"inputs": [], "outputs": [sock("r", "string")]},
                    "nodes": [
                        node(
                            "g",
                            "core.group",
                            group="lib:agentwf:root",
                            values={"agent_message": "Hi", "agent_model": "tiny"},
                        ),
                        OUT,
                    ],
                    "links": [link("g", "loud", "out", "r")],
                },
                "lib:agentwf:root": {
                    "name": "Behaviour",
                    "link": {"workflow": "agentwf", "group": "root"},
                },
            },
        }
        body = c.post("/api/run", json={"workflow": caller}).json()
        assert body["ok"], body
        events = wait_run(c, body["run"])
        assert next(e for e in events if e["type"] == "result")["outputs"] == {"r": "HELLO THERE"}

        # As another agent's tool, it gives them by name beside its reply.
        res = c.post(
            "/api/agents",
            json={
                "name": "Helper",
                "behaviour": "lib:agentwf:root",
                "values": {"agent_model": "tiny"},
            },
        )
        helper = res.json()
        out, _ = run_agent(c, [{"kind": "agent", "ref": helper["key"]}])
        assert out.get("reply") == "Ok"
    assert json.loads(model.requests[3]["messages"][-1]["content"]) == {
        "Loud": "HEY",
        "reply": "Hey",
    }


def test_a_tool_that_fails_or_does_not_exist_is_told_to_the_model(tmp_path, monkeypatch):
    model = Model(
        monkeypatch,
        call("nope"),
        call("load_file", file="does-not-exist.txt"),
        say("Sorry"),
    )
    with client(tmp_path) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "file.load"}])
        assert out["reply"] == "Sorry"
        assert "There's no tool called 'nope'" in model.requests[1]["messages"][-1]["content"]
        assert "The tool failed" in model.requests[2]["messages"][-1]["content"]
        assert [x["ok"] for x in out["calls"]] == [False, False]


def test_max_steps_makes_it_answer(tmp_path, monkeypatch):
    model = Model(
        monkeypatch,
        call("math", operation="add", value=1, value_2=1),
        call("math", operation="add", value=1, value_2=1),
        say("Done"),
    )
    with client(tmp_path) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "math.math"}], max_steps=2)
        assert out["reply"] == "Done"
        # The last request has no tools, so it has to answer.
        assert model.tools(2) == []
        assert len(model.requests) == 3


def test_inputs_a_node_gives_a_default_can_be_left_out(tmp_path, monkeypatch):
    # 0eb3: Create Task's Parent was required, so a model had to give one and gave "none".
    model = Model(monkeypatch, call("create_task", title="Buy milk", parent=None), say("Added"))
    with client(tmp_path) as c:
        info = c.post(
            "/api/tools",
            json={"tools": [{"kind": "node", "ref": r} for r in ("tasks.create", "tasks.get")]},
        ).json()
        create, get = (t["parameters"] for t in info["tools"])
        assert create["required"] == [] and "parent" in create["properties"]
        assert get["required"] == ["id"]  # no default of its own: it has to be given
        out, _ = run_agent(c, [{"kind": "node", "ref": "tasks.create", "approval": "never"}])
        assert out["calls"][0]["ok"] is True, out["calls"]
        lists = c.get("/api/tasks").json()["lists"]
        (task,) = [t for lst in lists for t in lst["tasks"] if t["title"] == "Buy milk"]
        assert task["parent"] is None
    assert '"Buy milk"' in model.requests[1]["messages"][-1]["content"]


def test_an_argument_a_tool_doesn_t_take_fails_the_call(tmp_path, monkeypatch):
    # N1: a model gave Create Automation `trigger` for `triggers`, which was dropped, so it made
    # an automation that never runs and was told it had worked.
    model = Model(
        monkeypatch,
        call("create_task", title="Buy milk", due_date="2026-10-20", priorty="high", folder=[]),
        say("Oops"),
    )
    with client(tmp_path) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "tasks.create", "approval": "never"}])
        (made,) = out["calls"]
        assert made["ok"] is False
        assert "has no 'due_date', 'priorty'," in made["error"] and "title" in made["error"]
        assert "Did you mean 'priority' for 'priorty'?" in made["error"]  # but not for due_date
        assert "for 'due_date'" not in made["error"] and "folder" not in made["error"]  # empty
        assert c.get("/api/tasks").json()["lists"][0]["tasks"] == []
    assert "nothing was done" in model.requests[1]["messages"][-1]["content"]


def test_an_argument_one_s_off_an_input_is_read_as_it(tmp_path, monkeypatch):
    # N1: gemma4 wrote Create Automation's `trigger` for `triggers` even after being told.
    Model(monkeypatch, call("create_task", title="Buy milk", tag="errands"), say("Done"))
    with client(tmp_path) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "tasks.create", "approval": "never"}])
        assert out["calls"][0]["ok"] is True
        assert c.get("/api/tasks").json()["lists"][0]["tasks"][0]["tags"] == ["errands"]


def test_a_field_picked_on_a_node_tool_is_a_described_required_parameter():
    from jig import default_registry
    from jig.agents import ToolEntry, node_tool

    reg = default_registry()
    picked = {"fields": [{"id": "status", "name": "Status", "type": "string"}]}
    entry = ToolEntry.model_validate({"kind": "node", "ref": "tasks.update", "items": picked})
    schema = node_tool(reg.nodes["tasks.update"], reg, entry).schema()["function"]
    status = schema["parameters"]["properties"]["status"]
    # Text, each list having its own statuses (docs/automation/tasks.md#statuses-per-list).
    assert status["type"] == "string" and "a category" in status["description"]
    # Its default would change the task, so the model has to give it; Changes it may leave out.
    assert "status" in schema["parameters"]["required"]
    assert "changes" not in schema["parameters"]["required"]
