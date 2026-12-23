"""Document versions and their migration steps (docs/graph/model.md#versions-and-migration)."""

from __future__ import annotations

import json

from helpers import link, node, sock
from test_import_export import client, doc, run

from jig import document, sharing
from jig.migrate import LATEST, migrate

REAL_DEFAULTS = sharing.DEFAULTS_DIR  # conftest swaps it for an empty folder per test


def test_the_document_version_is_the_last_migrations():
    # `Workflow` accepts only `document.VERSION`, so it's raised with each step.
    assert document.VERSION == LATEST


def test_join_strings_from_version_1_is_migrated(tmp_path):
    c = client(tmp_path)
    v1 = doc(
        "old",
        "Old",
        [
            node("s", "input.string", values={"string": "Hello"}),
            node("j", "text.join", values={"b": "world", "delimiter": ", "}, position=[100, 0]),
            node("k", "text.join", values={"a": "", "b": ""}),
        ],
        [link("s", "string", "j", "a"), link("j", "string", "out", "r")],
        [sock("r", "string", "R")],
        version=1,
    )
    assert run(c, v1)["outputs"] == {"r": "Hello, world"}

    # A saved version 1 file is read as the latest version.
    (tmp_path / "data" / "workflows").mkdir(parents=True, exist_ok=True)
    import json

    (tmp_path / "data" / "workflows" / "old.json").write_text(json.dumps(v1))
    got = c.get("/api/workflows/old").json()
    assert got["version"] == LATEST
    root = got["groups"]["root"]
    nodes = {n["id"]: n for n in root["nodes"]}
    # The typed "world" became a String node, placed left of the join and linked second.
    made = nodes["j_string_1"]
    assert made["type"] == "input.string" and made["values"] == {"string": "world"}
    assert made["position"] == [-120, 90]
    into = sorted(
        (lk for lk in root["links"] if lk["to"] == ["j", "strings"]), key=lambda lk: lk["order"]
    )
    assert [lk["from"][0] for lk in into] == ["s", "j_string_1"]
    assert nodes["j"]["values"] == {"delimiter": ", "}
    # Empty unlinked strings are dropped.
    assert nodes["k"]["values"] == {} and "k_string_1" not in nodes


def test_a_document_from_a_newer_jig_is_refused(tmp_path):
    c = client(tmp_path)
    r = c.post("/api/run", json={"workflow": doc("n", version=99)})
    assert r.status_code == 422 and "newer version of JIG" in r.text


def test_version_3_turns_read_text_file_into_load_file():
    v2 = {
        "format": "jig.workflow",
        "version": 2,
        "id": "w",
        "root": "root",
        "groups": {
            "root": {
                "nodes": [
                    {"id": "r", "type": "file.read_text", "values": {"path": "in.txt"}},
                    {"id": "s", "type": "file.save_text", "values": {"path": "out.txt"}},
                    {"id": "p", "type": "input.string"},
                ],
                "links": [
                    {"id": "l1", "from": ["r", "text"], "to": ["s", "text"]},
                    {"id": "l2", "from": ["p", "string"], "to": ["s", "path"]},
                    {"id": "l3", "from": ["s", "path"], "to": ["o", "x"]},
                ],
            }
        },
    }
    doc = migrate(v2)
    nodes = {n["id"]: n for n in doc["groups"]["root"]["nodes"]}
    assert nodes["r"] == {"id": "r", "type": "file.load", "values": {"file": "in.txt"}}
    assert nodes["s"]["values"] == {"file": "out.txt"}
    links = {lk["id"]: (lk["from"], lk["to"]) for lk in doc["groups"]["root"]["links"]}
    assert links == {
        "l1": (["r", "contents"], ["s", "text"]),
        "l2": (["p", "string"], ["s", "file"]),
        "l3": (["s", "path"], ["o", "x"]),
    }


