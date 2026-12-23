"""A workflow's document written whole, by an agent or a workflow, and saved by Save Workflow
(docs/ai/building-workflows.md#saving): what's left out filled in, problems said with where
they are and what would fix them, locked workflows refused."""

from __future__ import annotations

import asyncio
import json

import pytest
from helpers import link, make_ops, node, sock, state
from test_import_export import client, doc, run

from jig.api.watching import received, window
from jig.document import VERSION
from jig.operations.errors import Invalid, Locked, NotFound
from jig.registry import default_registry


def lean() -> dict:
    """A workflow as an agent might write it: no ids on its links, no version, no names."""
    return {
        "groups": {
            "main": {
                "interface": {"outputs": [{"id": "so_1", "type": "string"}]},
                "nodes": [
                    {"id": "a", "type": "input.string", "values": {"string": "Hello"}},
                    {"id": "b", "type": "input.string", "values": {"string": "there"}},
                    {"id": "j", "type": "text.join", "values": {"delimiter": ", "}},
                    {"id": "out", "type": "core.group_output"},
                ],
                "links": [
                    {"from": ["a", "string"], "to": ["j", "strings"]},
                    {"from": ["b", "string"], "to": ["j", "strings"]},
                    {"from": ["j", "string"], "to": ["out", "so_1"]},
                ],
            }
        },
        "name": "Greeting",
    }


def test_what_is_left_out_is_filled_in(tmp_path):
    ops = make_ops(tmp_path)
    done = ops.write_workflow(lean())
    assert done["saved"] and done["warnings"] == [] and done["name"] == "Greeting"
    saved = ops.get_workflow(done["workflow"])
    assert saved["version"] == VERSION and saved["root"] == "main"
    g = saved["groups"]["main"]
    assert g["name"] == "Greeting" and g["interface"]["outputs"][0]["name"] == "so_1"
    assert [lk["id"] for lk in g["links"]] == ["l_1", "l_2", "l_3"]
    # Links into a multi-input socket take their places in the order they're written.
    assert [lk.get("order") for lk in g["links"]] == [0, 1, None]
    # Saved like this already: nothing written.
    again = ops.write_workflow(json.dumps(saved))
    assert again == {**done, "saved": False}


def test_saving_over_a_workflow_and_refusing_a_locked_one(tmp_path):
    ops = make_ops(tmp_path)
    first = ops.write_workflow(lean(), "greeting")["workflow"]
    assert first == "greeting"
    changed = lean() | {"name": "Hello"}
    assert ops.write_workflow({**changed, "id": "greeting"})["saved"]
    assert ops.get_workflow("greeting")["name"] == "Hello"
    ops.lock_workflow("greeting")
    with pytest.raises(Locked):
        ops.write_workflow(lean(), "greeting")


RUN = {"kind": "run", "run": "r1", "workflow": {"id": "builder", "name": "Builder"}}


def test_a_run_never_saves_over_unsaved_changes(tmp_path):
    ops = make_ops(tmp_path)
    ops.write_workflow(lean(), "greeting")
    # A window says it has the workflow open with unsaved changes, as its events socket does.
    handle = received(ops, window_socket := object())  # type: ignore[arg-type]
    handle(json.dumps({"type": "unsaved", "workflows": ["greeting", 3]}))
    with pytest.raises(Invalid, match="open with unsaved changes"):
        ops.write_workflow(lean() | {"name": "Hello"}, "greeting", RUN)
    assert ops.get_workflow("greeting")["name"] == "Greeting"
    # Saved like this already, nothing is written, so nothing is refused; a new one isn't open.
    assert not ops.write_workflow(lean(), "greeting", RUN)["saved"]
    assert ops.write_workflow(lean(), "another", RUN)["saved"]
    # The user's own save (Ctrl+S in another tab) isn't a run's.
    assert ops.write_workflow(lean() | {"name": "Mine"}, "greeting")["saved"]
    # Saved or closed in the window, or the window gone: the run's save goes through.
    handle(json.dumps({"type": "unsaved", "workflows": []}))
    assert ops.write_workflow(lean() | {"name": "Hello"}, "greeting", RUN)["saved"]
    handle(json.dumps({"type": "unsaved", "workflows": ["greeting"]}))
    ops.unsaved_shown(window(window_socket), [])  # type: ignore[arg-type]
    assert ops.write_workflow(lean() | {"name": "Hi"}, "greeting", RUN)["saved"]


