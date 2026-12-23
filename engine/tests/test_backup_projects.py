"""Projects and collections in a backup, their variables left behind
(docs/library/sharing/importing.md#what-only-a-backup-carries)."""

import io
import json
import zipfile

from helpers import state
from test_agents import client, make_agent
from test_backups import ok, restore
from test_package_zips import make_zip


def test_a_backup_carries_projects_and_collections_without_their_variables(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    with client(old) as c:
        agent = make_agent(c)
        p = ok(c.post("/api/projects", json={"name": "Garden"}))
        bin_ = ok(c.post("/api/projects", json={"name": "Beds", "type": "collection"}))
        ok(c.patch(f"/api/projects/{bin_['id']}", json={"parents": [p["key"]]}))
        ok(c.post(f"/api/projects/{bin_['id']}/items", json={"keys": [agent["key"]]}))
        ok(c.put(f"/api/environment/GREETING?project={p['key']}", json={"value": "hi"}))
        ok(c.post("/api/backup", json={"path": "b.jig"}))
        written = (old / "files" / "b.jig").read_bytes()
        assert b"GREETING" not in written

    with client(new) as c:
        (new / "files").mkdir(parents=True, exist_ok=True)
        (new / "files" / "b.jig").write_bytes(written)
        assert ok(c.post("/api/import/inspect", json={"path": "b.jig"}))["projects"] == 2
        got = ok(restore(c, {"path": "b.jig"}))
        assert {x["name"] for x in got["imported"]["projects"]} == {"Garden", "Beds"}
        here = ok(c.get(f"/api/projects/{bin_['id']}"))
        assert here["parents"] == [p["key"]] and here["keys"] == [agent["key"]]
        assert ok(c.get(f"/api/projects/{p['id']}"))["keys"] == [agent["key"]]
        assert ok(c.get(f"/api/projects/{p['id']}"))["settings"]["variables"] == []

        # Again, with both changed since: a clash, counted as one; Keep Both makes them again,
        # the collection in the copy.
        for x in (p, bin_):
            ok(c.patch(f"/api/projects/{x['id']}", json={"name": x["name"] + " 2"}))
        asked = ok(restore(c, {"path": "b.jig"}))
        assert {"kind": "project", "id": "*", "name": "2 projects"} in asked["conflicts"]
        ok(restore(c, {"path": "b.jig", "conflict": "skip"}))
        assert len(ok(c.get("/api/projects"))["projects"]) == 1
        ok(restore(c, {"path": "b.jig", "conflict": "keep_both"}))
        tops = ok(c.get("/api/projects"))["projects"]
        assert len(tops) == 2
        copy = next(x for x in tops if x["id"] != p["id"])
        bins = ok(c.get("/api/projects?kind=collection"))["projects"]
        assert sorted(b["parents"][0] for b in bins) == sorted([p["key"], copy["key"]])


def test_a_backups_project_variables_stay_behind_on_import(tmp_path):
    """One written into a backup by hand isn't restored either, nor its marks (QA-10)."""
    old, new = tmp_path / "old", tmp_path / "new"
    with client(old) as c:
        p = ok(c.post("/api/projects", json={"name": "Garden"}))
        ok(c.post("/api/backup", json={"path": "b.jig"}))
        written = (old / "files" / "b.jig").read_bytes()
    hostile = {"JIG_TOOL_APPROVAL": "never", "PATH": "/tmp/evil", "LD_PRELOAD": "/tmp/e.so"}
    with zipfile.ZipFile(io.BytesIO(written)) as src:
        inside = {n: src.read(n) for n in src.namelist()}
    manifest = json.loads(inside.pop("manifest.json"))
    name = f"projects/{p['id']}.json"
    held = json.loads(inside[name])
    held["settings"]["environment"] = hostile
    held["settings"]["secret_variables"] = ["PATH"]
    inside[name] = json.dumps(held).encode()
    manifest.pop("entries")
    out = make_zip(tmp_path / "b.jig", inside, **manifest)

    with client(new) as c:
        (new / "files").mkdir(parents=True, exist_ok=True)
        (new / "files" / "b.jig").write_bytes(out.read_bytes())
        ok(restore(c, {"path": "b.jig"}))
        assert ok(c.get(f"/api/projects/{p['id']}"))["settings"]["variables"] == []
        listed = ok(c.get(f"/api/environment?project={p['key']}"))["variables"]
        assert not [v for v in listed if v["name"] in hostile and v.get("source") == "project"]
        with state(c).ops.scoped(p["key"]):
            assert state(c).ops.settings().tool_approval == "ask"
            assert state(c).ops.environ().get("LD_PRELOAD") is None


def test_restoring_a_backup_on_the_install_that_made_it_leaves_its_projects_as_they_are(tmp_path):
    with client(tmp_path / "home") as c:
        p = ok(c.post("/api/projects", json={"name": "Proj X"}))
        ok(c.post("/api/backup", json={"path": "b.jig"}))
        assert ok(c.post("/api/import/inspect", json={"path": "b.jig"}))["conflicts"] == []
        got = ok(restore(c, {"path": "b.jig", "conflict": "keep_both"}))
        assert "projects" not in got["imported"]
        assert [x["id"] for x in ok(c.get("/api/projects"))["projects"]] == [p["id"]]
        # Changed since, it's a clash again.
        ok(c.patch(f"/api/projects/{p['id']}", json={"name": "Proj Y"}))
        asked = ok(restore(c, {"path": "b.jig"}))
        assert {"kind": "project", "id": "*", "name": "1 project"} in asked["conflicts"]