def test_version_5_turns_overwrite_into_if_exists_and_database_paths_into_files():
    v4 = {
        "format": "jig.workflow",
        "version": 4,
        "id": "w",
        "root": "root",
        "groups": {
            "root": {
                "nodes": [
                    {"id": "on", "type": "file.save_text", "values": {"overwrite": True}},
                    {"id": "off", "type": "file.save_json", "values": {"overwrite": False}},
                    {"id": "x", "type": "database.export", "values": {"path": "b/db.surql"}},
                    {"id": "i", "type": "database.import"},
                    {"id": "p", "type": "input.string"},
                    {"id": "b", "type": "input.boolean"},
                ],
                "links": [
                    {"id": "l1", "from": ["b", "boolean"], "to": ["on", "overwrite"]},
                    {"id": "l2", "from": ["p", "string"], "to": ["i", "path"]},
                    {"id": "l3", "from": ["x", "path"], "to": ["o", "x"]},
                ],
            }
        },
    }
    doc = migrate(v4)
    nodes = {n["id"]: n for n in doc["groups"]["root"]["nodes"]}
    assert nodes["on"]["values"] == {"if_exists": "overwrite", "file": "output.txt"}  # version 17
    assert nodes["off"]["values"] == {"if_exists": "error"}
    assert nodes["x"]["values"] == {"file": "b/db.surql"}
    links = {lk["id"]: (lk["from"], lk["to"]) for lk in doc["groups"]["root"]["links"]}
    assert links == {"l2": (["p", "string"], ["i", "file"]), "l3": (["x", "path"], ["o", "x"])}


def test_version_6_links_agent_inputs_new_settings_in_behaviours():
    """Agent Input's Max Steps, Thinking, Temperature and Context Length reach the Agent node
    its Message feeds, unless already linked; a value set on the node becomes the behaviour's."""
    agent_nodes = [
        {"id": "in", "type": "agent.input"},
        {"id": "b", "type": "input.boolean"},
        {"id": "agent", "type": "ollama.agent", "values": {"temperature": 0.2}},
        {"id": "out", "type": "agent.output"},
    ]
    agent_links = [
        {"id": "l1", "from": ["in", "agent_message"], "to": ["agent", "message"]},
        {"id": "l2", "from": ["b", "boolean"], "to": ["agent", "thinking"]},
    ]
    v5 = {
        "format": "jig.workflow",
        "version": 5,
        "id": "w",
        "root": "root",
        "groups": {
            "root": {"usage": "behaviour", "nodes": agent_nodes, "links": agent_links},
            "plain": json.loads(json.dumps({"nodes": agent_nodes, "links": agent_links})),
        },
    }
    doc = migrate(v5)
    root = doc["groups"]["root"]
    into = {tuple(lk["to"]): lk["from"] for lk in root["links"]}
    assert into[("agent", "max_steps")] == ["in", "agent_max_steps"]
    assert into[("agent", "temperature")] == ["in", "agent_temperature"]
    assert into[("agent", "context_length")] == ["in", "agent_context"]
    assert into[("agent", "thinking")] == ["b", "boolean"]
    # Version 15's Profile is linked too.
    assert len({lk["id"] for lk in root["links"]}) == len(root["links"]) == 6
    assert root["interface"]["inputs"] == [
        {"id": "agent_temperature", "name": "Temperature", "type": "float", "default": 0.2}
    ]
    assert doc["groups"]["plain"]["links"] == agent_links
    wf = document.Workflow.model_validate(v5)
    temperature = next(s for s in wf.groups["root"].interface.inputs if s.id == "agent_temperature")
    assert temperature.default == 0.2


def test_version_7_moves_the_list_nodes_format_from_properties_to_values():
    v6 = {
        "format": "jig.workflow",
        "version": 6,
        "id": "w",
        "root": "root",
        "groups": {
            "root": {
                "nodes": [
                    {"id": "g", "type": "data.get_list_item", "properties": {"format": "lines"}},
                    {"id": "n", "type": "data.list_length", "values": {}},
                    {"id": "p", "type": "data.parse_list", "properties": {"format": "json"}},
                    {"id": "m", "type": "math.integer", "properties": {"format": "x"}},
                ],
            }
        },
    }
    nodes = {n["id"]: n for n in migrate(v6)["groups"]["root"]["nodes"]}
    assert (nodes["g"]["properties"], nodes["g"]["values"]) == ({}, {"format": "lines"})
    assert nodes["n"]["values"] == {}
    assert nodes["p"]["values"] == {"format": "json"}
    assert nodes["m"]["properties"] == {"format": "x"}
    document.Workflow.model_validate(v6)


