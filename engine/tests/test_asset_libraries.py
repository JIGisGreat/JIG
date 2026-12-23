"""Asset libraries (docs/library/assets.md#asset-libraries): folders and packages of assets set in
Preferences, read only, linked from by their own keys and appended from."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

from helpers import IN, OUT, link, node, sock
from test_agents import client, wait_run
from test_assets import ADD_TEN, doc, grp, run, save
from test_package_updates import Key

from jig import sharing

PROMPT = "---\nid: greet\nname: Greet\ncatalogue: cat-text\n---\nHello, {who}!\n"


def ok(res):
    assert res.status_code == 200, res.text
    return res.json()


def library(folder: Path) -> Path:
    """A library laid out as a data folder: Add Ten, a workflow that links it (as a key of this
    folder's), a prompt, and the catalogues they're filed in."""
    (folder / "workflows").mkdir(parents=True)
    (folder / "prompts").mkdir()
    asset = {**ADD_TEN["asset"], "catalogue": "cat-m"}
    add = doc("add-ten", {"root": {**ADD_TEN, "asset": asset}})
    uses = doc(
        "uses",
        {
            "root": grp(
                [IN, node("g", "core.group", group="lib:add-ten:root"), OUT],
                [link("in", "x", "g", "x"), link("g", "y", "out", "y")],
                inputs=[sock("x", "float", "X", 1)],
                outputs=[sock("y", "float", "Y")],
                name="Uses",
                asset={"description": "Adds ten, through Add Ten"},
            ),
            "lib:add-ten:root": {
                **grp([], [], name="Add Ten"),
                "link": {"workflow": "add-ten", "group": "root"},
            },
        },
        "Uses",
    )
    for d in (add, uses):
        (folder / "workflows" / f"{d['id']}.json").write_text(json.dumps(d))
    (folder / "prompts" / "greet.md").write_text(PROMPT)
    cats = [{"id": "cat-m", "path": "Maths"}, {"id": "cat-text", "path": "Text/Greetings"}]
    (folder / "catalogues.json").write_text(json.dumps({"catalogues": cats}))
    return folder


def linking(key: str, x: float) -> dict:
    """A workflow with an instance of `key`, linked, given X."""
    root = grp(
        [node("g", "core.group", group=key, values={"x": x}), OUT],
        [link("g", "y", "out", "y")],
        outputs=[sock("y", "float", "Y")],
    )
    return doc("here", {"root": root, key: {**grp([], [], name="?"), "link": {}}})


def test_a_folder_is_a_library_listed_linked_and_read_only(tmp_path):
    lib = library(tmp_path / "shared")
    with client(tmp_path) as c:
        made = ok(c.post("/api/asset-libraries", json={"name": "Shared", "path": str(lib)}))
        assert made["id"] == "shared"
        got = ok(c.get("/api/asset-libraries"))
        assert [x["id"] for x in got["libraries"]] == ["essentials", "shared"]
        assert got["libraries"][1]["found"] and got["libraries"][1]["count"] == 3
        by_key = {a["key"]: a for a in got["assets"]}
        assert by_key["lib@shared:add-ten:root"]["catalogue_path"] == "Maths"
        assert by_key["lib@shared:uses:root"]["library"] == "shared"
        greet = by_key["prompt@shared:greet"]
        assert greet["catalogue_path"] == "Text/Greetings" and greet["interface"]["inputs"]

        # Linked by its key: what it links inside is the library's own.
        out = run(c, linking("lib@shared:uses:root", 5))
        assert out["status"] == "succeeded", out
        assert out["outputs"]["y"] == 15
        links = ok(c.post("/api/links", json={"keys": ["lib@shared:uses:root"], "workflow": "x"}))
        assert links["groups"]["lib@shared:uses:root"]["link"] == {
            "workflow": "uses",
            "group": "root",
            "library": "shared",
        }
        assert "lib@shared:add-ten:root" in links["groups"]

        # Gone from its folder, it's missing, and so is a library removed.
        assert c.delete("/api/asset-libraries/essentials").status_code == 400
        ok(c.delete("/api/asset-libraries/shared"))
        assert run(c, linking("lib@shared:uses:root", 5)).get("status") != "succeeded"
        assert c.patch("/api/asset-libraries/shared", json={"name": "X"}).status_code == 404


def test_a_library_group_runs_by_its_key_with_what_it_links_in_its_library(tmp_path):
    """E117: `runnable`'s library path, the key alone: the group is the root, and the group of
    its own library it links is a link entry the run resolves."""
    lib = library(tmp_path / "shared")
    key = "lib@shared:uses:root"
    with client(tmp_path) as c:
        ok(c.post("/api/asset-libraries", json={"name": "Shared", "path": str(lib)}))
        got = ok(c.post("/api/run", json={"key": key, "inputs": {"X": 5}}))
        assert got["ok"], got
        events = wait_run(c, got["run"])
        assert events[-1]["status"] == "succeeded", events
        result = next(e for e in events if e["type"] == "result")
        assert result["outputs"]["y"] == 15

        # A workflow and a key together, or neither, isn't a request.
        wf = c.get("/api/workflows/uses").json()
        both = c.post("/api/run", json={"key": key, "workflow": wf})
        assert both.status_code == 422, both.text
        assert c.post("/api/run", json={}).status_code == 422
        assert c.post("/api/run", json={"key": "lib@shared:gone:root"}).status_code == 404

        # Another caller of `runnable`, a target's description: its name and inputs by key.
        target = ok(c.get(f"/api/targets/{key}"))
        assert target["name"] == "Uses" and [i["name"] for i in target["inputs"]] == ["X"]
        assert c.get("/api/targets/lib@shared:gone:root").json()["missing"]


def test_append_copies_it_in_with_what_it_uses(tmp_path):
    lib = library(tmp_path / "shared")
    with client(tmp_path) as c:
        ok(c.post("/api/asset-libraries", json={"name": "Shared", "path": str(lib)}))
        got = ok(c.post("/api/asset-libraries/append", json={"key": "lib@shared:uses:root"}))
        assert got["key"] == "lib:uses:root"
        assert {w["id"] for w in c.get("/api/workflows").json()} >= {"uses", "add-ten"}
        cats = {x["path"] for x in ok(c.get("/api/assets"))["catalogues"]}
        assert "Maths" in cats
        assert run(c, linking("lib:uses:root", 1))["outputs"]["y"] == 11

        # Here as it is: used as it is. Changed here: kept as well, under a new id.
        again = ok(c.post("/api/asset-libraries/append", json={"key": "lib@shared:uses:root"}))
        assert again["key"] == "lib:uses:root"
        mine = c.get("/api/workflows/uses").json()
        save(c, {**mine, "name": "Mine"})
        third = ok(c.post("/api/asset-libraries/append", json={"key": "lib@shared:uses:root"}))
        assert third["key"] != "lib:uses:root" and third["key"].endswith(":root")
        prompt = ok(c.post("/api/asset-libraries/append", json={"key": "prompt@shared:greet"}))
        assert prompt["key"] == "prompt:greet"
        bad = c.post("/api/asset-libraries/append", json={"key": "prompt@shared:nope"})
        assert bad.status_code == 404


def greetings(target: Path, key: Key | None = None, pid: str = "greet") -> Path:
    """A package of the Greet prompt (under another id with `pid`), signed by `key`."""
    contents = sharing.empty_contents()
    contents["prompts"][pid] = PROMPT.replace("id: greet", f"id: {pid}")
    contents["catalogues"] = [{"id": "cat-text", "path": "Text/Greetings"}]
    pkg = sharing.Package(sharing.PACKAGE, {"format": sharing.PACKAGE, "version": 3}, contents)
    sharing.write_zip(target, pkg, key.signer.sign if key else None)
    return target


def tamper(signed: Path, target: Path, pid: str = "greet") -> Path:
    """A signed package with an entry changed, and the manifest's list with it: its signature
    broken."""
    with zipfile.ZipFile(signed) as z, zipfile.ZipFile(target, "w") as out:
        was = z.read(f"prompts/{pid}.md")
        now = was.replace(b"Hello", b"Howdy")
        sha = [hashlib.sha256(x).hexdigest().encode() for x in (was, now)]
        for info in z.infolist():
            out.writestr(info, z.read(info).replace(was, now).replace(sha[0], sha[1]))
    return target


def test_a_package_is_a_library_and_the_nodes_work(tmp_path):
    key = Key()
    greetings(tmp_path / "files" / "greetings.jig", key)
    with client(tmp_path) as c:
        key.trust(c)

        def ran(type_: str, values: dict, out: str) -> str:
            g = grp(
                [node("n", type_, values=values), OUT],
                [link("n", out, "out", "v")],
                outputs=[sock("v", "string")],
            )
            got = run(c, doc("r", {"root": g}))
            assert got["status"] == "succeeded", got
            return got["outputs"]["v"]

        assert ran("assets.add_library", {"path": "greetings.jig"}, "library") == "greetings"
        assert ran("assets.append", {"asset": "prompt@greetings:greet"}, "key") == "prompt:greet"
        listed = ok(c.get("/api/asset-libraries"))
        assert any(a["key"] == "prompt@greetings:greet" for a in listed["assets"])


def test_a_library_of_packages_needs_a_trusted_signer_unless_the_user_says(tmp_path):
    """Its workflows run as they are, without an import, so a node adds one only when a trusted
    signer signed its packages; the editor asks first (docs/library/assets.md#asset-libraries)."""
    files = tmp_path / "files"
    unsigned = greetings(files / "plain.jig")
    ada = Key()
    folder = files / "shelf"
    greetings(folder / "signed.jig", ada)
    greetings(folder / "other.jig")
    with client(tmp_path) as c:
        g = grp(
            [node("n", "assets.add_library", values={"path": "plain.jig"}), OUT],
            [link("n", "library", "out", "v")],
            outputs=[sock("v", "string")],
        )
        got = run(c, doc("r", {"root": g}))
        assert got["status"] == "failed" and "trusted signer" in json.dumps(got)
        r = c.post("/api/asset-libraries", json={"path": str(unsigned)})
        assert r.status_code == 409, r.text
        refused = r.json()["detail"]
        assert refused["code"] == "untrusted"
        assert [p["file"] for p in refused["packages"]] == ["plain.jig"]
        assert refused["packages"][0]["signature"]["state"] == "unsigned"
        made = ok(
            c.post("/api/asset-libraries", json={"path": str(unsigned), "allow_untrusted": True})
        )
        assert made["path"] == str(unsigned)

        # A folder's packages are each checked: the one unknown signer's and the unsigned one.
        r = c.post("/api/asset-libraries", json={"name": "Shelf", "path": str(folder)})
        states = {p["file"]: p["signature"]["state"] for p in r.json()["detail"]["packages"]}
        assert states == {"other.jig": "unsigned", "signed.jig": "unknown"}
        ada.trust(c)
        r = c.post("/api/asset-libraries", json={"name": "Shelf", "path": str(folder)})
        assert [p["file"] for p in r.json()["detail"]["packages"]] == ["other.jig"]
        # Pointing a library elsewhere is checked the same way.
        lid = made["id"]
        r = c.patch(f"/api/asset-libraries/{lid}", json={"path": str(folder)})
        assert r.status_code == 409
        ok(
            c.patch(
                f"/api/asset-libraries/{lid}", json={"path": str(folder), "allow_untrusted": True}
            )
        )

        # A path that isn't there is refused, as adding refuses one, so nothing put there later
        # is read unchecked; by the node too. Renaming alone needs no path.
        missing = files / "later.jig"
        r = c.patch(f"/api/asset-libraries/{lid}", json={"path": str(missing)})
        assert r.status_code == 404 and "nothing at" in r.text
        values = {"library": lid, "path": "later.jig"}
        g = grp(
            [node("n", "assets.change_library", values=values), OUT],
            [link("n", "library_out", "out", "v")],
            outputs=[sock("v", "string")],
        )
        got = run(c, doc("r", {"root": g}))
        assert got["status"] == "failed" and "nothing at" in json.dumps(got)
        assert ok(c.patch(f"/api/asset-libraries/{lid}", json={"name": "Renamed"}))["name"]
        shelf = next(x for x in ok(c.get("/api/asset-libraries"))["libraries"] if x["id"] == lid)
        assert shelf["path"] == str(folder)

        # A broken signature is never added: an entry changed, and the manifest with it.
        broken = tamper(folder / "signed.jig", files / "broken.jig")
        r = c.post("/api/asset-libraries", json={"path": str(broken), "allow_untrusted": True})
        assert r.status_code == 400 and "broken" in r.text


def test_a_library_is_read_again_when_any_file_in_it_changes(tmp_path):
    """Its listing is made once and kept, and a change anywhere in it, a skill's file levels down
    too, has it read again (H47)."""
    from jig.asset_libraries import Shelves

    lib = library(tmp_path / "shared")
    deep = lib / "skills" / "tidy" / "scripts" / "lib"
    deep.mkdir(parents=True)
    (lib / "skills" / "tidy" / "SKILL.md").write_text("---\nname: tidy\ndescription: Tidy\n---\n")
    (deep / "run.py").write_text("print(1)\n")
    settings = tmp_path / "settings.json"
    settings.write_text(json.dumps({"libraries": [{"id": "shared", "path": str(lib)}]}))
    shelves = Shelves(settings, tmp_path / "none")
    first = shelves.shelf("shared")
    assert first is not None and first.read("skills/tidy/scripts/lib/run.py") == b"print(1)\n"
    assert shelves.shelf("shared") is first
    (deep / "run.py").write_text("print(22)\n")
    second = shelves.shelf("shared")
    assert second is not first and second is not None
    assert second.read("skills/tidy/scripts/lib/run.py") == b"print(22)\n"

    with client(tmp_path / "app") as c:
        ok(c.post("/api/asset-libraries", json={"name": "Shared", "path": str(lib)}))
        names = {a["name"] for a in ok(c.get("/api/asset-libraries"))["assets"]}
        assert "Greet" in names
        (lib / "prompts" / "greet.md").write_text(PROMPT.replace("name: Greet", "name: Hello"))
        names = {a["name"] for a in ok(c.get("/api/asset-libraries"))["assets"]}
        assert "Hello" in names and "Greet" not in names


def held(c, lid: str) -> tuple[set[str], dict[str, str]]:
    """A library's prompts as listed, and the packages in it not read, with their states."""
    got = ok(c.get("/api/asset-libraries"))
    shelf = next(x for x in got["libraries"] if x["id"] == lid)
    keys = {a["id"] for a in got["assets"] if a["library"] == lid}
    states = {h["file"]: h["signature"]["state"] for h in shelf["held"]}
    assert all(f"{f} isn't read" in "\n".join(shelf["problems"]) for f in states)
    return keys, states


def test_a_librarys_packages_are_checked_whenever_theyre_read(tmp_path):
    """Not only when it's added: a package dropped in later, or one replaced in place, is held to
    a trusted signer or the user's allowance, by its fingerprint (finding d368)."""
    files = tmp_path / "files"
    ada = Key()
    folder = files / "shelf"
    greetings(folder / "signed.jig", ada)
    single = greetings(files / "one.jig", ada, "solo")
    with client(tmp_path) as c:
        ada.trust(c)
        shelf = ok(c.post("/api/asset-libraries", json={"name": "Shelf", "path": str(folder)}))
        one = ok(c.post("/api/asset-libraries", json={"name": "One", "path": str(single)}))
        assert held(c, shelf["id"]) == ({"greet"}, {})
        assert held(c, one["id"]) == ({"solo"}, {})

        # Dropped into the folder later: unsigned isn't read, nor a broken signature.
        greetings(folder / "later.jig", None, "late")
        tamper(folder / "signed.jig", folder / "bent.jig")
        assert held(c, shelf["id"]) == ({"greet"}, {"later.jig": "unsigned", "bent.jig": "broken"})
        (folder / "bent.jig").unlink()

        # A package library's file replaced in place by an unsigned one isn't read either.
        greetings(single, None, "swapped")
        assert held(c, one["id"]) == (set(), {"one.jig": "unsigned"})
        # Until the user allows it, Preferences pointing it at the same path with Add Anyway;
        # a node can't (it never sends `allow_untrusted`).
        r = c.patch(f"/api/asset-libraries/{one['id']}", json={"path": str(single)})
        assert r.status_code == 409
        body = {"path": str(single), "allow_untrusted": True}
        allowed = ok(c.patch(f"/api/asset-libraries/{one['id']}", json=body))
        assert len(allowed["allowed"]) == 1
        assert held(c, one["id"]) == ({"swapped"}, {})
        # Renaming keeps what was allowed; replacing it again needs asking again.
        ok(c.patch(f"/api/asset-libraries/{one['id']}", json={"name": "Uno"}))
        assert held(c, one["id"]) == ({"swapped"}, {})
        greetings(single, None, "again")
        assert held(c, one["id"]) == (set(), {"one.jig": "unsigned"})

        # A signer no longer trusted: its packages stop being read, at once.
        r = c.delete("/api/ssh/signers", params={"fingerprint": ada.signer.fingerprint})
        assert r.status_code == 200, r.text
        assert held(c, shelf["id"]) == (set(), {"signed.jig": "unknown", "later.jig": "unsigned"})
        ada.trust(c)
        assert held(c, shelf["id"]) == ({"greet"}, {"later.jig": "unsigned"})


def test_a_library_read_from_private_copies(tmp_path):
    """What's read is what was checked: its packages are read from copies of JIG's own, kept
    while the shelf is and removed when it's read again."""
    files = tmp_path / "files"
    ada = Key()
    single = greetings(files / "one.jig", ada)
    with client(tmp_path) as c:
        ada.trust(c)
        lid = ok(c.post("/api/asset-libraries", json={"path": str(single)}))["id"]
        ops = c.app.state.ops  # type: ignore[attr-defined]
        first = ops.library.shelves.shelf(lid)
        ((copy, _),) = first.copies.values()
        assert copy.exists() and copy != single
        greetings(single, ada, "other")
        second = ops.library.shelves.shelf(lid)
        assert second is not first and not copy.exists()
        assert set(second.contents["prompts"]) == {"other"}
