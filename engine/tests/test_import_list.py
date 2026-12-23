"""The Imports list: each import but a backup recorded with its file and copies, its things'
states, and Reset, Remove and Forget (docs/library/sharing/importing.md#the-imports-list)."""

from __future__ import annotations

import json
from typing import Any

from helpers import changed, link, node, sock, state, uploaded
from test_import_export import client, doc, linking, run

from jig.sharing.kinds import JSON_VERSION


def package(**contents: Any) -> dict:
    return {"format": "jig.package", "version": JSON_VERSION, "contents": contents}


def things() -> dict:
    """A workflow, an agent, a prompt and an automation that's on."""
    auto = {"id": "nightly", "name": "Nightly", "enabled": True}
    auto |= {"run": {"workflow": "lib:calm:root"}, "triggers": [{"id": "t", "kind": "startup"}]}
    return package(
        workflows={"calm": doc("calm", "Calm")},
        agents={"helper": {"id": "helper", "name": "Helper", "tool_approval": "never"}},
        prompts={"hello": "---\nid: hello\nname: Hello\n---\nHello there.\n"},
        automations={"nightly": auto},
    )


def ok(res: Any) -> Any:
    assert res.status_code == 200, res.text
    return res.json()


def listed(c: Any) -> list[dict]:
    return ok(c.get("/api/imports"))["imports"]


def states(c: Any) -> dict[str, str]:
    return {t["ref"]: t["state"] for t in listed(c)[0]["things"]}


def test_an_import_is_listed_with_its_file_and_its_things_states(tmp_path):
    c = client(tmp_path)
    data = json.dumps(things()).encode()
    done = ok(
        c.post(
            "/api/import",
            json={"allow_untrusted": True, **uploaded(c, data), "name": "things.jig.json"},
        )
    )
    assert done["turned_off"] and done["reset"]
    [imp] = listed(c)
    assert imp["name"] == "things.jig.json"
    assert (
        imp["fingerprint"]
        == ok(c.post("/api/import/inspect", json={"text": data.decode()}))["fingerprint"]
    )
    assert (imp["conflict"], imp["keep_automations"], imp["keep_approvals"]) == (
        "ask",
        False,
        False,
    )
    assert imp["size"] > len(data)  # the file, and its things as they arrived
    folder = state(c).ops.paths.imports / imp["id"]
    assert (folder / "original.json").read_bytes() == data
    assert states(c) == {
        "prompts/hello": "unchanged",
        "workflows/calm": "unchanged",
        "agents/helper": "unchanged",
        "automations/nightly": "unchanged",
    }

    # Changed since, and removed.
    changed(c, "calm")
    ok(c.patch("/api/agents/helper", json={"greeting": "Changed"}))
    assert c.delete("/api/prompts/prompt:hello").status_code == 200
    got = states(c)
    assert got["workflows/calm"] == got["agents/helper"] == "changed"
    assert got["prompts/hello"] == "removed"

    # Reset one, then the rest: back as they arrived, Never Ask reset still.
    reset = ok(c.post(f"/api/imports/{imp['id']}/reset", json={"things": ["workflows/calm"]}))
    assert [t["id"] for t in reset["reset"]] == ["calm"]
    assert states(c)["workflows/calm"] == "unchanged"
    assert states(c)["agents/helper"] == "changed"
    ok(c.post(f"/api/imports/{imp['id']}/reset", json={}))
    assert set(states(c).values()) == {"unchanged"}
    assert ok(c.get("/api/agents/helper"))["tool_approval"] == "default"
    wrong = {"things": ["agents/nobody"]}
    assert c.post(f"/api/imports/{imp['id']}/reset", json=wrong).status_code == 400

    # Delete Everything empties the list.
    ok(c.post("/api/delete-everything", json={"confirm": "delete everything"}))
    assert listed(c) == []


