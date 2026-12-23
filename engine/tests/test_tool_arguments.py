"""A model's tool-call arguments made the types its tool's inputs take
(docs/ai/tools/nodes-as-tools.md)."""

from __future__ import annotations

import json

from test_agents import Model, call, client, run_agent, say

from jig import agents


def test_a_number_written_as_text_is_read_as_one(tmp_path, monkeypatch):
    # Real models send numbers as strings: Repeat String's Count failed with "'>' not supported
    # between instances of 'str' and 'int'".
    Model(monkeypatch, call("repeat_string", string="ab", count="3"), say("Done"))
    with client(tmp_path) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "text.repeat"}])
        (made,) = out["calls"]
        assert made["ok"] is True, made
        assert made["arguments"]["count"] == 3
        assert json.loads(out["h"][2]["content"]) == {"String": "ababab"}


def test_an_argument_of_the_wrong_type_fails_the_call_naming_it(tmp_path, monkeypatch):
    model = Model(monkeypatch, call("repeat_string", string="ab", count="lots"), say("Oops"))
    with client(tmp_path) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "text.repeat"}])
        (made,) = out["calls"]
        assert made["ok"] is False
        assert "'count' takes a whole number, not 'lots'." in made["error"]
        assert "Nothing was done" in made["error"]
    assert "'count' takes a whole number" in model.requests[1]["messages"][-1]["content"]


def test_what_each_type_takes():
    def tool(type_id: str) -> agents.Tool:
        t = agents.Tool(name="t", key="t", label="T", kind="node", ref="t")
        t.params = [agents.Param(name="v", socket="v", type=type_id)]
        return t

    def typed(type_id: str, value):
        args, said = agents.typed_arguments(tool(type_id), {"v": value})
        return str(said) if said else args["v"]

    assert typed("int", "3") == 3 and typed("int", 3.0) == 3 and typed("int", " -2 ") == -2
    assert "whole number" in typed("int", "3.5") and "whole number" in typed("int", True)
    assert typed("float", "2.5") == 2.5 and typed("float", 2) == 2
    assert "a number" in typed("float", "nan") and "a number" in typed("float", [1])
    assert typed("bool", "True") is True and typed("bool", "false") is False
    assert "true or false" in typed("bool", 1) and "true or false" in typed("bool", "yes")
    assert typed("string", 5) == "5" and typed("enum", "add") == "add"
    assert "takes text" in typed("string", {"a": 1})
    assert typed("vector3", ["1", 2, 3.5]) == [1.0, 2, 3.5]
    assert "a list of 3 numbers" in typed("vector3", [1, 2])
    assert typed("json", "anything") == "anything" and typed("int", None) is None


def test_a_workflow_tools_arguments_are_typed_too(tmp_path, monkeypatch):
    from helpers import IN, OUT, link, node, sock
    from test_agents import save

    Model(monkeypatch, call("repeat", text="ab", count="3"), say("Done"))
    with client(tmp_path) as c:
        root = {
            "name": "Repeat",
            "asset": {"description": "Repeat text"},
            "interface": {
                "inputs": [sock("t", "string", "Text"), sock("n", "int", "Count")],
                "outputs": [sock("r", "string", "Repeated")],
            },
            "nodes": [IN, node("rep", "text.repeat"), OUT],
            "links": [
                link("in", "t", "rep", "string"),
                link("in", "n", "rep", "count"),
                link("rep", "string", "out", "r"),
            ],
        }
        save(c, {"id": "rep", "name": "Repeat", "root": "root", "groups": {"root": root}})
        out, _ = run_agent(c, [{"kind": "workflow", "ref": "lib:rep:root"}])
        (made,) = out["calls"]
        assert made["ok"] is True, made
        assert made["arguments"]["count"] == 3
        assert json.loads(out["h"][2]["content"]) == {"Repeated": "ababab"}
