"""SSH keys (docs/architecture/ssh-keys/README.md): made and imported, their public halves and
fingerprints as ssh-keygen gives them, changed and deleted, through the API and the nodes; their
private halves sealed with the account's data key and locked as secrets are, and never in a
response, a node's output, the log or a backup."""

from __future__ import annotations

import json
import stat

from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa
from fastapi.testclient import TestClient
from test_operations import client, one
from test_sessions import (  # noqa: F401  (fixtures)
    PASSWORD,
    clock,
    engine,
    paths_in,
    set_up,
)

from jig import ssh
from jig.account import keys
from jig.paths import Paths

# A throwaway key made by ssh-keygen, and its fingerprint as `ssh-keygen -l` printed it.
PLAIN = """-----BEGIN OPENSSH PRIVATE KEY-----
b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW
QyNTUxOQAAACAOpTpykgukL/Xv/g3/huieU9GM73DfTGyJhy+Zyshf/wAAAJBc6dupXOnb
qQAAAAtzc2gtZWQyNTUxOQAAACAOpTpykgukL/Xv/g3/huieU9GM73DfTGyJhy+Zyshf/w
AAAEAY5AOLy7fLFWRoba8kWe98315RJNxW1QxRdt4wVuCSQQ6lOnKSC6Qv9e/+Df+G6J5T
0YzvcN9MbImHL5nKyF//AAAAB3BsYWluQHgBAgMEBQY=
-----END OPENSSH PRIVATE KEY-----
"""
PLAIN_PUBLIC = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIA6lOnKSC6Qv9e/+Df+G6J5T0YzvcN9MbImHL5nKyF//"
PLAIN_FINGERPRINT = "SHA256:D8hBr168aqg4gKtYUqZJFXoQZ3HmIuhEY5M5cczzSXA"


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def stored(paths: Paths) -> dict:
    return json.loads(paths.ssh_keys.read_text())


def body_lines(private: str) -> list[str]:
    """A private key's base64 lines, any of which in a response would be a leak."""
    return [x for x in private.splitlines() if x and not x.startswith("-----")]


def leaks(text: str, privates: list[str]) -> bool:
    return "PRIVATE KEY" in text or any(x in text for p in privates for x in body_lines(p))


