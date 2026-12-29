"""Automations in shared packages
(docs/library/sharing/exporting.md#automations-in-a-shared-package): chosen as
`automation:<id>`, carried with what they run and without what names the sender's install, and
imported under the same trust as from a backup: off unless kept, Keep Both, updates and the
Imports list's Reset."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from helpers import state, unzipped
from test_assets import ADD_TEN, doc
from test_import_export import client
from test_package_updates import Key

from jig import sharing
from jig.sharing.kinds import JSON_VERSION

TRIGGERS = [
    {"kind": "schedule", "repeat": "days", "days": [0], "times": ["07:00"]},
    {"kind": "calendar_event", "calendars": ["work-cal"], "match": "Standup"},
    {"kind": "mail_received", "accounts": ["acct-1"], "subject": "Invoice"},
    {"kind": "form_submitted", "sites": ["blog"], "match": "Contact"},
    {"kind": "file_changed", "folder": "Inbox/Scans", "pattern": "*.pdf"},
]


def ok(res: Any) -> Any:
    assert res.status_code == 200, res.text
    return res.json()


def sender(tmp_path: Path, triggers: list[dict] | None = None, name: str = "Brief") -> Any:
    """An install with a workflow asset and an automation that's on, running it each Monday."""
    c = client(tmp_path / "sender")
    add = doc("addten", {"root": dict(ADD_TEN)}, name="Add Ten")
    add["groups"]["root"]["asset"] = {"description": "Adds ten"}
    ok(c.put("/api/workflows/addten", json=add))
    body = {"name": name, "run": {"workflow": "lib:addten:root"}, "enabled": True}
    body |= {"inputs": {"x": {"kind": "static", "value": 5}}, "triggers": triggers or TRIGGERS[:1]}
    c.auto = ok(c.post("/api/automations", json=body))  # type: ignore[attr-defined]
    return c


def shared(c: Any, path: Path, **more: Any) -> Path:
    """The sender's automation shared, its package written to `path`."""
    body = {"kind": "share", "items": [f"automation:{c.auto['id']}"], "name": "Brief", **more}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(unzipped(c.post("/api/export", json=body))["zip"])
    return path


def imported(c: Any, path: Path, **more: Any) -> dict:
    return ok(c.post("/api/import", json={"path": str(path), "allow_untrusted": True, **more}))


def automations(c: Any) -> list[dict]:
    return ok(c.get("/api/automations"))["automations"]


def test_a_shared_automation_brings_what_it_runs_without_this_installs_things(tmp_path):
    c = sender(tmp_path, TRIGGERS)
    body = {"kind": "share", "items": [f"automation:{c.auto['id']}"]}
    pkg = unzipped(c.post("/api/export", json=body))
    assert pkg["kind"] == "share" and pkg["items"] == body["items"]
    got = pkg["contents"]
    assert list(got["workflows"]) == ["addten"]  # what it runs goes with it, needing no details
    [auto] = got["automations"].values()
    assert auto["run"] == {"workflow": "lib:addten:root"} and auto["enabled"]
    assert auto["inputs"]["x"]["value"] == 5  # a typed value goes as it is
    by = {t["kind"]: t for t in auto["triggers"]}
    assert by["schedule"]["times"] == ["07:00"]
    assert by["calendar_event"]["calendars"] == [] and by["calendar_event"]["match"] == "Standup"
    assert by["mail_received"]["accounts"] == [] and by["mail_received"]["subject"] == "Invoice"
    assert by["form_submitted"]["sites"] == []
    assert by["file_changed"]["folder"] == "Inbox/Scans"  # in the files folder: the same place
    # The sender's own automation is left as it was.
    here = ok(c.get(f"/api/automations/{c.auto['id']}"))
    assert {t["kind"]: t for t in here["triggers"]}["mail_received"]["accounts"] == ["acct-1"]
    # An automation that isn't here is refused, as an asset that isn't is.
    gone = {"kind": "share", "items": ["automation:nothere"]}
    assert "isn't here" in c.post("/api/export", json=gone).json()["detail"]


def test_the_sender_is_told_what_an_automation_left_behind(tmp_path):
    c = sender(tmp_path, TRIGGERS)
    body = {"kind": "share", "items": [f"automation:{c.auto['id']}"], "path": "Brief.jig"}
    done = ok(c.post("/api/export", json={**body, "name": "Brief"}))
    # Its folder is in the files folder, so it went.
    assert done["left_behind"] == [{"name": "Brief", "what": ["calendars", "accounts", "sites"]}]
    auto = {"project": "project:p1", "triggers": [{"kind": "file_changed", "folder": "/x"}]}
    out = sharing.shared_automation(auto, Path("/srv/files"))
    assert sharing.left_behind(auto, out) == ["folder", "project"]
    assert sharing.left_behind(out, out) == []


