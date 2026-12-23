"""Signatures checked at import (docs/library/sharing/signing.md#checked-at-import): a broken one
always refused; one unsigned or signed by a key JIG doesn't trust imported only when the caller
allows it, which the editor does once the user has seen the file and the Import File node never
does; and what can act naming each Python Script's code or file."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from helpers import link, node, signed_file
from test_import_export import client, doc, run
from test_signing import entries_of, rewritten

from jig import sharing
from jig.sharing.kinds import JSON_VERSION


def package(name: str = "Calm") -> dict:
    return {
        "format": "jig.package",
        "version": JSON_VERSION,
        "kind": "shared",
        "contents": {"workflows": {"calm": doc("calm", name)}},
    }


def imported(c, path: Path, **more) -> tuple[int, dict]:
    r = c.post("/api/import", json={"path": str(path), "conflict": "replace", **more})
    return r.status_code, r.json()


def importer(path: str) -> dict:
    wf = doc(
        "imp",
        "Importer",
        [node("i", "workflows.import", values={"path": path, "conflict": "replace"})],
        [link("i", "count", "out", "r")],
    )
    wf["groups"]["root"]["interface"]["outputs"] = [{"id": "r", "name": "R", "type": "int"}]
    return wf


def test_unsigned_and_unknown_are_imported_only_when_allowed(tmp_path):
    c = client(tmp_path)
    plain = tmp_path / "plain.json"
    plain.write_text(json.dumps(package()))
    status, got = imported(c, plain)
    assert status == 400 and "isn't signed" in got["detail"] and "File › Import" in got["detail"]
    assert c.get("/api/workflows/calm").status_code == 404
    status, got = imported(c, plain, allow_untrusted=True)
    assert status == 200 and got["signature"]["state"] == "unsigned"

    unknown = tmp_path / "unknown.jig"
    fingerprint = signed_file(c, package("Unknown"), unknown, trusted=False)
    status, got = imported(c, unknown)
    assert status == 400 and "doesn't trust" in got["detail"] and fingerprint in got["detail"]
    status, got = imported(c, unknown, allow_untrusted=True)
    assert status == 200 and got["signature"]["state"] == "unknown"
    assert got["signature"]["signer"]["fingerprint"] == fingerprint

    trusted = tmp_path / "trusted.jig"
    signed_file(c, package("Trusted"), trusted)
    status, got = imported(c, trusted)
    assert status == 200 and got["signature"]["state"] == "trusted"
    assert got["signature"]["signer"]["name"] == "Tester"
    assert c.get("/api/workflows/calm").json()["name"] == "Trusted"


def test_a_broken_signature_is_always_refused(tmp_path):
    c = client(tmp_path)
    good = tmp_path / "good.jig"
    signed_file(c, package(), good)
    inside = entries_of(good)
    wf = "workflows/calm.json"
    changed = json.loads(inside[wf]) | {"name": "Mine"}
    broken = rewritten(tmp_path / "broken.jig", {**inside, wf: json.dumps(changed).encode()})
    for allowed in (False, True):
        status, got = imported(c, broken, allow_untrusted=allowed)
        assert status == 400 and "signature is broken" in got["detail"], got
        assert "'manifest.json' was changed" in got["detail"]
    assert c.get("/api/workflows/calm").status_code == 404


def test_the_import_file_node_imports_only_what_a_trusted_signer_signed(tmp_path):
    c = client(tmp_path)
    files = tmp_path / "files"
    files.mkdir(exist_ok=True)
    (files / "plain.jig.json").write_text(json.dumps(package()))
    signed_file(c, package(), files / "unknown.jig", trusted=False)
    signed_file(c, package("Trusted"), files / "trusted.jig")
    for name, why in (("plain.jig.json", "isn't signed"), ("unknown.jig", "doesn't trust")):
        assert why in run(c, importer(name))["outputs"]["error"], name
        assert c.get("/api/workflows/calm").status_code == 404
    assert run(c, importer("trusted.jig"))["outputs"] == {"r": 1}
    assert c.get("/api/workflows/calm").json()["name"] == "Trusted"


def test_your_own_unsigned_backup_restores_from_the_editor(tmp_path):
    """A backup the user made without Sign With is unsigned: File › Import restores it, once
    they've seen it, and the Import File node doesn't (they sign their backups for that)."""
    c = client(tmp_path)
    c.put("/api/workflows/mine", json=doc("mine", "Mine"))
    written = c.post("/api/backup", json={"path": "backup.jig"}).json()["path"]
    c.delete("/api/workflows/mine")
    assert "isn't signed" in run(c, importer(written))["outputs"]["error"]
    assert c.get("/api/workflows/mine").status_code == 404
    status, got = imported(c, Path(written), allow_untrusted=True)
    assert status == 200 and c.get("/api/workflows/mine").json()["name"] == "Mine"


def test_inspect_and_import_check_a_signature_once(tmp_path, monkeypatch):
    c = client(tmp_path)
    path = tmp_path / "signed.jig"
    signed_file(c, package(), path)
    checked = []
    real = sharing.checked_zip

    def counting(z):
        checked.append(1)
        return real(z)

    monkeypatch.setattr(sharing, "checked_zip", counting)
    seen = c.post("/api/import/inspect", json={"path": str(path)}).json()
    assert seen["signature"]["state"] == "trusted"
    status, _ = imported(c, path, fingerprint=seen["fingerprint"])
    assert status == 200 and len(checked) == 1
    # Whether its key is trusted is asked each time.
    gone = c.delete(
        "/api/ssh/signers", params={"fingerprint": seen["signature"]["signer"]["fingerprint"]}
    )
    assert gone.status_code == 200, gone.text
    assert c.post("/api/import/inspect", json={"path": str(path)}).json()["signature"]["state"] == (
        "unknown"
    )
    assert imported(c, path)[0] == 400 and len(checked) == 1


def test_what_can_act_names_each_python_scripts_code_or_file(tmp_path):
    c = client(tmp_path)
    wf = doc(
        "py",
        "Scripts",
        [
            node("code", "system.python_script", values={"mode": "code", "code": "print(1)"}),
            node("file", "system.python_script", values={"script": "tidy.py"}),
            node("built", "system.python_script", values={"mode": "code"}),
            node("join", "text.join"),
            node("fresh", "system.python_script", values={"mode": "code"}),
        ],
        [link("join", "text", "built", "code")],
    )
    data = {**package(), "contents": {"workflows": {"py": wf}}}
    [acts] = c.post("/api/import/inspect", json={"data": data}).json()["acts"]
    python = acts["python"]
    assert python[:3] == [
        {"mode": "code", "code": "print(1)"},
        {"mode": "file", "file": "tidy.py"},
        {"mode": "code", "code": None},
    ]
    # Code left as the node starts is listed as it is.
    assert python[3]["mode"] == "code" and "set a variable" in python[3]["code"]
    assert {"node": "Python Script", "count": 4} in acts["side_effects"]


@pytest.mark.parametrize("state", ["unsigned", "unknown"])
def test_the_refusal_says_why_and_how_to_go_ahead(tmp_path, state):
    c = client(tmp_path)
    path = tmp_path / "pkg.jig"
    if state == "unsigned":
        path.write_text(json.dumps(package()))
    else:
        signed_file(c, package(), path, trusted=False)
    status, got = imported(c, path)
    assert status == 400 and "File › Import" in got["detail"]
    assert "Import File node imports only what a trusted signer signed" in got["detail"]