def test_keys_made_imported_changed_and_deleted(tmp_path):
    c = client(tmp_path)
    paths = Paths.under(tmp_path)
    seen: list[str] = []

    def call(r):
        seen.append(r.text)
        return ok(r)

    made = call(c.post("/api/ssh/keys", json={"name": "Laptop", "comment": "me@laptop"}))
    assert made["type"] == "ed25519" and made["bits"] == 256 and made["state"] == "active"
    assert made["fingerprint"].startswith("SHA256:") and "=" not in made["fingerprint"]
    assert made["public_key"].startswith("ssh-ed25519 AAAA")
    assert made["public_key"].endswith(" me@laptop") and not made["locked"]
    assert made["hosts"] == [] and made["rotate_after"] is None
    # The file is the user's alone; with no account to seal with, the private half is plain, as
    # the secrets are (docs/architecture/sign-in/account.md#turning-it-off).
    assert stat.S_IMODE(paths.ssh_keys.stat().st_mode) == 0o600
    private = stored(paths)["private"][made["id"]]
    assert private.startswith("-----BEGIN OPENSSH PRIVATE KEY-----")

    # Imported from ssh-keygen's text: the same public half and fingerprint ssh-keygen gives.
    imported = call(
        c.post(
            "/api/ssh/keys/import",
            json={"text": PLAIN, "hosts": ["github.com", "*.example.org"], "rotate_after": 90},
        )
    )
    assert imported["public_key"] == PLAIN_PUBLIC and imported["fingerprint"] == PLAIN_FINGERPRINT
    assert imported["hosts"] == ["github.com", "*.example.org"] and imported["rotate_after"] == 90
    # The same key again is refused, by its fingerprint, whatever it's called.
    r = c.post("/api/ssh/keys/import", json={"text": PLAIN, "name": "Again"})
    assert r.status_code == 400 and PLAIN_FINGERPRINT in r.json()["detail"]
    # A public key isn't a private one, and nothing is nothing.
    r = c.post("/api/ssh/keys/import", json={"text": PLAIN_PUBLIC})
    assert r.status_code == 400 and "public key" in r.json()["detail"]
    assert c.post("/api/ssh/keys/import", json={}).status_code == 400

    # Edited: its name, comment, hosts and Rotate After; nothing else.
    id = imported["id"]
    edited = call(
        c.patch(
            f"/api/ssh/keys/{id}",
            json={"name": "GitHub", "comment": "ci", "hosts": "github.com, gitlab.com"},
        )
    )
    assert edited["name"] == "GitHub" and edited["public_key"] == PLAIN_PUBLIC + " ci"
    assert edited["hosts"] == ["github.com", "gitlab.com"]
    assert edited["fingerprint"] == PLAIN_FINGERPRINT
    edited = call(c.patch(f"/api/ssh/keys/{id}", json={"rotate_after": None, "hosts": []}))
    assert edited["rotate_after"] is None and edited["hosts"] == []
    for bad in (
        {"public": "ssh-rsa AAAA"},
        {"hosts": ["two words"]},
        {"rotate_after": -3},
        {"name": " "},
    ):
        assert c.patch(f"/api/ssh/keys/{id}", json=bad).status_code == 400, bad
    assert c.patch("/api/ssh/keys/nothing", json={"name": "x"}).status_code == 404

    got = call(c.get(f"/api/ssh/keys/{id}/public"))
    assert got == {
        "id": id,
        "name": "GitHub",
        "public_key": PLAIN_PUBLIC + " ci",
        "fingerprint": PLAIN_FINGERPRINT,
    }
    listed = call(c.get("/api/ssh/keys"))["keys"]
    assert [k["id"] for k in listed] == [made["id"], id]

    gone = call(c.delete(f"/api/ssh/keys/{made['id']}"))
    assert gone["id"] == made["id"]
    assert list(stored(paths)["private"]) == [id]
    assert c.delete(f"/api/ssh/keys/{made['id']}").status_code == 404

    # No response, nor the log, ever held a private half.
    privates = [private, PLAIN, stored(paths)["private"][id]]
    assert not any(leaks(t, privates) for t in seen)
    assert not leaks((paths.logs / "jig.log").read_text(), privates)