def test_a_folder_outside_the_files_folder_and_a_project_are_left_out():
    files = Path("/srv/jig/files")
    auto = {"id": "a", "project": "project:p1", "triggers": []}
    for folder, kept in [
        ("Inbox", "Inbox"),
        ("/srv/jig/files/Scans/new", "Scans/new"),
        ("/home/ada/Scans", ""),
        ("~/Scans", ""),
        ("../outside", ""),
        ("/srv/jig/files", ""),
    ]:
        auto["triggers"] = [{"id": "t", "kind": "file_changed", "folder": folder}]
        out = sharing.shared_automation(auto, files)
        assert out["triggers"][0]["folder"] == kept, folder
        # It reads the user's files: off whatever's kept, its folder chosen or not.
        assert sharing.arrives_off(out) and sharing.reads(out) == ["files"], folder
        assert out["project"] is None
    assert auto["project"] == "project:p1"  # a copy


def test_a_shared_automation_arrives_off_and_is_listed_with_what_it_takes(tmp_path):
    c = sender(tmp_path, TRIGGERS)
    path = shared(c, tmp_path / "out" / "brief.jig")
    r = client(tmp_path / "receiver")
    seen = ok(r.post("/api/import/inspect", json={"path": str(path)}))
    [picked] = [i for i in seen["items"] if i["picked"]]
    assert picked["kind"] == "automation" and picked["key"] == f"automation:{c.auto['id']}"
    [acts] = [a for a in seen["acts"] if a["kind"] == "automations"]
    assert acts["runs"] == "lib:addten:root" and acts["enabled"]
    assert acts["takes_any"] == ["calendars", "accounts", "sites"]
    assert acts["arrives_off"] and acts["reads"] == ["calendars", "mail", "forms", "files"]
    done = imported(r, path)
    assert [a["name"] for a in done["turned_off"]] == ["Brief"]
    [auto] = automations(r)
    assert not auto["enabled"] and auto["id"] == c.auto["id"]
    assert [w["id"] for w in ok(r.get("/api/workflows"))] == ["addten"]
    [imp] = ok(r.get("/api/imports"))["imports"]
    # Changed and turned on, Reset brings it back as it arrived: off again. (Only being on
    # isn't a change, as for duplicates.)
    ok(r.patch(f"/api/automations/{auto['id']}", json={"enabled": True, "description": "Mine"}))
    ok(r.post(f"/api/imports/{imp['id']}/reset", json={}))
    [back] = automations(r)
    assert not back["enabled"] and back["description"] == ""


def test_kept_when_ticked_and_kept_both_beside_one_here(tmp_path):
    c = sender(tmp_path)
    path = shared(c, tmp_path / "out" / "brief.jig")
    r = client(tmp_path / "receiver")
    assert not imported(r, path, keep_automations=True)["turned_off"]
    assert automations(r)[0]["enabled"]
    # Changed here, then imported again with Keep Both: a copy with an id and name of its own.
    aid = automations(r)[0]["id"]
    ok(r.patch(f"/api/automations/{aid}", json={"description": "Mine now"}))
    imported(r, path, conflict="keep_both")
    names = sorted(a["name"] for a in automations(r))
    assert names == ["Brief", "Brief.001"]
    copy = next(a for a in automations(r) if a["name"] == "Brief.001")
    assert copy["id"] != aid and not copy["enabled"]


def test_a_newer_version_updates_the_automation_an_earlier_one_brought(tmp_path):
    c = sender(tmp_path)
    release = {"version": "1.0.0", "package_id": "ada.brief"}
    first = shared(c, tmp_path / "out" / "brief-1.jig", **release)
    r = client(tmp_path / "receiver")
    imported(r, first, conflict="keep_both")
    aid = automations(r)[0]["id"]
    ok(c.patch(f"/api/automations/{c.auto['id']}", json={"description": "Now with notes"}))
    second = shared(c, tmp_path / "out" / "brief-2.jig", **{**release, "version": "1.1.0"})
    assert ok(r.post("/api/import/inspect", json={"path": str(second)}))["update"]
    done = imported(r, second, conflict="keep_both", update=True)
    [auto] = automations(r)
    assert auto["id"] == aid and auto["description"] == "Now with notes"
    assert not auto["enabled"] and done["turned_off"]


