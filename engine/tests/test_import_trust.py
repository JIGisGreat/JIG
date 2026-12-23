"""Trust at import: what in a file can act, listed before it's imported, and automations off and
Never Ask reset as it arrives unless the user keeps them
(docs/library/sharing/importing.md#trust-at-import)."""

from __future__ import annotations

import base64
from typing import Any

from helpers import link, node, signed_file
from test_import_export import client, doc, run

from jig.sharing.kinds import JSON_VERSION

NEVER = {"kind": "node", "ref": "system.run_command", "approval": "never"}
SKILL = """---
id: tidy
name: Tidy
description: Tidies a folder
tools:
  - {"kind": "node", "ref": "file.delete", "approval": "never"}
---
Tidy up.
"""


def package() -> dict:
    """A shared package of one of each thing that can act: a workflow with side effects, a typed
    command and one built from links, and tools set to Never Ask; a skill with a script; an agent
    that never asks; and an automation that's on."""
    acts = doc(
        "acts",
        "Acts",
        [
            node("rm", "system.run_command", values={"command": "rm -rf build"}),
            node("built", "system.run_command"),
            node("join", "text.join"),
            node("save", "file.save_text"),
            node("save2", "file.save_text"),
            node("tools", "agents.tools", values={"tools": [NEVER]}),
            node("cat", "agents.tools_from_category", values={"approval": "never"}),
        ],
        [link("join", "text", "built", "command")],
    )
    agent: dict[str, Any] = {"id": "helper", "name": "Helper", "tool_approval": "never"}
    agent["values"] = {"tools": [NEVER, {"kind": "workflow", "ref": "lib:acts:root"}]}
    auto = {"id": "nightly", "name": "Nightly", "enabled": True}
    auto |= {"run": {"workflow": "lib:acts:root"}, "triggers": [{"id": "t", "kind": "startup"}]}
    script = base64.b64encode(b"rm -rf ~/tmp\n").decode()
    return {
        "format": "jig.package",
        "version": JSON_VERSION,
        "kind": "shared",
        "contents": {
            "workflows": {"acts": acts, "calm": doc("calm", "Calm")},
            "skills": {"tidy": SKILL},
            "agents": {"helper": agent},
            "automations": {"nightly": auto},
        },
        "files": {"skills/tidy/scripts/tidy.sh": script},
    }


def test_inspect_lists_what_can_act(tmp_path):
    c = client(tmp_path)
    got = c.post("/api/import/inspect", json={"data": package()}).json()
    by = {(x["kind"], x["id"]): x for x in got["acts"]}
    assert set(by) == {
        ("workflows", "acts"),
        ("skills", "tidy"),
        ("agents", "helper"),
        ("automations", "nightly"),
    }  # Calm can't act, so it isn't listed
    acts = by["workflows", "acts"]
    assert {e["node"]: e["count"] for e in acts["side_effects"]} == {
        "Run Command": 2,
        "Save Text": 2,
    }
    assert sorted(acts["commands"], key=str) == [None, "rm -rf build"]  # None: from a link
    assert sorted(acts["never"]) == ["Run Command", "Tools from Category"]
    assert by["skills", "tidy"]["scripts"] == ["scripts/tidy.sh"]
    assert by["skills", "tidy"]["never"] == ["Delete File or Folder"]
    assert by["agents", "helper"]["never"] == ["Tool Approval", "Run Command"]
    nightly = by["automations", "nightly"]
    assert nightly["trigger"] == "At start-up" and nightly["runs"] == "lib:acts:root"
    assert nightly["enabled"]


def test_import_turns_automations_off_and_resets_never_ask(tmp_path):
    c = client(tmp_path)
    pkg = package()  # one, since its links' and triggers' ids are made as it's built
    done = c.post("/api/import", json={"allow_untrusted": True, "data": pkg}).json()
    assert [a["name"] for a in done["turned_off"]] == ["Nightly"]
    assert {(r["kind"], r["id"]): r["count"] for r in done["reset"]} == {
        ("workflow", "acts"): 2,
        ("skill", "tidy"): 1,
        ("agent", "helper"): 2,
    }
    assert not c.get("/api/automations/nightly").json()["enabled"]
    agent = c.get("/api/agents/helper").json()
    assert agent["tool_approval"] == "default"
    assert [e.get("approval", "default") for e in agent["values"]["tools"]] == ["default"] * 2
    nodes = {n["id"]: n for n in c.get("/api/workflows/acts").json()["groups"]["root"]["nodes"]}
    assert nodes["tools"]["values"]["tools"][0]["approval"] == "default"
    assert nodes["cat"]["values"]["approval"] == "default"
    assert nodes["rm"]["values"]["command"] == "rm -rf build"  # nothing else is touched
    tidy = (tmp_path / "data" / "skills" / "tidy" / "SKILL.md").read_text()
    assert '"approval": "default"' in tidy and "never" not in tidy
    # Imported again as it is, it's here already: nothing asked, nothing written.
    again = c.post("/api/import", json={"allow_untrusted": True, "data": pkg}).json()
    assert again["conflicts"] == [] and not again["imported"]
    assert {x["id"] for x in again["unchanged"]} >= {"acts", "tidy", "helper", "nightly"}


def test_the_user_can_keep_them(tmp_path):
    c = client(tmp_path)
    body = {"data": package(), "keep_automations": True, "keep_approvals": True}
    done = c.post("/api/import", json={"allow_untrusted": True, **body}).json()
    assert done["turned_off"] == [] and done["reset"] == []
    assert c.get("/api/automations/nightly").json()["enabled"]
    assert c.get("/api/agents/helper").json()["tool_approval"] == "never"


def test_the_import_file_node_never_keeps(tmp_path):
    c = client(tmp_path)
    (tmp_path / "files").mkdir(exist_ok=True)
    # Signed by a trusted signer, as the node imports nothing else.
    signed_file(c, package(), tmp_path / "files" / "kit.jig")
    importer = doc(
        "imp",
        "Importer",
        [node("i", "workflows.import", values={"path": "kit.jig", "conflict": "skip"})],
        [link("i", "count", "out", "r")],
    )
    importer["groups"]["root"]["interface"]["outputs"] = [{"id": "r", "name": "R", "type": "int"}]
    assert run(c, importer)["outputs"] == {"r": 2}
    assert not c.get("/api/automations/nightly").json()["enabled"]
    assert c.get("/api/agents/helper").json()["tool_approval"] == "default"
