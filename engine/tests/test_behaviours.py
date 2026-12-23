"""Behaviours: the fixed interface, the checks on agent nodes, and a behaviour run as a group
(docs/ai/agents/behaviours.md)."""

from __future__ import annotations

import json

import pytest
from helpers import OUT, link, node, sock
from test_agents import (
    Model,
    behaviour,
    client,
    issues,
    own_output,
    replied,
    save,
    say,
    send,
    wait_run,
)

from jig.document import AGENT_INPUTS, AGENT_SETTINGS, Workflow, agent_defaults
from jig.node import spec_of
from jig.nodes.ai.agent import Agent as AgentNode
from jig.registry import default_registry


def test_a_behaviour_has_the_fixed_interface_first():
    wf = Workflow.model_validate(
        {
            "id": "a",
            "root": "root",
            "groups": {
                "root": {
                    "usage": "behaviour",
                    "interface": {
                        "inputs": [
                            sock("extra", "float", "Temperature", 0.3),
                            {**sock("agent_model", "int", "Wrong"), "default": 4},
                            {**sock("agent_system", "string", "Renamed"), "default": "Be kind"},
                        ],
                        "outputs": [sock("other", "string")],
                    },
                    "nodes": [],
                    "links": [],
                }
            },
        }
    )
    iface = wf.groups["root"].interface
    ids = [s.id for s in iface.inputs]
    assert ids == [s[0] for s in AGENT_INPUTS] + ["extra"]
    by_id = {s.id: s for s in iface.inputs}
    # Names and types are fixed; a default of the right type is kept.
    assert (by_id["agent_system"].name, by_id["agent_system"].default) == (
        "System Prompt",
        "Be kind",
    )
    assert (by_id["agent_model"].type, by_id["agent_model"].default) == ("model", None)
    # How the model runs starts at the Agent node's own defaults, read from its declaration: each
    # setting names an Agent input or option with one, so renaming it there fails here.
    spec = spec_of(AgentNode)
    assert spec is not None
    fields = [f for lst in spec.items for f in lst.fields]
    agent = {i.id: i.default for i in [*spec.inputs, *fields]}
    assert agent_defaults() == {k: agent[v] for k, v in AGENT_SETTINGS.items()}
    assert {k: by_id[k].default for k in AGENT_SETTINGS} == agent_defaults()
    # Its own outputs follow the fixed ones.
    assert [s.id for s in iface.outputs] == ["agent_reply", "agent_history", "other"]
    # Usage is saved only when it isn't the default.
    assert wf.dump()["groups"]["root"]["usage"] == "behaviour"
    plain = Workflow.model_validate({"id": "b", "root": "r", "groups": {"r": {}}})
    assert "usage" not in plain.dump()["groups"]["r"]


def test_agent_nodes_and_usage_are_checked():
    good = behaviour(model="m")
    assert issues(good) == []

    # The agent nodes only work in behaviours.
    plain = json.loads(json.dumps(good))
    plain["groups"]["root"]["usage"] = "workflow"
    assert any("only works in a behaviour" in m for m in issues(plain))

    # A Group Output beside the Agent Output is fine, but not two of either.
    assert issues(own_output(good)) == []
    two = own_output(good)
    two["groups"]["root"]["nodes"] += [node("out2", "agent.output"), node("gout2", OUT["type"])]
    found = issues(two)
    assert any("only have one Agent Output" in m for m in found)
    assert any("only have one Output" in m for m in found)

    # A behaviour needs its Agent Output: a Group Output alone isn't one.
    no_out = json.loads(json.dumps(good))
    g = no_out["groups"]["root"]
    g["nodes"] = [n for n in g["nodes"] if n["id"] != "out"] + [OUT]
    g["links"] = [lk for lk in g["links"] if lk["to"][0] != "out"]
    assert any("needs an Agent Output" in m for m in issues(no_out))

    no_in = json.loads(json.dumps(good))
    g = no_in["groups"]["root"]
    g["nodes"] = [n for n in g["nodes"] if n["id"] != "in"]
    g["links"] = [lk for lk in g["links"] if lk["from"][0] != "in"]
    assert any("needs an Agent Input" in m for m in issues(no_in))


def test_a_behaviour_runs_as_a_group_and_from_its_interface(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("Hello there"))
    with client(tmp_path) as c:
        save(c, behaviour())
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
                    "links": [link("g", "agent_reply", "out", "r")],
                    **{"links": [link("g", "agent_reply", "out", "r")]},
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
        result = next(e for e in events if e["type"] == "result")
        assert result["outputs"] == {"r": "Hello there"}
        assert model.sent(0) == [{"role": "user", "content": "Hi"}]


def test_agent_input_gives_strings_when_the_agent_leaves_them_empty(tmp_path, monkeypatch):
    """Agent Input's sockets have no defaults of their own: an agent without a system prompt
    gives an empty String, which Join Strings takes (ba27)."""
    model = Model(monkeypatch, say("Hi"))
    doc = behaviour()
    root = doc["groups"]["root"]
    root["nodes"].append(node("j", "text.join"))
    root["links"] = [x for x in root["links"] if x["to"] != ["agent", "system"]] + [
        link("in", "agent_system", "j", "strings"),
        link("j", "string", "agent", "system"),
    ]
    with client(tmp_path) as c:
        save(c, doc)
        agent = c.post(
            "/api/agents",
            json={"name": "H", "behaviour": "lib:agentwf:root", "values": {"agent_model": "tiny"}},
        ).json()
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Hello")
        assert replied(c, chat["id"], sent["run"])["messages_list"][-1]["content"] == "Hi"
    assert model.sent(0) == [{"role": "user", "content": "Hello"}]


@pytest.mark.parametrize("key", ["agent_message", "agent_tools"])
def test_agent_input_sockets_are_the_fixed_interface(key):
    spec = default_registry().nodes["agent.input"]
    assert key in [o.id for o in spec.outputs]