def test_rsa_pem_files_and_passphrases(tmp_path):
    c = client(tmp_path)
    paths = Paths.under(tmp_path)
    made = ok(c.post("/api/ssh/keys", json={"type": "rsa"}))
    assert made["type"] == "rsa" and made["bits"] == 4096 and made["name"] == "RSA key"
    assert c.post("/api/ssh/keys", json={"type": "dsa"}).status_code == 400

    # PEM, protected with a passphrase, from a file in the files folder.
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.BestAvailableEncryption(b"secret words")
    )
    paths.files.mkdir(parents=True, exist_ok=True)
    (paths.files / "id_rsa").write_bytes(pem)
    r = c.post("/api/ssh/keys/import", json={"path": "id_rsa"})
    assert r.status_code == 400 and "passphrase" in r.json()["detail"]
    r = c.post("/api/ssh/keys/import", json={"path": "id_rsa", "passphrase": "wrong"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "wrong_passphrase"
    done = ok(c.post("/api/ssh/keys/import", json={"path": "id_rsa", "passphrase": "secret words"}))
    assert done["name"] == "id_rsa" and done["type"] == "rsa" and done["bits"] == 2048
    # Kept without its passphrase, which went nowhere.
    assert "secret words" not in paths.ssh_keys.read_text()
    assert "secret words" not in (paths.logs / "jig.log").read_text()
    # Too weak a key is refused, and text and a file together.
    weak = rsa.generate_private_key(public_exponent=65537, key_size=1024)
    text = weak.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption())
    r = c.post("/api/ssh/keys/import", json={"text": text.decode()})
    assert r.status_code == 400 and "1024" in r.json()["detail"]
    r = c.post("/api/ssh/keys/import", json={"text": PLAIN, "path": "id_rsa"})
    assert r.status_code == 400


def test_a_passphrase_in_openssh_s_own_format_opens_the_key(tmp_path):
    c = client(tmp_path)
    key = ed25519.Ed25519PrivateKey.generate()
    text = key.private_bytes(
        ser.Encoding.PEM, ser.PrivateFormat.OpenSSH, ser.BestAvailableEncryption(b"pwpwpw")
    ).decode()
    public = key.public_key().public_bytes(ser.Encoding.OpenSSH, ser.PublicFormat.OpenSSH)
    r = c.post("/api/ssh/keys/import", json={"text": text})
    assert r.status_code == 400 and "passphrase" in r.json()["detail"]
    r = c.post("/api/ssh/keys/import", json={"text": text, "passphrase": "wrong"})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "wrong_passphrase"
    done = ok(c.post("/api/ssh/keys/import", json={"text": text, "passphrase": "pwpwpw"}))
    assert done["type"] == "ed25519" and done["public_key"] == public.decode()
    # Kept without its passphrase, sealed instead (here, with no account, plain).
    kept = json.loads(Paths.under(tmp_path).ssh_keys.read_text())["private"][done["id"]]
    assert ssh.read(kept).fingerprint == done["fingerprint"]
    assert "pwpwpw" not in Paths.under(tmp_path).ssh_keys.read_text()


def test_the_nodes_never_give_a_private_half(tmp_path):
    with client(tmp_path) as c:
        paths = Paths.under(tmp_path)
        made = one(
            c,
            "system.import_ssh_key",
            {"text": PLAIN, "name": "Deploy", "hosts": ["git.example.org"]},
            "fingerprint",
        )
        assert made["outputs"]["r"] == PLAIN_FINGERPRINT
        id = c.get("/api/ssh/keys").json()["keys"][0]["id"]
        kept = stored(paths)["private"][id]
        outs = [made]
        outs.append(one(c, "system.get_public_key", {"key": id}, "public_key"))
        assert outs[-1]["outputs"]["r"] == PLAIN_PUBLIC
        outs.append(one(c, "system.list_ssh_keys", {}, "keys", "json"))
        assert outs[-1]["outputs"]["r"][0]["hosts"] == ["git.example.org"]
        outs.append(
            one(c, "system.edit_ssh_key", {"key": id, "changes": {"comment": "deploy"}}, "key")
        )
        assert c.get(f"/api/ssh/keys/{id}/public").json()["public_key"].endswith(" deploy")
        outs.append(one(c, "system.create_ssh_key", {"name": "New"}, "public_key"))
        assert outs[-1]["outputs"]["r"].startswith("ssh-ed25519 ")
        new = next(k for k in c.get("/api/ssh/keys").json()["keys"] if k["name"] == "New")
        outs.append(one(c, "system.delete_ssh_key", {"key": id}, "key"))
        assert outs[-1]["outputs"]["r"] == id
        privates = [PLAIN, kept, stored(paths)["private"][new["id"]]]
        assert not any(leaks(json.dumps(o), privates) for o in outs)
        # The import's pasted text is secret: the run's record keeps it out of the log.
        assert not leaks((paths.logs / "jig.log").read_text(), privates)


def test_a_backup_never_carries_a_key(tmp_path):
    with client(tmp_path) as c:
        paths = Paths.under(tmp_path)
        ok(c.post("/api/ssh/keys/import", json={"text": PLAIN}))
        ok(c.post("/api/backup", json={"path": "backup.jig", "chats": False, "database": False}))
        written = (paths.files / "backup.jig").read_bytes()
        assert PLAIN_FINGERPRINT.encode() not in written
        assert not any(x.encode() in written for x in body_lines(PLAIN))


def test_keys_sealed_and_locked_as_secrets_are(engine, tmp_path):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        # Kept before there was an account: plain, then sealed when setup gives the data key.
        before = c.app.state.ops.import_ssh_key(PLAIN, name="Before")  # type: ignore[attr-defined]
        plain = stored(paths)["private"][before["id"]]
        assert plain.startswith("-----BEGIN OPENSSH PRIVATE KEY-----")
        set_up(c, paths)
        assert set(stored(paths)["private"][before["id"]]) == {"sealed"}
        made = ok(c.post("/api/ssh/keys", json={"name": "After"}))
        assert set(stored(paths)["private"][made["id"]]) == {"sealed"}
        assert "PRIVATE KEY" not in paths.ssh_keys.read_text()

    # Restarted: listed and changed while locked, but nothing new kept until unlocked.
    app = engine()
    with TestClient(app, cookies=c.cookies, headers=dict(c.headers)) as again:
        listed = ok(again.get("/api/ssh/keys"))["keys"]
        assert [k["locked"] for k in listed] == [True, True]
        ok(again.patch(f"/api/ssh/keys/{made['id']}", json={"hosts": ["example.org"]}))
        r = again.post("/api/ssh/keys", json={"name": "Locked"})
        assert r.status_code == 400 and "locked" in r.json()["detail"]
        assert again.post("/api/ssh/keys/import", json={"text": PLAIN}).status_code == 400
        # The agent is made due only once the key is in place, so it lends both keys; and
        # taken away (`jig reset-password`), it's due with none to lend.
        ops = app.state.ops
        due_with: list[list[str]] = []
        was_due = ops._ssh_agent_due
        ops._ssh_agent_due = lambda: (
            due_with.append(sorted(k.id for k, _ in ops.ssh_keys.lendable())),
            was_due(),
        )
        ok(again.post("/api/account/unlock", json={"password": PASSWORD}))
        assert due_with == [sorted([before["id"], made["id"]])]
        key = app.state.account.data_key
        app.state.account.data_key = None
        assert due_with[-1] == []
        app.state.account.data_key = key
        assert due_with[-1] == sorted([before["id"], made["id"]])
        assert not any(k["locked"] for k in ok(again.get("/api/ssh/keys"))["keys"])
        ok(again.post("/api/ssh/keys", json={"name": "Unlocked"}))
        # Each private half opens with the data key under its own id, and no other.
        ssh_keys = app.state.ops.ssh_keys
        assert ssh_keys.private.get(before["id"]) == plain
        data = stored(paths)
        data["private"][made["id"]] = data["private"][before["id"]]
        paths.ssh_keys.write_text(json.dumps(data))
        assert ssh_keys.private.get(made["id"]) is None


def test_delete_everything_deletes_the_keys(tmp_path):
    with client(tmp_path) as c:
        ok(c.post("/api/ssh/keys/import", json={"text": PLAIN}))
        assert c.post("/api/delete-everything", json={"confirm": "Delete Everything"}).is_success
        assert ok(c.get("/api/ssh/keys"))["keys"] == []
        assert not Paths.under(tmp_path).ssh_keys.exists()


class Sealer:
    def __init__(self, key: bytes | None):
        self.key = key

    def sealing(self) -> bool:
        return True


def test_a_new_data_key_seals_them_again_and_one_it_cant_open_goes(tmp_path):
    old, new = keys.new_data_key(), keys.new_data_key()
    file = tmp_path / "ssh_keys.json"
    kept = ssh.SshKeys(file, Sealer(old))
    a = kept.add(ssh.read(PLAIN), "A")
    b = kept.add(ssh.make(), "B")
    kept.reseal(old, new)
    again = ssh.SshKeys(file, Sealer(new))
    assert again.private.get(a.id) is not None and again.private.get(b.id) is not None
    # A reset without the recovery key left them: a key that can't be opened goes, named.
    assert [k.name for k in ssh.SshKeys(file, Sealer(old)).use_key(old)] == ["A", "B"]
    assert again.items() == [] and stored_at(file)["private"] == {}


def stored_at(file) -> dict:
    return json.loads(file.read_text())


def test_an_ecdsa_key_on_a_curve_openssh_doesnt_take_is_refused(tmp_path):
    k1 = ec.generate_private_key(ec.SECP256K1())
    pem = k1.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()).decode()
    with client(tmp_path) as c:
        r = c.post("/api/ssh/keys/import", json={"text": pem})
        assert r.status_code == 400, r.text
        assert "secp256k1" in r.json()["detail"] and "nistp256" in r.json()["detail"]
        p256 = ec.generate_private_key(ec.SECP384R1())
        text = p256.private_bytes(
            ser.Encoding.PEM, ser.PrivateFormat.TraditionalOpenSSL, ser.NoEncryption()
        ).decode()
        assert ok(c.post("/api/ssh/keys/import", json={"text": text}))["bits"] == 384
