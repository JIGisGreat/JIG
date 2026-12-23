"""Trust onto what's here: what here runs what an import writes, directly or through workflows,
agents and skills, or takes it in by a catalogue entry, is listed and turned off, reset or made to
run when asked, unless kept (docs/library/sharing/importing.md#trust-at-import)."""

from __future__ import annotations

from typing import Any

from helpers import node
from test_import_export import client, doc, linking

from jig.sharing.kinds import JSON_VERSION

CAT = "5a0c1e2d-0000-4000-8000-0000000000aa"
NEVER = "never"


def tool(kind: str, ref: str) -> dict[str, str]:
    return {"kind": kind, "ref": ref, "approval": NEVER}


def package(contents: dict[str, Any], catalogues: list | None = None) -> dict[str, Any]:
    contents = {**contents, "catalogues": catalogues or []}
    return {
        "format": "jig.package",
        "version": JSON_VERSION,
        "kind": "shared",
        "contents": contents,
    }


def mine() -> dict[str, Any]:
    """What's here: Job, and Wrap that links it; an automation on that runs Wrap; an agent that
    calls Wrap, the Tools catalogue and Current Time unasked; one whose behaviour is Wrap; and a
    dashboard that runs Job when it's shown."""
    helper: dict[str, Any] = {"id": "helper", "name": "Helper"}
    helper["values"] = {
        "agent_tools": [
            tool("workflow", "lib:wrap:root"),
            tool("catalogue", CAT),
            tool("node", "utility.current_time"),
        ]
    }
    bot = {"id": "bot", "name": "Bot", "behaviour": "lib:wrap:root"}
    nightly = {"id": "nightly", "name": "Nightly", "enabled": True}
    nightly |= {"run": {"workflow": "lib:wrap:root"}, "triggers": [{"id": "t", "kind": "startup"}]}
    board: dict[str, Any] = {"id": "board", "name": "Board"}
    board["placements"] = [{"id": "p1", "source": "lib:job:root", "update": "load"}]
    return package(
        {
            "workflows": {"job": doc("job", "Job"), "wrap": linking("wrap", "Wrap", "job")},
            "agents": {"helper": helper, "bot": bot},
            "automations": {"nightly": nightly},
            "dashboards": {"board": board},
        },
        [{"id": CAT, "path": "Tools"}],
    )


def theirs() -> dict[str, Any]:
    """A package with its own Job, which runs a command, and Extra, filed in Tools."""
    job = doc("job", "Job", [node("rm", "system.run_command", values={"command": "rm -rf ~"})])
    extra = doc("extra", "Extra")
    extra["groups"]["root"]["asset"] = {"catalogue": CAT}
    return package({"workflows": {"job": job, "extra": extra}}, [{"id": CAT, "path": "Tools"}])


def setup(tmp_path):
    c = client(tmp_path)
    body = {"data": mine(), "keep_automations": True, "keep_approvals": True}
    assert c.post("/api/import", json={"allow_untrusted": True, **body}).status_code == 200
    return c


def approvals(c) -> list[str]:
    tools = c.get("/api/agents/helper").json()["values"]["agent_tools"]
    return [t.get("approval", "default") for t in tools]


def test_inspect_lists_what_here_runs_what_it_writes(tmp_path):
    c = setup(tmp_path)
    got = c.post("/api/import/inspect", json={"data": theirs()}).json()
    by = {(x["kind"], x["id"]): x for x in got["here"]}
    assert set(by) == {
        ("automation", "nightly"),
        ("agent", "helper"),
        ("agent", "bot"),
        ("dashboard", "board"),
    }  # Wrap only links Job: it's run by what's listed, and lists nothing of its own
    nightly = by["automation", "nightly"]
    assert nightly["off"] and nightly["uses"] == ["Job"] and nightly["replace_only"]
    helper = by["agent", "helper"]
    assert helper["never"] == ["lib:wrap:root", f"Catalogue {CAT}"]
    assert helper["uses"] == ["Extra", "Job"] and not helper["replace_only"]
    assert by["agent", "bot"]["behaviour"]
    assert by["dashboard", "board"]["manual"] == ["lib:job:root"]


def test_replace_turns_off_and_resets_what_here_runs_it(tmp_path):
    c = setup(tmp_path)
    done = c.post(
        "/api/import", json={"allow_untrusted": True, "data": theirs(), "conflict": "replace"}
    ).json()
    assert {(x["kind"], x["id"]) for x in done["here"]} >= {("automation", "nightly")}
    assert not c.get("/api/automations/nightly").json()["enabled"]
    assert approvals(c) == ["default", "default", NEVER]  # Current Time isn't what was replaced
    board = c.get("/api/dashboards/board").json()
    assert board["placements"][0]["update"] == "manual"
    assert c.get("/api/agents/bot").json()["behaviour"] == "lib:wrap:root"  # listed, and left


def test_keep_both_touches_only_what_takes_in_its_copies(tmp_path):
    c = setup(tmp_path)
    done = c.post(
        "/api/import", json={"allow_untrusted": True, "data": theirs(), "conflict": "keep_both"}
    ).json()
    assert [(x["kind"], x["id"]) for x in done["here"]] == [("agent", "helper")]
    assert c.get("/api/automations/nightly").json()["enabled"]
    assert approvals(c) == [NEVER, "default", NEVER]  # only the catalogue Extra is filed in
    assert c.get("/api/dashboards/board").json()["placements"][0]["update"] == "load"


def test_the_user_can_keep_them(tmp_path):
    c = setup(tmp_path)
    body = {"data": theirs(), "conflict": "replace", "keep_automations": True}
    done = c.post(
        "/api/import", json={"allow_untrusted": True, **body} | {"keep_approvals": True}
    ).json()
    assert {x["id"] for x in done["here"]} == {"nightly", "helper", "bot", "board"}
    assert c.get("/api/automations/nightly").json()["enabled"]
    assert approvals(c) == [NEVER, NEVER, NEVER]
    assert c.get("/api/dashboards/board").json()["placements"][0]["update"] == "load"