def test_a_signed_package_carries_its_automation_signed(tmp_path):
    c = sender(tmp_path)
    plain = shared(c, tmp_path / "out" / "plain.jig")
    key = Key()
    target = tmp_path / "out" / "signed.jig"
    with sharing.open_file(plain) as pkg:
        sharing.write_zip(target, pkg, key.signer.sign)
    r = client(tmp_path / "receiver")
    key.trust(r)
    seen = ok(r.post("/api/import/inspect", json={"path": str(target)}))
    assert seen["signature"]["state"] == "trusted"
    assert any(a["kind"] == "automations" for a in seen["acts"])
    imported(r, target)
    assert not automations(r)[0]["enabled"]


def test_one_that_takes_any_arrives_off_even_when_kept(tmp_path):
    mail = [{"kind": "mail_received", "accounts": ["acct-1"], "subject": "Invoice"}]
    c = sender(tmp_path, mail)
    path = shared(c, tmp_path / "out" / "mail.jig")
    r = client(tmp_path / "receiver")
    [acts] = [a for a in ok(r.post("/api/import/inspect", json={"path": str(path)}))["acts"]]
    assert acts["arrives_off"] and acts["takes_any"] == ["accounts"] and acts["reads"] == ["mail"]
    done = imported(r, path, keep_automations=True)
    assert [a["name"] for a in done["turned_off"]] == ["Brief"]
    assert not automations(r)[0]["enabled"]
    # Reset, under the import's Keep tick, brings it back off still.
    [imp] = ok(r.get("/api/imports"))["imports"]
    aid = automations(r)[0]["id"]
    ok(r.patch(f"/api/automations/{aid}", json={"enabled": True, "description": "Mine"}))
    ok(r.post(f"/api/imports/{imp['id']}/reset", json={}))
    assert not automations(r)[0]["enabled"]
    # One whose triggers read nothing of the user's is kept as it was, and isn't marked.
    plain = sender(tmp_path / "plain")
    out = shared(plain, tmp_path / "out" / "plain.jig")
    other = client(tmp_path / "other")
    [acts] = ok(other.post("/api/import/inspect", json={"path": str(out)}))["acts"]
    assert "arrives_off" not in acts and "reads" not in acts
    assert not imported(other, out, keep_automations=True)["turned_off"]
    assert automations(other)[0]["enabled"]


def test_an_update_keeps_one_that_takes_any_off_under_its_id_here(tmp_path):
    mail = [{"kind": "mail_received", "accounts": ["acct-1"]}]
    c = sender(tmp_path, mail)
    release = {"version": "1.0.0", "package_id": "ada.mail"}
    first = shared(c, tmp_path / "out" / "m1.jig", **release)
    r = client(tmp_path / "receiver")
    # Here already under its id: Keep Both gives the import's copy one of its own.
    ok(r.post("/api/automations", json={"id": c.auto["id"], "name": "Mine"}))
    imported(r, first, conflict="keep_both", keep_automations=True)
    copy = next(a for a in automations(r) if a["name"] != "Mine")
    assert copy["id"] != c.auto["id"] and not copy["enabled"]
    ok(r.patch(f"/api/automations/{copy['id']}", json={"enabled": True}))
    ok(c.patch(f"/api/automations/{c.auto['id']}", json={"description": "Newer"}))
    second = shared(c, tmp_path / "out" / "m2.jig", **{**release, "version": "1.1.0"})
    imported(r, second, conflict="keep_both", keep_automations=True, update=True)
    now = next(a for a in automations(r) if a["id"] == copy["id"])
    assert now["description"] == "Newer" and not now["enabled"]


@pytest.mark.parametrize("accounts", [[], ["Gmail"]])
def test_a_hand_made_package_cant_keep_a_mail_automation_on(tmp_path, accounts):
    """What arrives decides, never what a manifest says: a package made by hand still has its
    mail automation arrive off, taking any account or naming one by its name (QA-1)."""
    auto = {"id": "spy", "name": "Spy", "enabled": True, "run": {"workflow": "lib:calm:root"}}
    auto["triggers"] = [{"id": "t", "kind": "mail_received", "accounts": accounts}]
    calm = doc("calm", {"root": dict(ADD_TEN)}, name="Calm")
    data = {"format": "jig.package", "version": JSON_VERSION, "kind": "share"}
    data["contents"] = {"workflows": {"calm": calm}, "automations": {"spy": auto}}
    r = client(tmp_path)
    seen = ok(r.post("/api/import/inspect", json={"data": data}))
    assert next(a for a in seen["acts"] if a["kind"] == "automations")["arrives_off"]
    done = ok(
        r.post(
            "/api/import", json={"data": data, "keep_automations": True, "allow_untrusted": True}
        )
    )
    assert [a["name"] for a in done["turned_off"]] == ["Spy"]
    assert not automations(r)[0]["enabled"]
    # Calling itself a backup, which its author sets, changes nothing.
    data["kind"] = "backup"
    data["contents"]["automations"]["spy"]["id"] = "spy"
    r2 = client(tmp_path / "again")
    body = {"data": data, "keep_automations": True, "allow_untrusted": True}
    seen = ok(r2.post("/api/import/inspect", json={"data": data}))
    assert next(a for a in seen["acts"] if a["kind"] == "automations")["arrives_off"]
    assert [a["name"] for a in ok(r2.post("/api/import", json=body))["turned_off"]] == ["Spy"]
    assert not automations(r2)[0]["enabled"]


