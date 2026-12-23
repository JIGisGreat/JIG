"""Packages as zips (docs/library/sharing/packages.md): the same bytes each time, read by the
manifest, refusing what doesn't match it; dropped files sent as bytes; JSON packages still read."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import zipfile
from pathlib import Path

import pytest
from helpers import state, unzipped, uploaded
from test_import_export import client, doc, linking

from jig import sharing, ssh
from jig.sharing import signing, zip_files, zips


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_zip(
    path: Path,
    inside: dict[str, bytes],
    extra: dict[str, bytes] | None = None,
    **manifest,
) -> Path:
    """A package's zip made by hand: `inside` listed in the manifest, `extra` not; `manifest`
    sets its fields (`entries` too)."""
    listed = {p: {"size": len(b), "sha256": sha(b)} for p, b in inside.items()}
    head = {"format": "jig.package", "version": 3, "kind": "", "entries": listed, **manifest}
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("manifest.json", json.dumps(head))
        for p, b in {**inside, **(extra or {})}.items():
            z.writestr(p, b)
    return path


WF = json.dumps(doc("x", "X")).encode()


def test_exporting_twice_gives_the_same_bytes(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/tool", json=doc("tool", "Tool"))
    c.put("/api/workflows/main", json=linking("main", "Main", "tool"))
    first = c.post("/api/export", json={"workflows": ["main"], "path": "a.jig"}).json()
    second = c.post("/api/export", json={"workflows": ["main"], "path": "b.jig"}).json()
    a, b = Path(first["path"]).read_bytes(), Path(second["path"]).read_bytes()
    assert a == b and first["fingerprint"] == second["fingerprint"] == sha(a)

    # The manifest first, the entries in path order, each dated 1980 and listed with its hash.
    with zipfile.ZipFile(first["path"]) as z:
        infos = z.infolist()
        assert [i.filename for i in infos] == [
            "manifest.json",
            "workflows/main.json",
            "workflows/tool.json",
        ]
        assert {i.date_time for i in infos} == {(1980, 1, 1, 0, 0, 0)}
        manifest = json.loads(z.read("manifest.json"))
        body = z.read("workflows/tool.json")
    assert manifest["entries"]["workflows/tool.json"] == {"size": len(body), "sha256": sha(body)}
    # A document is as it's saved.
    assert body == (tmp_path / "data" / "workflows" / "tool.json").read_bytes()

    # `updated` is when what it carries last changed, not when it was exported.
    saved = tmp_path / "data" / "workflows" / "tool.json"
    os.utime(saved, (1_700_000_000, 1_700_000_000))
    os.utime(tmp_path / "data" / "workflows" / "main.json", (1_600_000_000, 1_600_000_000))
    pkg = unzipped(c.post("/api/export", json={"workflows": ["main"]}))
    assert pkg["updated"] == "2023-11-14T22:13:20Z"


def test_every_export_is_a_jig_zip(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/tool", json=doc("tool", "Tool"))
    c.put("/api/workflows/main", json=linking("main", "Main", "tool"))
    files = tmp_path / "files"
    done = c.post("/api/export", json={"workflows": ["main"], "path": "kit.jig.json"}).json()
    assert done["path"] == str(files / "kit.jig") and zipfile.is_zipfile(done["path"])
    # A single workflow too: a package of one, which imports as the workflow did.
    done = c.post("/api/export", json={"workflows": ["tool"], "path": "one.zip"}).json()
    assert done["path"] == str(files / "one.jig") and zipfile.is_zipfile(done["path"])
    seen = c.post("/api/import/inspect", json={"path": "one.jig"}).json()
    assert seen["name"] == "Tool" and [t["id"] for t in seen["items"]] == ["tool"]
    for name, want in [("x", "x.jig"), ("x.jig", "x.jig"), ("old.jig.json", "old.jig")]:
        assert sharing.named(Path(name)).name == want

    # Without a path, it's sent: a package as its zip, named for it.
    res = c.post("/api/export", json={"workflows": ["main"], "name": "My Kit"})
    assert res.headers["content-type"] == "application/zip"
    assert "My%20Kit.jig" in res.headers["content-disposition"]
    assert not list((tmp_path / "cache" / "tmp" / "exports").iterdir())


@pytest.mark.parametrize(
    ("extra", "why"),
    [
        ({"../evil.json": b"{}"}, "strange path"),
        ({"/abs.json": b"{}"}, "strange path"),
        ({"a\\b.json": b"{}"}, "strange path"),
        ({"workflows/.hidden.json": b"{}"}, "strange path"),
        ({"c:/x.json": b"{}"}, "strange path"),
        ({"workflows/": b""}, "strange path"),
        ({"workflows/y.json": WF}, "isn't in its manifest"),
        ({"WORKFLOWS/x.json": WF}, "twice"),
    ],
)
def test_strange_zips_are_refused(tmp_path, extra, why):
    path = make_zip(tmp_path / "p.jig", {"workflows/x.json": WF}, extra)
    with pytest.raises(sharing.PackageError, match=why):
        sharing.open_file(path)


def test_a_zip_that_doesnt_match_its_manifest_is_refused(tmp_path):
    path = tmp_path / "p.jig"
    # A link, as zip keeps one.
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("manifest.json", json.dumps({"format": "jig.package", "version": 3}))
        info = zipfile.ZipInfo("workflows/x.json")
        info.external_attr = 0o120777 << 16
        z.writestr(info, "/etc/passwd")
    with pytest.raises(sharing.PackageError, match="strange path"):
        sharing.open_file(path)

    # Listed but not there; listed with another size; another hash; not a package; newer.
    listed = {"workflows/x.json": {"size": len(WF), "sha256": sha(WF)}}
    make_zip(path, {}, entries=listed)
    with pytest.raises(sharing.PackageError, match="which isn't in it"):
        sharing.open_file(path)
    make_zip(path, {}, {"workflows/x.json": WF + b" "}, entries=listed)
    with pytest.raises(sharing.PackageError, match="doesn't match it"):
        sharing.open_file(path)
    wrong = {"workflows/x.json": {"size": len(WF), "sha256": sha(b"other")}}
    make_zip(path, {}, {"workflows/x.json": WF}, entries=wrong)
    with pytest.raises(sharing.PackageError, match="doesn't match its manifest"):
        sharing.open_file(path)  # a document is read as it's opened
    # A file only when it's read.
    name = "agents/a1/avatar-0123456789ab.png"
    wrong = {name: {"size": 3, "sha256": sha(b"abd")}}
    make_zip(path, {}, {name: b"abc"}, entries=wrong)
    with sharing.open_file(path) as pkg, pytest.raises(sharing.PackageError, match="match"):
        pkg.files[name]
    make_zip(path, {"workflows/x.json": WF}, format="something.else")
    with pytest.raises(sharing.PackageError, match="isn't a JIG package"):
        sharing.open_file(path)
    make_zip(path, {"workflows/x.json": WF}, version=sharing.SIGNED_PACKAGE_VERSION + 1)
    with pytest.raises(sharing.PackageError, match="newer version"):
        sharing.open_file(path)
    make_zip(path, {"notes/x.txt": b"hi"})
    with pytest.raises(sharing.PackageError, match="isn't anything a package holds"):
        sharing.open_file(path)


def test_too_many_entries_or_too_much_unpacked_is_refused(tmp_path, monkeypatch):
    many = {f"workflows/w{i}.json": WF for i in range(5)}
    path = make_zip(tmp_path / "p.jig", many)
    monkeypatch.setattr(zips, "MAX_ENTRIES", 4)
    with pytest.raises(sharing.PackageError, match="more than 4 entries"):
        sharing.open_file(path)
    monkeypatch.setattr(zips, "MAX_ENTRIES", 100)
    monkeypatch.setattr(zips, "MAX_SIZE", 4 * len(WF))
    with pytest.raises(sharing.PackageError, match="would unpack to more"):
        sharing.open_file(path)


def test_export_refuses_what_import_would_and_a_signed_package_at_the_limit_reads_back(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(zips, "MAX_ENTRIES", 50)
    pair = ssh.make("ed25519")
    sign = signing.Signer(pair.private).sign
    # The most entries, at the longest paths (a part is at most 255 bytes): the signature's two
    # entries are beyond them.
    most = {f"workflows/{i:02}-{'x' * 240}.json": WF for i in range(50)}
    path = tmp_path / "most.jig"
    zips.write(path, {"format": "jig.package"}, most, sign)
    z = zips.Zip(path)
    try:
        assert len(z.names()) == 50 and z.signed
        who = signing.checked_zip(z)
        assert who is not None and who.fingerprint == pair.fingerprint
        # The list is at most the manifest and its line, as `SUMS_MOST` takes it.
        listing = z.signature_part(zips.SUMS)
        head = len(z._read(z._zip.getinfo(zips.MANIFEST)))
        assert listing and len(listing) <= head + zips.SUMS_MOST - zips.MAX_MANIFEST
    finally:
        z.close()
    # One more is refused on export, before anything is written, as import refuses it.
    over = tmp_path / "over.jig"
    with pytest.raises(sharing.PackageError, match="more than 50 entries"):
        zips.write(over, {"format": "jig.package"}, {**most, "workflows/more.json": WF}, sign)
    assert not over.exists()
    with zipfile.ZipFile(path, "a") as z:
        z.writestr("workflows/more.json", WF)
    with pytest.raises(sharing.PackageError, match="more than 50 entries"):
        zips.Zip(path)
    # Unsigned, the signature's entries are counted: one past the limit is refused.
    extra = {zips.SUMS: b"", zips.SUMS + ".sig": b""}
    with pytest.raises(sharing.PackageError, match="more than 50 entries"):
        zips.Zip(make_zip(tmp_path / "v3.jig", {k: WF for k in list(most)[:49]}, extra))
    # A manifest or everything unpacked past what import reads.
    monkeypatch.setattr(zips, "MAX_MANIFEST", 1000)
    with pytest.raises(sharing.PackageError, match="manifest would be too big"):
        zips.write(over, {"format": "jig.package"}, most)
    monkeypatch.setattr(zips, "MAX_SIZE", len(WF))
    with pytest.raises(sharing.PackageError, match="more than 0 GB"):
        zips.write(over, {"format": "jig.package"}, {"a.json": WF, "b.json": WF})
    assert not over.exists()


def test_an_entry_that_deflates_past_what_import_takes_is_stored_as_it_is(tmp_path):
    # 4 MB of zeros deflate about 1,000 times, past `MAX_RATIO`: stored, so it reads back.
    zeros, text = tmp_path / "zeros.bin", b"a workflow, " * 100_000
    zeros.write_bytes(bytes(4 * 2**20))
    path = tmp_path / "p.jig"
    entries = {"files/zeros.bin": zeros, "files/text.txt": text, "workflows/x.json": WF}
    zips.write(path, {"format": "jig.package", "version": sharing.PACKAGE_VERSION}, entries)
    with zipfile.ZipFile(path) as z:
        kinds = {i.filename: i.compress_type for i in z.infolist()}
    assert kinds["files/zeros.bin"] == zipfile.ZIP_STORED
    assert kinds["workflows/x.json"] == zipfile.ZIP_DEFLATED
    z = zips.Zip(path)
    try:
        assert z.size("files/zeros.bin") == 4 * 2**20 and z.read("files/text.txt") == text
    finally:
        z.close()


def test_a_files_bytes_are_read_only_when_asked_for(tmp_path):
    pic = b"\x89PNG not really"
    path = make_zip(
        tmp_path / "p.jig",
        {"agents/a1.json": b'{"name": "A"}', "agents/a1/avatar-0123456789ab.png": pic},
    )
    with sharing.open_file(path) as pkg:
        assert isinstance(pkg.files, zip_files.Files)
        assert list(pkg.files) == ["agents/a1/avatar-0123456789ab.png"]
        assert sharing.file_size(pkg.files, "agents/a1/avatar-0123456789ab.png") == len(pic)
        assert pkg.files["agents/a1/avatar-0123456789ab.png"] == pic
        assert pkg.fingerprint == sha(path.read_bytes())


def test_a_dropped_file_is_sent_as_bytes_and_kept_until_imported(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/tool", json=doc("tool", "Tool"))
    c.put("/api/workflows/main", json=linking("main", "Main", "tool"))
    pkg = unzipped(c.post("/api/export", json={"workflows": ["main"]}))
    other = client(tmp_path / "other")
    source = uploaded(other, pkg["zip"])
    kept = tmp_path / "other" / "cache" / "uploads" / source["upload"]
    seen = other.post("/api/import/inspect", json=source).json()
    assert seen["fingerprint"] == sha(pkg["zip"]) and len(seen["items"]) == 2
    done = other.post("/api/import", json={"allow_untrusted": True, **source}).json()
    assert {w["id"] for w in done["workflows"]} == {"main", "tool"}
    assert not kept.exists()
    assert other.post("/api/import", json={"allow_untrusted": True, **source}).status_code == 404

    # Closing the dialog lets go of it; an id that isn't one is refused.
    source = uploaded(other, pkg["zip"])
    assert other.delete(f"/api/import/upload/{source['upload']}").status_code == 200
    assert other.post("/api/import/inspect", json=source).status_code == 404
    assert other.post("/api/import/inspect", json={"upload": "../x"}).status_code == 400

    # A prompt's Markdown file, and something that's neither a zip nor JSON.
    md = uploaded(other, b"---\nname: Hi\n---\nHello {name}", "Hi.md")
    assert other.post("/api/import/inspect", json=md).json()["items"][0]["name"] == "Hi"
    res = other.post("/api/import/inspect", json=uploaded(other, b"\x00\x01nope"))
    assert res.status_code == 400 and "isn't a zip or JSON" in res.json()["detail"]


def test_json_packages_still_import(tmp_path):
    c = client(tmp_path)
    pic = b"\x89PNG not really"
    old = {
        "format": "jig.package",
        "version": 2,
        "contents": {
            "agents": {"a1": {"id": "a1", "name": "Old", "avatar": "avatar-0123456789ab.png"}}
        },
        "files": {"agents/a1/avatar-0123456789ab.png": base64.b64encode(pic).decode()},
    }
    path = tmp_path / "files" / "old.jig.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(old))
    seen = c.post("/api/import/inspect", json={"path": "old.jig.json"}).json()
    assert seen["files"] == 1 and seen["size"] == len(pic)
    done = c.post("/api/import", json={"allow_untrusted": True, "path": "old.jig.json"}).json()
    assert done["imported"]["agents"] == [{"id": "a1", "name": "Old"}]
    assert (tmp_path / "data" / "agents" / "a1" / "avatar-0123456789ab.png").read_bytes() == pic


def test_workspaces_import_into_the_add_workspace_list(tmp_path):
    c = client(tmp_path)
    ws = {
        "id": "ws_1",
        "name": "Writing",
        "icon": "lucide:pen-line",
        "icon_colour": "accent",
        "root": {"kind": "area", "id": "a", "type": "node", "spaces": {}},
    }
    pkg = unzipped(c.post("/api/export", json={"workspaces": [ws]}))
    assert pkg["contents"]["workspaces"]["ws_1"]["format"] == "jig.workspace"
    r = c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, pkg["zip"])}).json()
    assert [w["name"] for w in r["workspaces"]] == ["Writing"]
    # Its tab's icon goes with it (e49b).
    listed = c.get("/api/workspaces").json()["workspaces"]
    here = listed[0]["id"]  # an id of its own, never a tab's
    assert here.startswith("ws_") and here != "ws_1"
    assert [(w["name"], w.get("icon"), w.get("icon_colour")) for w in listed] == [
        ("Writing", "lucide:pen-line", "accent")
    ]
    odd = {**ws, "icon": "<b>", "icon_colour": "red; x: y"}
    odd = unzipped(c.post("/api/export", json={"workspaces": [odd]}))
    assert not {"icon", "icon_colour"} & set(odd["contents"]["workspaces"]["ws_1"])
    # A package of a saved one's own id is here already; another version of it is kept beside it.
    pkg = unzipped(c.post("/api/export", json={"workspaces": [{**ws, "id": here}]}))
    r = c.post(
        "/api/import",
        json={"allow_untrusted": True, **uploaded(c, pkg["zip"]), "conflict": "keep_both"},
    ).json()
    assert r["workspaces"] == [] and [x["id"] for x in r["unchanged"]] == [here]
    other = {**ws, "id": here, "root": {**ws["root"], "type": "text"}}
    pkg = unzipped(c.post("/api/export", json={"workspaces": [other]}))
    r = c.post(
        "/api/import",
        json={"allow_untrusted": True, **uploaded(c, pkg["zip"]), "conflict": "keep_both"},
    ).json()
    assert r["workspaces"][0]["name"] == "Writing.001"
    assert c.delete(f"/api/workspaces/{here}").status_code == 200


def test_a_file_that_doesnt_match_its_manifest_stops_the_import_before_anything(tmp_path):
    c = client(tmp_path)
    picture = "window/backgrounds/background-0123456789ab.png"
    path = make_zip(tmp_path / "p.jig", {"workflows/x.json": WF})
    listed = {
        "workflows/x.json": {"size": len(WF), "sha256": sha(WF)},
        picture: {"size": 3, "sha256": sha(b"abc")},
    }
    make_zip(path, {}, {"workflows/x.json": WF, picture: b"abd"}, entries=listed)
    r = c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, path.read_bytes())})
    assert r.status_code == 400 and "doesn't match its manifest" in r.text
    assert c.get("/api/workflows/x").status_code == 404
    assert c.get("/api/imports").json()["imports"] == []
    imports = tmp_path / "data" / "imports"
    assert not imports.exists() or list(imports.iterdir()) == []


def test_an_import_that_fails_after_its_documents_stays_listed_to_remove(tmp_path, monkeypatch):
    c = client(tmp_path)
    ops = state(c).ops

    def full(_found, _skipped=None):
        raise OSError("No room left")

    monkeypatch.setattr(ops, "_import_previews", full)
    path = make_zip(tmp_path / "p.jig", {"workflows/x.json": WF})
    with pytest.raises(OSError, match="No room"):
        c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, path.read_bytes())})
    [listed] = c.get("/api/imports").json()["imports"]
    assert c.delete(f"/api/imports/{listed['id']}").status_code == 200
    assert c.get("/api/workflows/x").status_code == 404