def test_version_8_turns_the_archive_nodes_overwrite_into_if_exists_and_keeps_fail_off():
    v7 = {
        "format": "jig.workflow",
        "version": 7,
        "id": "w",
        "root": "root",
        "groups": {
            "root": {
                "nodes": [
                    {"id": "c", "type": "file.compress", "values": {"overwrite": True}},
                    {"id": "e", "type": "file.encrypt", "values": {"overwrite": False}},
                    {"id": "d", "type": "file.decrypt", "values": {}},
                    {"id": "b", "type": "input.boolean", "values": {"overwrite": True}},
                    {"id": "r", "type": "system.run_command"},
                    {"id": "s", "type": "system.run_command", "values": {"fail_on_error": True}},
                ],
                "links": [
                    {"id": "l1", "from": ["b", "value"], "to": ["d", "overwrite"]},
                    {"id": "l2", "from": ["b", "value"], "to": ["c", "path"]},
                ],
            }
        },
    }
    root = migrate(v7)["groups"]["root"]
    nodes = {n["id"]: n for n in root["nodes"]}
    assert nodes["c"]["values"] == {"if_exists": "overwrite"}
    assert nodes["e"]["values"] == {"if_exists": "error"}
    assert nodes["d"]["values"] == {}
    assert nodes["b"]["values"] == {"overwrite": True}
    assert nodes["r"]["values"] == {"fail_on_error": False}
    assert nodes["s"]["values"] == {"fail_on_error": True}
    assert [lk["id"] for lk in root["links"]] == ["l2"]
    document.Workflow.model_validate(v7)


def test_version_10_makes_the_ollama_nodes_the_ai_nodes():
    """Chat's and Agent's Temperature, Max Tokens and Context Length become options, picked when
    linked or set (a number at 0 wasn't sent, so it isn't picked); List Models' Names is Values."""
    v9 = {
        "format": "jig.workflow",
        "version": 9,
        "id": "w",
        "root": "root",
        "groups": {
            "root": {
                "nodes": [
                    {"id": "set", "type": "ollama.chat", "values": {"temperature": 0.8}},
                    {"id": "zero", "type": "ollama.chat", "values": {"max_tokens": 0}},
                    {"id": "agent", "type": "ollama.agent", "values": {}},
                    {"id": "list", "type": "ollama.list_models"},
                    {"id": "n", "type": "input.integer"},
                    {"id": "p", "type": "utility.preview"},
                ],
                "links": [
                    {"id": "l1", "from": ["n", "integer"], "to": ["agent", "context_length"]},
                    {"id": "l2", "from": ["list", "names"], "to": ["p", "value"]},
                ],
            }
        },
    }
    doc = migrate(v9)
    nodes = {n["id"]: n for n in doc["groups"]["root"]["nodes"]}
    assert [nodes[k]["type"] for k in ("set", "zero", "agent", "list")] == [
        "ai.chat",
        "ai.chat",
        "ai.agent",
        "ai.list_models",
    ]
    assert nodes["set"]["items"] == {
        "options": [{"id": "temperature", "name": "Temperature", "type": "float"}]
    }
    assert "items" not in nodes["zero"] and nodes["zero"]["values"] == {}
    assert nodes["agent"]["items"]["options"] == [
        {"id": "context_length", "name": "Context Length", "type": "int"}
    ]
    assert doc["groups"]["root"]["links"][1]["from"] == ["list", "values"]
    document.Workflow.model_validate(v9)


def test_rename_task_list_becomes_update_task_list():
    """Version 11: Rename Task List is Update Task List, its Name picked, so it renames as it did;
    one left at the old default is given it."""
    v10 = {
        "format": "jig.workflow",
        "version": 10,
        "id": "w",
        "root": "root",
        "groups": {
            "root": {
                "nodes": [
                    {"id": "set", "type": "tasks.rename_list", "values": {"name": "Robot"}},
                    {"id": "bare", "type": "tasks.rename_list"},
                ],
                "links": [],
            }
        },
    }
    nodes = {n["id"]: n for n in migrate(v10)["groups"]["root"]["nodes"]}
    for n in nodes.values():
        assert n["type"] == "tasks.update_list"
        assert n["items"] == {"fields": [{"id": "name", "name": "Name", "type": "string"}]}
    assert nodes["set"]["values"]["name"] == "Robot"
    assert nodes["bare"]["values"]["name"] == "List"
    document.Workflow.model_validate(v10)


