"""What only the user may do with signing
(docs/architecture/operations/how-it-works.md#the-exceptions): trusting a signer and signing a
package, neither of which has a node or an operation on `ctx.ops`; the export endpoints sign only
for the editor."""

from __future__ import annotations

import inspect
from pathlib import Path

from test_import_export import client, doc
from test_signing import EDITOR, exported, inspected, key_of, ok

from jig.operations import PARITY
from jig.registry import default_registry


def test_trusting_a_signer_has_no_node_and_no_operation(tmp_path):
    reg = default_registry()
    signers = {n for n in reg.nodes if "signer" in n or "trust" in n}
    assert signers == {"sharing.list_trusted_signers", "sharing.remove_trusted_signer"}
    c = client(tmp_path)
    ops = c.app.state.ops  # type: ignore[attr-defined]
    assert not hasattr(ops, "trust_signer") and not hasattr(ops, "add_trusted_signer")
    cap = next(cap for cap in PARITY if "POST /api/ssh/signers" in cap.api)
    assert not cap.nodes and cap.why_no_node and "the-exceptions" in cap.why_no_node


def test_signing_a_package_has_no_node_and_no_operation(tmp_path):
    """Signing is the user's alone (docs/architecture/operations/how-it-works.md#the-exceptions): no
    export node takes a key, no operation on `ctx.ops` signs, and the endpoints sign only for the
    editor."""
    reg = default_registry()
    for t in ("workflows.export", "sharing.share", "sharing.backup"):
        assert not [i for i in reg.nodes[t].inputs if "sign" in i.id], t
    c = client(tmp_path)
    ops = c.app.state.ops  # type: ignore[attr-defined]
    for name in ("export_signed", "download_signed", "_package_signer", "_signing_key"):
        assert not hasattr(ops, name), name
    # The exports' operations take no key (Install Public Key's Sign With signs in to a host).
    for name in dir(ops):
        fn = getattr(type(ops), name, None)
        if callable(fn) and not name.startswith("_") and ("export" in name or "backup" in name):
            assert not [p for p in inspect.signature(fn).parameters if "sign" in p], name
    for path in ("POST /api/export", "POST /api/backup"):
        cap = next(cap for cap in PARITY if path in cap.api and not cap.nodes)
        assert cap.why_no_node and "the-exceptions" in cap.why_no_node
    c.put("/api/workflows/main", json=doc("main", "Main"))
    key = key_of(c)
    # Without the editor's client header, nothing is signed or written.
    body = {"workflows": ["main"], "path": "unasked.jig", "sign_package_with": key["id"]}
    assert c.post("/api/export", json=body).status_code == 400
    backup = {"path": "unasked-backup.jig", "sign_package_with": key["id"], "database": False}
    assert c.post("/api/backup", json=backup).status_code == 400
    files = Path(c.app.state.paths.files)  # type: ignore[attr-defined]
    assert not list(files.glob("unasked*"))
    signed = Path(ok(c.post("/api/backup", json=backup, headers=EDITOR))["path"])
    assert inspected(c, signed)["state"] == "trusted"  # signed with its own key


def _private_key() -> str:
    from cryptography.hazmat.primitives import serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ed25519

    key = ed25519.Ed25519PrivateKey.generate()
    text = key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.OpenSSH, ser.NoEncryption())
    return text.decode()


def test_a_key_imported_by_a_node_doesnt_make_its_packages_trusted(tmp_path):
    """Q-26c: a key is the user's own only once they've signed with it in the editor, so a
    workflow or an agent that imports someone's key can't get that someone's packages trusted."""
    from test_operations import one

    private = _private_key()
    # Someone else's install signs a package with the key.
    theirs = client(tmp_path / "theirs")
    theirs.put("/api/workflows/main", json=doc("main", "Theirs"))
    k = ok(theirs.post("/api/ssh/keys/import", json={"text": private, "name": "x"}))
    pkg = exported(theirs, str(tmp_path / "theirs.jig"), k["id"])
    assert inspected(theirs, pkg)["state"] == "trusted"  # its user signed with it

    c = client(tmp_path / "mine")
    made = one(c, "system.import_ssh_key", {"text": private, "name": "deploy"}, "fingerprint")
    assert made["outputs"]["r"] == k["fingerprint"]
    assert inspected(c, pkg)["state"] == "unknown"
    got = one(c, "workflows.import", {"path": str(pkg), "conflict": "keep_both"}, "workflows")
    assert "trust" in str(got.get("error") or got), got
    # Once the user signs with it here, it's theirs: its packages are trusted.
    own = ok(c.get("/api/ssh/keys"))["keys"][0]
    c.put("/api/workflows/mine", json=doc("mine", "Mine"))
    exported(c, str(tmp_path / "mine.jig"), own["id"], wf="mine")
    assert inspected(c, pkg)["state"] == "trusted"
    # Deleting the key forgets it; imported again, it isn't the user's own until signed with.
    ok(c.delete(f"/api/ssh/keys/{own['id']}", headers=EDITOR))
    one(c, "system.import_ssh_key", {"text": private, "name": "again"}, "fingerprint")
    assert inspected(c, pkg)["state"] == "unknown"
    # Nor is deleting the record any different.
    exported(c, str(tmp_path / "mine2.jig"), "again", wf="mine")
    assert inspected(c, pkg)["state"] == "trusted"
    Path(c.app.state.paths.own_signers).unlink()  # type: ignore[attr-defined]
    assert inspected(c, pkg)["state"] == "unknown"
