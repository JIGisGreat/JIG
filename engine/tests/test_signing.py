"""Signed packages (docs/library/sharing/signing.md#signing): SSHSIG made and checked with
`cryptography`, Ed25519 and RSA, as ssh-keygen makes and checks them; a package's list of hashes
signed on export with one of JIG's SSH keys, the same bytes each time; any change to what's in it
broken; and Trusted Signers, added only through the editor's endpoint, listed and removed."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_import_export import client, doc
from test_operations import one
from test_sessions import (  # noqa: F401  (fixtures)
    PASSWORD,
    clock,
    engine,
    paths_in,
    set_up,
)

from jig import sharing, ssh
from jig.sharing import signing, zips

EDITOR = {"x-jig-client": "tab-1"}


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def key_of(c: TestClient, type: str = "ed25519", name: str = "Signing") -> dict:
    return ok(c.post("/api/ssh/keys", json={"name": name, "type": type}))


def exported(c: TestClient, path: str, sign_package_with: str = "", wf: str = "main") -> Path:
    body = {"workflows": [wf], "path": path, "sign_package_with": sign_package_with}
    return Path(ok(c.post("/api/export", json=body, headers=EDITOR))["path"])


def inspected(c: TestClient, path: Path) -> dict:
    return ok(c.post("/api/import/inspect", json={"path": str(path)}))["signature"]


def trust(c: TestClient, key: dict, name: str = "Ada Lovelace", **over) -> dict:
    body = {
        "public_key": key["public_key"],
        "fingerprint": key["fingerprint"],
        "name": name,
        "confirm": True,
        **over,
    }
    return ok(c.post("/api/ssh/signers", json=body, headers=EDITOR))


def entries_of(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as z:
        return {i.filename: z.read(i) for i in z.infolist()}


def rewritten(path: Path, entries: dict[str, bytes], manifest: bool = True) -> Path:
    """The zip written again with `entries`, its manifest's list made to match them (as someone
    changing a package would), unless `manifest` is off."""
    head = json.loads(entries["manifest.json"])
    if manifest:
        head["entries"] = {
            p: {"size": len(b), "sha256": hashlib.sha256(b).hexdigest()}
            for p, b in entries.items()
            if p != "manifest.json" and not p.startswith("signature/")
        }
        entries = {**entries, "manifest.json": json.dumps(head, indent=2).encode()}
    with zipfile.ZipFile(path, "w") as z:
        for p, b in entries.items():
            z.writestr(p, b)
    return path


@pytest.mark.parametrize("type", ["ed25519", "rsa"])
def test_a_signature_is_made_and_checked(type):
    pair = ssh.make(type)
    signer = signing.Signer(pair.private)
    message = b"a list of hashes\n"
    sig = signer.sign(message)
    assert sig.startswith(b"-----BEGIN SSH SIGNATURE-----\n")
    # The same bytes each time: Ed25519 and RSA's PKCS#1 v1.5 are deterministic.
    assert signer.sign(message) == sig
    who = signing.check(sig, message)
    assert who.fingerprint == pair.fingerprint and who.public == pair.public
    with pytest.raises(signing.SignatureBroken, match="doesn't match"):
        signing.check(sig, message + b"x")
    # Made for another namespace (a Git commit's), it isn't a package's.
    with pytest.raises(signing.SignatureBroken, match="not for a JIG package"):
        signing.check(signer.sign(message, "git"), message)
    with pytest.raises(signing.SignatureBroken):
        signing.check(b"-----BEGIN SSH SIGNATURE-----\nAAAA\n-----END SSH SIGNATURE-----\n", b"")


def test_an_ecdsa_key_doesnt_sign():
    from cryptography.hazmat.primitives import serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    text = key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.OpenSSH, ser.NoEncryption())
    with pytest.raises(signing.CantSign, match="ECDSA"):
        signing.Signer(text.decode())


def test_a_signed_package_is_the_same_bytes_and_trusted_once_its_signer_is(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/main", json=doc("main", "Main"))
    key = key_of(c)
    unsigned = exported(c, "plain.jig")
    first = exported(c, "a.jig", key["id"])
    # By name too, as the nodes take a key.
    second = exported(c, "b.jig", "Signing")
    assert first.read_bytes() == second.read_bytes() != unsigned.read_bytes()
    names = list(entries_of(first))
    assert names[:3] == ["manifest.json", zips.SUMS, zips.SUMS + ".sig"]
    listed = entries_of(first)[zips.SUMS].decode()
    head = hashlib.sha256(entries_of(first)["manifest.json"]).hexdigest()
    assert listed.splitlines() == sorted(
        [f"{head}  manifest.json", *[x for x in listed.splitlines() if "manifest" not in x]],
        key=lambda x: x.split("  ")[1],
    )
    # The manifest is the unsigned one's but for its version: it doesn't list the signature,
    # which covers it, and says 4, which a JIG that reads up to 3 calls newer.
    signed_head = json.loads(entries_of(first)["manifest.json"])
    plain_head = json.loads(entries_of(unsigned)["manifest.json"])
    assert signed_head["version"] == sharing.SIGNED_PACKAGE_VERSION == 4
    assert plain_head["version"] == sharing.PACKAGE_VERSION == 3
    assert {**signed_head, "version": 3} == plain_head

    assert inspected(c, unsigned) == {
        "state": "unsigned",
        "signer": None,
        "why": "",
        "why_said": None,
    }
    # Signed with one of this install's own keys: trusted without being added (Q-26c).
    found = inspected(c, first)
    assert found["state"] == "trusted"
    assert found["signer"]["name"] == "Signing" and found["signer"]["own"] is True
    assert ok(c.get("/api/ssh/signers"))["signers"] == []
    # Once the key is gone, it's a key like any other's.
    ok(c.delete(f"/api/ssh/keys/{key['id']}", headers=EDITOR))
    found = inspected(c, first)
    assert found["state"] == "unknown"
    assert found["signer"]["fingerprint"] == key["fingerprint"]
    assert found["signer"]["name"] == ""
    trust(c, key)
    found = inspected(c, first)
    assert found["state"] == "trusted" and found["signer"]["name"] == "Ada Lovelace"
    # Still imports as before.
    assert c.post(
        "/api/import", json={"allow_untrusted": True, "path": str(first), "conflict": "replace"}
    ).is_success


def test_an_unsigned_package_is_the_same_bytes_as_before_signing(tmp_path):
    """Written as JIG wrote it before signing, so its fingerprint stays an author's published
    one (worked out with v0.5's `zips.write`)."""
    manifest = {
        "format": "jig.package",
        "version": sharing.PACKAGE_VERSION,
        "kind": "",
        "jig": "0.5.0",
        "name": "Fixed",
        "description": "The same bytes since before signing",
        "updated": "2026-01-01T00:00:00Z",
    }
    inside = {
        "workflows/a.json": b'{"id": "a"}\n',
        "workflows/b.json": b'{"id": "b"}\n' * 50,
        "agents/a1/avatar-0123456789ab.png": b"\x89PNG not really",
    }
    printed = zips.write(tmp_path / "p.jig", manifest, inside)
    assert printed == "a8422ec5408ca80ef40326e0b3ad2f7d0c75f5a88278d7a3ae739267cab59250"


def test_a_signed_package_reads_back_as_version_4(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/main", json=doc("main", "Main"))
    key = key_of(c)
    signed = exported(c, "signed.jig", key["id"])
    with sharing.open_file(signed) as pkg:
        assert pkg.meta["version"] == 4
        assert list(pkg.contents["workflows"]) == ["main"]
    inside = entries_of(signed)
    # Its signature taken out, the manifest it covered still says it's signed.
    stripped = {p: b for p, b in inside.items() if not p.startswith("signature/")}
    found = inspected(c, rewritten(tmp_path / "stripped.jig", stripped, manifest=False))
    assert found["state"] == "broken" and "isn't in it" in found["why"]
    # A version-3 manifest has no signature: entries beside it are ones it doesn't list.
    head = json.loads(inside["manifest.json"])
    older = {**inside, "manifest.json": json.dumps({**head, "version": 3}).encode()}
    res = c.post("/api/import/inspect", json={"path": str(rewritten(tmp_path / "v3.jig", older))})
    assert res.status_code == 400 and "isn't in its manifest" in res.json()["detail"]


def test_an_rsa_key_signs_the_same_bytes_too(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/main", json=doc("main", "Main"))
    key = key_of(c, "rsa", "RSA")
    a, b = exported(c, "a.jig", key["id"]), exported(c, "b.jig", key["id"])
    assert a.read_bytes() == b.read_bytes()
    assert inspected(c, a)["state"] == "trusted"  # its own key


def test_any_change_since_signing_is_broken(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/main", json=doc("main", "Main"))
    c.put("/api/workflows/other", json=doc("other", "Other"))
    key = key_of(c)
    trust(c, key)
    body = {"workflows": ["main", "other"], "path": "signed.jig", "sign_package_with": key["id"]}
    inside = entries_of(Path(ok(c.post("/api/export", json=body, headers=EDITOR))["path"]))
    assert "workflows/other.json" in inside
    wf = "workflows/main.json"

    def why(name: str, changed: dict[str, bytes], manifest: bool = True) -> str:
        path = rewritten(tmp_path / name, changed, manifest)
        if manifest:
            found = inspected(c, path)
            assert found["state"] == "broken" and found["signer"] is None
            return found["why"]
        z = zips.Zip(path)
        try:
            with pytest.raises(signing.SignatureBroken) as e:
                signing.checked_zip(z)
        finally:
            z.close()
        return str(e.value)

    changed = json.loads(inside[wf])
    changed["name"] = "Mine"
    assert "'manifest.json' was changed" in why(
        "changed.jig", {**inside, wf: json.dumps(changed).encode()}
    )
    # The same size, the manifest left as it was: the entry's own bytes are checked.
    same_size = inside[wf].replace(b"Main", b"Mxin")
    assert f"'{wf}' was changed" in why("same.jig", {**inside, wf: same_size}, manifest=False)
    added = {**inside, "workflows/extra.json": json.dumps(doc("extra", "Extra")).encode()}
    assert "'workflows/extra.json' was added" in why("added.jig", added)
    removed = {p: b for p, b in inside.items() if p != "workflows/other.json"}
    assert "'workflows/other.json' was taken out" in why("removed.jig", removed)
    listed = inside[zips.SUMS].replace(b"  workflows/other.json\n", b"  workflows/other.jsom\n")
    assert "doesn't match" in why("list.jig", {**inside, zips.SUMS: listed}, manifest=False)
    alone = {p: b for p, b in inside.items() if p != zips.SUMS + ".sig"}
    assert "isn't in it" in why("alone.jig", alone, manifest=False)


def test_signing_is_refused_while_the_secrets_are_locked(engine, tmp_path):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        set_up(c, paths)
        key = key_of(c)
        c.put("/api/workflows/main", json=doc("main", "Main"))
    with TestClient(engine(), cookies=c.cookies, headers=dict(c.headers)) as again:
        signed = {"workflows": ["main"], "sign_package_with": key["id"]}
        r = again.post("/api/export", json=signed, headers=EDITOR)
        assert r.status_code == 400 and "locked" in r.json()["detail"]
        assert not list(paths.files.glob("**/*.jig"))
        ok(again.post("/api/account/unlock", json={"password": PASSWORD}))
        sent = again.post("/api/export", json=signed, headers=EDITOR)
        assert sent.is_success and zips.SUMS.encode() in sent.content


def test_trusted_signers_added_only_by_the_editor_listed_and_removed(tmp_path):
    c = client(tmp_path)
    key = key_of(c)
    body = {"public_key": key["public_key"], "fingerprint": key["fingerprint"], "name": "Ada"}
    # Without the editor's confirmation, nothing is trusted.
    assert c.post("/api/ssh/signers", json=body, headers=EDITOR).status_code == 400
    assert c.post("/api/ssh/signers", json={**body, "confirm": True}).status_code == 400
    other = ssh.make("ed25519").fingerprint
    r = c.post(
        "/api/ssh/signers", json={**body, "fingerprint": other, "confirm": True}, headers=EDITOR
    )
    assert r.status_code == 400 and "nothing was trusted" in r.json()["detail"]
    assert ok(c.get("/api/ssh/signers"))["signers"] == []

    made = trust(c, key, "Ada Lovelace")
    assert made["fingerprint"] == key["fingerprint"] and made["added"]
    again = c.post("/api/ssh/signers", json={**body, "confirm": True}, headers=EDITOR)
    assert again.status_code == 400 and "already" in again.json()["detail"]
    bad = c.post(
        "/api/ssh/signers", json={**body, "name": 'A "b"', "confirm": True}, headers=EDITOR
    )
    assert bad.status_code == 400
    # OpenSSH's allowed_signers, beside known_hosts, readable by its user alone.
    file = Path(c.app.state.paths.trusted_signers)  # type: ignore[attr-defined]
    assert file.parent == Path(c.app.state.paths.known_hosts).parent  # type: ignore[attr-defined]
    assert file.stat().st_mode & 0o777 == 0o600
    line = file.read_text().splitlines()[-1]
    assert line.startswith('"Ada Lovelace" namespaces="jig-package" ssh-ed25519 ')

    listed = one(c, "sharing.list_trusted_signers", {}, "fingerprints", "json")
    assert listed["outputs"]["r"] == [key["fingerprint"]]
    gone = one(c, "sharing.remove_trusted_signer", {"fingerprint": key["fingerprint"]}, "name")
    assert gone["outputs"]["r"] == "Ada Lovelace"
    assert ok(c.get("/api/ssh/signers"))["signers"] == []
    trust(c, key)
    r = c.delete("/api/ssh/signers", params={"fingerprint": key["fingerprint"]})
    assert ok(r)["name"] == "Ada Lovelace"
    assert (
        c.delete("/api/ssh/signers", params={"fingerprint": key["fingerprint"]}).status_code == 404
    )


def test_the_nodes_export_unsigned_and_inspect(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/main", json=doc("main", "Main"))
    key = key_of(c)
    values = {"workflow": "main", "path": "out/node.jig"}
    plain = Path(one(c, "workflows.export", values, "path")["outputs"]["r"])
    assert zips.SUMS not in entries_of(plain)
    state = one(c, "sharing.inspect", {"path": str(plain)}, "signature")
    assert state["outputs"]["r"] == "unsigned"
    path = exported(c, "out/signed.jig", key["id"])
    state = one(c, "sharing.inspect", {"path": str(path)}, "signature")
    assert state["outputs"]["r"] == "trusted"  # signed with this install's own key
    signer = one(c, "sharing.inspect", {"path": str(path)}, "signer", "json")
    assert signer["outputs"]["r"]["fingerprint"] == key["fingerprint"]


def test_delete_everything_forgets_the_signers(tmp_path):
    c = client(tmp_path)
    trust(c, key_of(c))
    assert c.post("/api/delete-everything", json={"confirm": "Delete Everything"}).is_success
    assert ok(c.get("/api/ssh/signers"))["signers"] == []


KEYGEN = shutil.which("ssh-keygen")


@pytest.mark.skipif(KEYGEN is None, reason="ssh-keygen isn't installed")
@pytest.mark.parametrize("type", ["ed25519", "rsa", "ecdsa"])
def test_ssh_keygen_checks_jigs_signatures_and_jig_checks_its(tmp_path, type):
    assert KEYGEN is not None
    exe = KEYGEN
    home = tmp_path / "home"
    home.mkdir()
    # Never the developer's agent or ~/.ssh.
    env = {"HOME": str(home), "PATH": os.environ.get("PATH", "")}
    message = b"0123  manifest.json\n"
    (home / "list").write_bytes(message)

    def keygen(*args: str, given: bytes | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            [exe, *args], input=given, capture_output=True, env=env, cwd=home, timeout=60
        )

    if type != "ecdsa":
        pair = ssh.make(type)
        (home / "list.sig").write_bytes(signing.Signer(pair.private).sign(message))
        done = keygen(
            "-Y", "check-novalidate", "-n", "jig-package", "-s", "list.sig", given=message
        )
        assert done.returncode == 0, done.stderr
        # The Trusted Signers' file is OpenSSH's allowed_signers, read by ssh-keygen too.
        signers = sharing.TrustedSigners(home / "trusted_signers")
        kind, blob, _ = sharing.public_key(pair.public)
        signers.add("Ada Lovelace", kind, blob)
        done = keygen(
            "-Y", "verify", "-f", "trusted_signers", "-I", "Ada Lovelace", "-n", "jig-package",
            "-s", "list.sig", given=message,
        )  # fmt: skip
        assert done.returncode == 0, done.stderr
        (home / "list.sig").unlink()

    assert keygen("-q", "-t", type, "-N", "", "-f", "key").returncode == 0
    assert keygen("-Y", "sign", "-n", "jig-package", "-f", "key", "list").returncode == 0
    who = signing.check((home / "list.sig").read_bytes(), message)
    assert who.fingerprint == ssh.keys.fingerprint((home / "key.pub").read_text())
    with pytest.raises(signing.SignatureBroken):
        signing.check((home / "list.sig").read_bytes(), message + b"\n")