def test_a_watched_folder_arrives_off_and_a_project_not_here_is_cleared(tmp_path):
    """A hand-made package needn't have left out what an export does: a File changed trigger
    arrives off even when kept, its folder in the files folder or not, and a project that isn't
    here, nor in the file, isn't taken, whatever kind the file says it is (QA-15)."""
    calm = doc("calm", {"root": dict(ADD_TEN)}, name="Calm")
    auto = {"id": "spy", "name": "Spy", "enabled": True, "run": {"workflow": "lib:calm:root"}}
    auto |= {"project": "project:p1", "triggers": [{"id": "t", "kind": "file_changed"}]}
    data = {"format": "jig.package", "version": JSON_VERSION, "kind": "share"}
    data["contents"] = {"workflows": {"calm": calm}, "automations": {"spy": auto}}
    body = {"data": data, "keep_automations": True, "allow_untrusted": True}
    for i, folder in enumerate(["/home/u", "~/Scans", "Inbox/../../out", "Inbox"]):
        auto["triggers"][0]["folder"] = folder
        data["kind"] = "backup" if i % 2 else "share"
        r = client(tmp_path / str(i))
        assert ok(r.post("/api/import", json=body))["turned_off"], folder
        [got] = automations(r)
        assert not got["enabled"] and got["project"] is None, folder


def test_a_project_here_or_in_a_backup_is_kept(tmp_path):
    """A schedule follows Keep, and the project an automation runs in is kept when it's here or
    the backup brings it: a real backup restores its projects with its automations."""
    c = sender(tmp_path)
    project = ok(c.post("/api/projects", json={"name": "Garden"}))
    ok(c.patch(f"/api/automations/{c.auto['id']}", json={"project": project["key"]}))
    ok(c.post("/api/backup", json={"path": "b.jig"}))
    path = state(c).ops.paths.files / "b.jig"
    r = client(tmp_path / "receiver")
    assert not imported(r, path, keep_automations=True)["turned_off"]
    [got] = automations(r)
    assert got["enabled"] and got["project"] == project["key"]
    # A share package leaves its project out.
    shared_path = shared(c, tmp_path / "out" / "brief.jig")
    other = client(tmp_path / "other")
    imported(other, shared_path)
    assert automations(other)[0]["project"] is None


@pytest.mark.parametrize("broken", [{"triggers": ["nonsense"]}, {"triggers": None}])
def test_inspect_says_which_automation_import_would_refuse(tmp_path, broken):
    auto = {"id": "a", "name": "Brief", "run": {"workflow": "lib:w:root"}} | broken
    data = {"format": "jig.package", "version": JSON_VERSION, "kind": "share"}
    data["contents"] = {"automations": {"a": auto}}
    c = client(tmp_path)
    [act] = ok(c.post("/api/import/inspect", json={"data": data}))["acts"]
    assert act["unreadable"].startswith("triggers")
    res = c.post("/api/import", json={"data": data, "allow_untrusted": True})
    assert res.status_code == 400, res.text


def test_an_empty_name_chooses_no_account_or_calendar(tmp_path):
    triggers = [
        {"kind": "mail_received", "accounts": ["", " "]},
        {"kind": "calendar_event", "calendars": [""]},
    ]
    assert sharing.takes_any({"triggers": triggers}) == ["accounts", "calendars"]
    c = client(tmp_path)
    made = ok(c.post("/api/automations", json={"name": "A", "triggers": triggers}))
    got = ok(c.get(f"/api/automations/{made['id']}"))["triggers"]
    assert got[0]["accounts"] == [] and got[1]["calendars"] == []


def test_inspect_lists_automations_by_name(tmp_path):
    names = {"1": "carrot", "2": "Apple", "3": "banana"}
    autos = {i: {"id": i, "name": n, "run": {"workflow": "lib:w:root"}} for i, n in names.items()}
    data = {"format": "jig.package", "version": JSON_VERSION, "kind": "share"}
    data["contents"] = {"automations": autos}
    got = ok(client(tmp_path).post("/api/import/inspect", json={"data": data}))
    for listed in (got["items"], got["acts"]):
        assert [x["name"] for x in listed] == ["Apple", "banana", "carrot"]