def test_a_run_never_changes_or_deletes_one_with_unsaved_changes(tmp_path):
    """Every other write to a saved workflow asks as Save Workflow does (`_unlocked`)."""
    ops = make_ops(tmp_path)
    ops.write_workflow(lean(), "greeting")
    ops.unsaved_shown("w1", ["greeting"])
    for change in (
        lambda: ops.update_group("greeting", "main", name="Hello", cause=RUN),
        lambda: ops.set_catalogue("lib:greeting:main", None, RUN),
        lambda: ops.lock_workflow("greeting", RUN),
        lambda: ops.delete_workflow("greeting", RUN),
    ):
        with pytest.raises(Invalid, match="open with unsaved changes"):
            change()
    saved = ops.get_workflow("greeting")
    theirs = saved | {"name": "Hello"}
    done = asyncio.run(ops.import_package(theirs, "replace", RUN, allow_untrusted=True))
    assert [x["why"] for x in done["skipped"]] == ["it's open with unsaved changes"]
    assert ops.get_workflow("greeting") == saved
    # The user's own changes are theirs to make.
    assert ops.lock_workflow("greeting")


def test_every_problem_is_said_with_its_place_and_fix(tmp_path):
    ops = make_ops(tmp_path)
    d = lean()
    g = d["groups"]["main"]
    g["nodes"][2]["type"] = "text.jion"
    g["nodes"][0]["values"]["colour"] = "red"
    g["links"].append({"from": ["b", "text"], "to": ["out", "so_1"]})
    g["links"].append({"from": ["gone", "string"], "to": ["out", "so_9"]})
    with pytest.raises(Invalid) as e:
        ops.write_workflow(d)
    said = str(e.value).splitlines()
    assert said[0] == "The workflow wasn't saved:"
    assert said[1:] == [
        "group “main”, node “j”: there's no node type 'text.jion'. Did you mean text.join, "
        "text.find or text.trim?",
        "group “main”, node “b”, socket “text”: String has no output 'text'. "
        "Its outputs are string.",
        "group “main”, node “out”, socket “so_1”: this input has more than one link. "
        "An input takes one link: take the others out.",
        "group “main”, node “gone”: link 'l_5' is from or to no node.",
        "group “main”, node “out”, socket “so_9”: Group Output has no input 'so_9'. "
        "Its inputs are so_1.",
    ]
    assert ops.list_workflows() == []


def test_what_does_not_fit_the_format(tmp_path):
    ops = make_ops(tmp_path)
    with pytest.raises(Invalid, match="isn't JSON"):
        ops.write_workflow("{nodes: []}")
    with pytest.raises(Invalid, match="has no groups"):
        ops.write_workflow({"nodes": []})
    d = lean()
    d["groups"]["main"]["nodes"][1]["colour"] = "red"
    d["groups"]["main"]["interface"]["outputs"][0].pop("type")
    with pytest.raises(Invalid) as e:
        ops.write_workflow(d)
    assert str(e.value).splitlines()[1:] == [
        "group “main”: interface.outputs.0.type is missing. Give it, as Get Workflow gives one.",
        "group “main”, node “b”: colour isn't part of the format. Take it out.",
    ]
    with pytest.raises(Invalid, match="can't be a workflow's id"):
        ops.write_workflow(lean(), "a/b")


def test_a_value_for_no_input_is_a_warning(tmp_path):
    ops = make_ops(tmp_path)
    d = lean()
    d["groups"]["main"]["nodes"][0]["values"]["text"] = "Hi"
    [warning] = ops.write_workflow(d)["warnings"]
    assert warning["severity"] == "warning" and warning["socket"] == "text"
    assert warning["message"] == (
        "group “main”, node “a”, socket “text”: String has no input 'text', so this value is "
        "unused. Its inputs are string."
    )


def test_a_saved_workflows_group_is_linked_with_its_entry(tmp_path):
    ops = make_ops(tmp_path)
    ops.write_workflow(lean(), "greeting")
    d = {
        "groups": {
            "root": {
                "nodes": [
                    {"id": "g", "type": "core.group", "group": "lib:greeting:main"},
                    {"id": "out", "type": "core.group_output"},
                ],
                "interface": {"outputs": [{"id": "r", "type": "string"}]},
                "links": [{"from": ["g", "so_1"], "to": ["out", "r"]}],
            }
        }
    }
    saved = ops.get_workflow(ops.write_workflow(d)["workflow"])
    entry = saved["groups"]["lib:greeting:main"]
    assert entry["link"] == {"workflow": "greeting", "group": "main"} and entry["nodes"] == []
    assert entry["interface"]["outputs"][0]["id"] == "so_1"
    d["groups"]["root"]["nodes"][0]["group"] = "lib:nowhere:root"
    with pytest.raises(Invalid, match="there's no group 'lib:nowhere:root'"):
        ops.write_workflow(d)


