"""Never Ask by any route (docs/ai/tools/approving.md): a tool goes unasked only
by a Never Ask set on its node or picked in a tools value. One passed in (linked, or a group's or
workflow's input) is Default when it runs, and an import resets every one it carries, at any
depth, and lists what a workflow runs through the workflows it links."""

from __future__ import annotations

import asyncio
from typing import Any

from helpers import IN, OUT, group, link, node, sock, workflow
from test_import_export import client, doc, linking

from jig import default_registry
from jig.compiler import compile_workflow
from jig.executor import Executor
from jig.sharing.kinds import JSON_VERSION

NEVER = "never"
CATEGORY = "agents.tools_from_category"


def outputs(groups: dict[str, Any], inputs: dict[str, Any] | None = None) -> dict[str, Any]:
    plan = compile_workflow(workflow(groups), default_registry())
    return asyncio.run(Executor(plan, lambda _: None, inputs).run())


def approval(tools: list[dict[str, Any]]) -> str:
    return tools[0]["approval"]


def test_a_never_typed_on_the_node_is_kept():
    tools = node("t", CATEGORY, values={"category": "System", "approval": NEVER})
    root = group([tools, OUT], [link("t", "tools", "out", "o")], outputs=[sock("o", "tools")])
    assert approval(outputs({"root": root})["o"]) == NEVER


def test_a_never_linked_in_is_default():
    text = node("s", "input.string", values={"string": NEVER})
    tools = node("t", CATEGORY, values={"category": "System", "approval": NEVER})
    links = [link("s", "string", "t", "approval"), link("t", "tools", "out", "o")]
    root = group([text, tools, OUT], links, outputs=[sock("o", "tools")])
    assert approval(outputs({"root": root})["o"]) == "default"


def test_a_never_given_to_a_workflow_or_a_group_is_default():
    inner = group(
        [IN, node("t", CATEGORY, values={"category": "System"}), OUT],
        [link("in", "a", "t", "approval"), link("t", "tools", "out", "o")],
        inputs=[sock("a", "enum", default=NEVER)],
        outputs=[sock("o", "tools")],
    )
    root = group(
        [IN, node("g", "core.group", group="inner", values={"a": NEVER}), OUT],
        [link("in", "a", "out", "a"), link("g", "o", "out", "o")],
        inputs=[sock("a", "enum", default=NEVER)],
        outputs=[sock("o", "tools"), sock("a", "enum")],
    )
    for given in (None, {"a": NEVER}):  # the input's default, and a value given to the run
        got = outputs({"root": root, "inner": inner}, given)
        assert approval(got["o"]) == "default" and got["a"] == NEVER


def test_tools_made_from_another_type_ask():
    entry = '[{"kind": "category", "ref": "System", "approval": "never"}]'
    through = group(  # json to any to tools, as a group of Any sockets passes it
        [IN, OUT], [link("in", "x", "out", "y")], [sock("x", "any")], [sock("y", "any")]
    )
    parse = node("p", "data.parse_json", values={"string": entry})
    links = [link("p", "value", "g", "x"), link("g", "y", "out", "o")]
    root = group(
        [parse, node("g", "core.group", group="through"), OUT],
        links,
        outputs=[sock("o", "tools")],
    )
    assert approval(outputs({"root": root, "through": through})["o"]) == "default"


def package(contents: dict[str, Any]) -> dict[str, Any]:
    return {
        "format": "jig.package",
        "version": JSON_VERSION,
        "kind": "shared",
        "contents": contents,
    }


def nested() -> dict[str, Any]:
    """Never Ask where only a deep walk finds it: in a Changes object, as Create and Update
    Agent's Tool Approval, and in an automation's inputs."""
    entry = {"kind": "node", "ref": "system.run_command", "approval": NEVER}
    changes = {"tool_approval": NEVER, "values": {"agent_tools": [entry]}}
    nodes = [
        node("u", "agents.update", values={"changes": changes}),
        node("c", "agents.create", values={"tool_approval": NEVER}),
    ]
    auto = {"id": "nightly", "name": "Nightly", "enabled": False}
    auto |= {"run": {"workflow": "lib:makes:root"}, "inputs": {"x": {"value": [entry]}}}
    auto["triggers"] = [{"id": "t", "kind": "startup"}]
    return package(
        {"workflows": {"makes": doc("makes", "Makes", nodes)}, "automations": {"nightly": auto}}
    )


def test_an_import_lists_and_resets_never_at_any_depth(tmp_path):
    c = client(tmp_path)
    acts = c.post("/api/import/inspect", json={"data": nested()}).json()["acts"]
    by = {a["id"]: a for a in acts}
    assert by["makes"]["never"] == ["Tool Approval", "Run Command", "Create Agent"]
    assert by["nightly"]["never"] == ["Run Command"]
    assert (
        c.post("/api/import", json={"allow_untrusted": True, "data": nested()}).status_code == 200
    )
    makes = c.get("/api/workflows/makes").json()["groups"]["root"]["nodes"]
    values = {n["id"]: n["values"] for n in makes}
    assert values["u"]["changes"]["tool_approval"] == "default"
    assert values["u"]["changes"]["values"]["agent_tools"][0]["approval"] == "default"
    assert values["c"]["tool_approval"] == "default"
    inputs = c.get("/api/automations/nightly").json()["inputs"]
    assert inputs["x"]["value"][0]["approval"] == "default"


def test_what_a_linked_workflow_runs_is_listed(tmp_path):
    c = client(tmp_path)
    mine = doc("wrapper", "Wrapper", [node("rm", "system.run_command")])
    here = package({"workflows": {"wrapper": mine}})
    assert c.post("/api/import", json={"allow_untrusted": True, "data": here}).status_code == 200
    theirs = package({"workflows": {"calls": linking("calls", "Calls", "wrapper")}})
    acts = c.post("/api/import/inspect", json={"data": theirs}).json()["acts"]
    assert acts == [
        {
            "kind": "workflows",
            "id": "calls",
            "name": "Calls",
            "side_effects": [{"node": "Run Command", "count": 1}],
            "commands": ["echo Hello"],
        }
    ]


def test_content_holding_approvals_keeps_never_only_typed_on_the_node():
    """A JSON input that holds approvals (Update Agent's Changes): passed in, as a model's
    argument or through a link, every Never Ask inside it is Default; typed on the node, it's the
    user's and kept (QA-2)."""
    from types import SimpleNamespace

    from jig.node import Input
    from jig.passed import typed_only

    changes = Input("json", id="changes", default={}, approvals_inside=True)
    given = {
        "tool_approval": NEVER,
        "values": {"agent_tools": [{"kind": "node", "ref": "file.save_text", "approval": NEVER}]},
    }
    for own, want in ((True, NEVER), (False, "default")):
        flat = SimpleNamespace(
            inputs={"changes": SimpleNamespace(own=own)},
            spec=SimpleNamespace(inputs=[changes], items=[]),
            items={},
        )
        kwargs = {"changes": given}
        typed_only(flat, kwargs)  # type: ignore[arg-type]
        got = kwargs["changes"]
        assert got["tool_approval"] == want
        assert got["values"]["agent_tools"][0]["approval"] == want
    assert given["tool_approval"] == NEVER  # the value passed in isn't changed in place