def test_version_15_links_agent_inputs_profile_to_the_agent_node_it_feeds():
    """docs/ai/models/nodes.md#model-profiles: in a behaviour, each Agent node Agent Input's Message
    feeds gets Profile linked, where it isn't already, so an agent's profile reaches it."""
    agent_message = {"id": "l1", "from": ["in", "agent_message"], "to": ["a", "message"]}
    v14 = {
        "format": "jig.workflow",
        "version": 14,
        "id": "w",
        "root": "root",
        "groups": {
            "root": {
                "usage": "behaviour",
                "nodes": [
                    {"id": "in", "type": "agent.input"},
                    {"id": "a", "type": "ai.agent"},
                    {"id": "b", "type": "ai.agent"},
                    {"id": "out", "type": "agent.output"},
                ],
                "links": [
                    agent_message,
                    {"id": "l2", "from": ["in", "agent_message"], "to": ["b", "message"]},
                    {"id": "l3", "from": ["in", "agent_system"], "to": ["b", "profile"]},
                ],
            },
            "plain": {
                "nodes": [{"id": "a", "type": "ai.agent"}],
                "links": [],
            },
        },
    }
    doc = migrate(v14)
    links = doc["groups"]["root"]["links"]
    added = [lk for lk in links if lk["id"] not in ("l1", "l2", "l3")]
    assert added == [{"id": "a-profile_1", "from": ["in", "agent_profile"], "to": ["a", "profile"]}]
    assert doc["groups"]["plain"]["links"] == []
    wf = document.Workflow.model_validate(v14)
    ids = [s.id for s in wf.groups["root"].interface.inputs]
    assert ids[ids.index("agent_model") + 1] == "agent_profile"


def test_version_16_drops_soft_edge_and_scribbles_model():
    """docs/ai/models/controlnets.md#preprocessing: HED is the only model, so the input, a PiDiNet
    choice and a link into it go, and the node runs as HED."""
    v15 = {
        "format": "jig.workflow",
        "version": 15,
        "id": "w",
        "root": "root",
        "groups": {
            "root": {
                "nodes": [
                    {
                        "id": "a",
                        "type": "image.soft_edge",
                        "values": {"model": "pidinet", "safe": True},
                    },
                    {"id": "b", "type": "image.scribble", "values": {"model": "hed"}},
                    {"id": "t", "type": "data.string"},
                ],
                "links": [
                    {"id": "l1", "from": ["t", "value"], "to": ["b", "model"]},
                    {"id": "l2", "from": ["t", "value"], "to": ["b", "image"]},
                ],
            }
        },
    }
    doc = migrate(v15)
    nodes = {n["id"]: n for n in doc["groups"]["root"]["nodes"]}
    assert nodes["a"]["values"] == {"safe": True}
    assert nodes["b"]["values"] == {}
    assert [lk["id"] for lk in doc["groups"]["root"]["links"]] == ["l2"]


def test_version_17_keeps_the_old_file_defaults(tmp_path):
    """docs/editors/file-browser/nodes.md: Load File's and Save Text's File became empty, so one
    saved at the old default, which wasn't stored, is given it and still writes `output.txt`."""
    nodes = [
        node("s", "file.save_text", values={"text": "hi"}),
        node("l", "file.load"),
        node("k", "file.load", values={"file": "kept.txt"}),
        node("t", "input.string", values={"string": "linked.txt"}),
        node("m", "file.save_text"),
    ]
    links = [link("s", "path", "out", "r"), link("t", "string", "m", "file")]
    v16 = doc("old", "Old", nodes, links, [sock("r", "string", "R")], version=16)
    migrated = {n["id"]: n for n in migrate(v16)["groups"]["root"]["nodes"]}
    assert migrated["s"]["values"]["file"] == "output.txt"
    assert migrated["l"]["values"] == {"file": "notes.txt"}
    assert migrated["k"]["values"] == {"file": "kept.txt"}
    assert "file" not in (migrated["m"].get("values") or {})
    assert run(client(tmp_path), v16)["outputs"]["r"].endswith("output.txt")