def test_the_node_saves_a_document_a_run_has(tmp_path):
    c = client(tmp_path)
    state(c).ops.write_workflow(lean(), "greeting")
    # Get Workflow's document saved as another: a copy.
    writer = doc(
        "writer",
        "Writer",
        [
            node("g", "workflows.get", values={"workflow": "greeting"}),
            node("n", "workflows.save", values={"workflow": "made"}),
        ],
        [link("g", "document", "n", "document"), link("n", "saved", "out", "r")],
        [sock("r", "bool", "R")],
    )
    assert run(c, writer)["outputs"] == {"r": True}
    made = c.get("/api/workflows/made").json()
    assert made["name"] == "Greeting"
    assert run(c, made)["outputs"] == {"so_1": "Hello, there"}


def test_node_types_are_found_by_words_and_described(tmp_path):
    ops = make_ops(tmp_path)
    found = ops.find_node_types("join strings", 3)
    assert found[0] == {
        "id": "text.join",
        "label": "Join Strings",
        "category": "Text",
        "description": "Join any number of strings, in their links' order, with the delimiter "
        "between them.",
    }
    listed = [n for n in default_registry().nodes.values() if not n.legacy]
    assert len(ops.find_node_types("", 1000)) == len(listed)  # a legacy one isn't found
    assert ops.find_node_types("zzqx") == []
    # By its id, or its label; its sockets as the editor is given them.
    join = ops.describe_node_type("text.join")
    assert ops.describe_node_type(" join strings ") == join
    strings = join["inputs"][0]
    assert strings["id"] == "strings" and strings["type"] == "string" and strings["multi"]
    # Descriptions name the files folder, as a model is told it.
    save = json.dumps(ops.describe_node_type("file.save_text"))
    assert "{files}" not in save and "the files folder" in save
    with pytest.raises(NotFound, match="Did you mean text.join"):
        ops.describe_node_type("text.jion")


def test_check_says_what_a_run_would_refuse(tmp_path):
    ops = make_ops(tmp_path)
    assert ops.check_workflow(lean()) == {"ok": True, "problems": []}
    d = lean()
    d["groups"]["main"]["interface"]["outputs"][0]["type"] = "int"
    d["groups"]["main"]["nodes"].append({"id": "s", "type": "image.save"})
    d["groups"]["main"]["links"].append({"from": ["s", "path"], "to": ["j", "strings"]})
    done = ops.check_workflow(d)
    assert not done["ok"] and [p["message"] for p in done["problems"]] == [
        "group “main”, node “out”, socket “so_1”: cannot convert string to int.",
        "group “main”, node “s”, socket “image”: input “Image” must be linked.",
    ]
    assert ops.list_workflows() == []  # checked, not saved
    # What saving would refuse is said first, and stops it there.
    d["groups"]["main"]["nodes"][2]["type"] = "text.jion"
    [problem] = ops.check_workflow(json.dumps(d))["problems"]
    assert problem["node"] == "j" and "Did you mean text.join" in problem["message"]
    with pytest.raises(Invalid, match="Give a workflow's document"):
        ops.check_workflow("", " ")


def test_check_a_saved_workflow_and_a_group_in_it(tmp_path):
    ops = make_ops(tmp_path)
    inner = {
        "interface": {"outputs": [{"id": "p", "type": "string"}]},
        "nodes": [{"id": "s", "type": "image.save"}, {"id": "o", "type": "core.group_output"}],
        "links": [{"from": ["s", "path"], "to": ["o", "p"]}],
    }
    d = {
        "root": "main",
        "groups": {
            "main": {
                "interface": {"outputs": [{"id": "r", "type": "string"}]},
                "nodes": [
                    {"id": "g", "type": "core.group", "group": "inner"},
                    {"id": "out", "type": "core.group_output"},
                ],
                "links": [{"from": ["g", "p"], "to": ["out", "r"]}],
            },
            "inner": inner,
        },
    }
    ops.write_workflow(d, "nested")
    done = ops.check_workflow(None, "nested")
    [problem] = done["problems"]
    assert not done["ok"] and problem["group"] == "inner" and problem["node"] == "s"
    assert problem["path"] == "g/s"


def test_the_nodes_look_up_and_check(tmp_path):
    c = client(tmp_path)
    state(c).ops.write_workflow(lean(), "greeting")
    builder = doc(
        "builder",
        "Builder",
        [
            node("f", "workflows.find_node_types", values={"query": "trim", "limit": 1}),
            node("d", "workflows.describe_node_type", values={"type": "text.trim"}),
            node("k", "workflows.check", values={"workflow": "greeting"}),
        ],
        [
            link("f", "count", "out", "n"),
            link("d", "node", "out", "d"),
            link("k", "ok", "out", "ok"),
        ],
        [sock("n", "int", "N"), sock("d", "json", "D"), sock("ok", "bool", "OK")],
    )
    out = run(c, builder)["outputs"]
    assert out["n"] == 1 and out["d"]["id"] == "text.trim" and out["ok"] is True