def test_remove_deletes_what_it_added_and_puts_back_what_it_replaced(tmp_path):
    c = client(tmp_path)
    # A workflow here, which the package's replaces.
    ok(c.put("/api/workflows/calm", json=doc("calm", "Mine")))
    pkg = package(
        workflows={"calm": doc("calm", "Theirs"), "extra": doc("extra", "Extra")},
        catalogues=[{"id": "c-empty", "path": "Imported"}, {"id": "c-used", "path": "Used"}],
    )
    ok(c.post("/api/import", json={"allow_untrusted": True, "data": pkg, "conflict": "replace"}))
    [imp] = listed(c)
    assert {t["ref"]: t["replaced"] for t in imp["things"]} == {
        "workflows/calm": True,
        "workflows/extra": False,
    }
    # What would go missing: a workflow of the user's that links the one it added, and is
    # filed in a catalogue the import added.
    ok(c.put("/api/workflows/user", json=linking("user", "User", "extra")))
    ops = state(c).ops
    ops.set_catalogue("lib:user:root", "c-used")
    detail = ok(c.get(f"/api/imports/{imp['id']}"))
    users = {t["id"]: t["used_by"] for t in detail["things"]}
    assert users == {"calm": [], "extra": [{"kind": "workflow", "id": "user", "name": "User"}]}

    done = ok(c.delete(f"/api/imports/{imp['id']}"))
    assert [t["id"] for t in done["removed"]] == ["extra"]
    assert [t["id"] for t in done["put_back"]] == ["calm"]
    assert done["catalogues"] == ["c-empty"]
    assert c.get("/api/workflows/extra").status_code == 404
    assert ok(c.get("/api/workflows/calm"))["name"] == "Mine"
    assert {cat["id"] for cat in ops.library.catalogues()} == {"c-used"}
    assert listed(c) == []
    assert c.get(f"/api/imports/{imp['id']}").status_code == 404


def test_forget_keeps_the_things_and_backups_arent_listed(tmp_path):
    c = client(tmp_path)
    ok(c.post("/api/import", json={"allow_untrusted": True, "data": things()}))
    [imp] = listed(c)
    assert ok(c.post(f"/api/imports/{imp['id']}/forget"))["id"] == imp["id"]
    assert listed(c) == []
    assert ok(c.get("/api/workflows/calm"))["name"] == "Calm"
    assert not (state(c).ops.paths.imports / imp["id"]).exists()

    # Nothing new: nothing to list.
    ok(c.post("/api/import", json={"allow_untrusted": True, "data": things()}))
    assert listed(c) == []

    # A backup puts the user's own work back.
    backup = {**package(workflows={"other": doc("other", "Other")}), "kind": "backup"}
    ok(c.post("/api/import", json={"allow_untrusted": True, "data": backup}))
    assert listed(c) == []
    assert c.get("/api/imports/not-an-id").status_code == 400


def test_the_imports_list_nodes(tmp_path):
    c = client(tmp_path)
    ok(c.post("/api/import", json={"allow_untrusted": True, "data": things()}))
    [imp] = listed(c)
    changed(c, "calm")
    iid = imp["id"]

    def one(type_: str, values: dict, output: str, kind: str = "json") -> Any:
        d = doc(
            "w",
            "W",
            [node("n", type_, values=values)],
            [link("n", output, "out", "r")],
            [sock("r", kind, "R")],
        )
        got = run(c, d)["outputs"]
        assert "error" not in got, got
        return got["r"]

    assert len(one("sharing.list_imports", {}, "imports")) == 1
    [only] = one("sharing.list_imports", {"import_id": iid}, "imports")
    assert only["things"][0]["used_by"] == []
    reset = one("sharing.reset_import", {"import_id": iid, "things": "workflows/calm"}, "reset")
    assert [t["id"] for t in reset] == ["calm"]
    assert one("sharing.forget_import", {"import_id": iid}, "import_id", "string") == iid
    assert listed(c) == []
