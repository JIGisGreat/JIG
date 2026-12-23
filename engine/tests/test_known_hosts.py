"""Known hosts (docs/architecture/ssh-keys/hosts.md#known-hosts): a host scanned and shown without
trusting it, trusted only by the fingerprints given, imported from known_hosts lines, listed and
removed, through the API and the nodes; a changed host key refused; names that could be read as
options never reaching ssh-keyscan. A stand-in ssh-keyscan on PATH answers, so nothing reaches
the network."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, ed25519
from test_operations import client, one
from test_ssh_keys import ok

from jig import ssh
from jig.paths import Paths

# The stand-in: writes the arguments it was given beside itself, and answers with `offered`.
KEYSCAN = """#!/bin/sh
here=$(dirname "$0")
printf '%s\\n' "$@" > "$here/args"
echo "# host:22 SSH-2.0-OpenSSH_9.6" >&2
[ -f "$here/offered" ] && cat "$here/offered"
exit 0
"""


def public(key) -> str:
    return key.public_bytes(ser.Encoding.OpenSSH, ser.PublicFormat.OpenSSH).decode()


def ed() -> str:
    return public(ed25519.Ed25519PrivateKey.generate().public_key())


def ecdsa() -> str:
    return public(ec.generate_private_key(ec.SECP256R1()).public_key())


class Host:
    """The stand-in ssh-keyscan's folder: what it offers, and what it was asked."""

    def __init__(self, folder: Path):
        self.bin = folder / "bin"
        self.bin.mkdir()
        program = self.bin / "ssh-keyscan"
        program.write_text(KEYSCAN)
        program.chmod(0o755)

    def offer(self, name: str, *keys: str) -> None:
        (self.bin / "offered").write_text("".join(f"{name} {k}\n" for k in keys))

    def args(self) -> list[str] | None:
        file = self.bin / "args"
        return file.read_text().splitlines() if file.exists() else None

    def forget(self) -> None:
        (self.bin / "args").unlink(missing_ok=True)

    def environ(self) -> dict[str, str]:
        return {"PATH": f"{self.bin}:{os.environ.get('PATH', '/usr/bin:/bin')}"}


@pytest.fixture(name="host")
def keyscan_host(tmp_path) -> Host:
    return Host(tmp_path)


def fp(key: str) -> str:
    return ssh.keys.fingerprint(key)


def test_a_host_scanned_trusted_by_fingerprint_listed_and_removed(tmp_path, host):
    c = client(tmp_path, host.environ())
    paths = Paths.under(tmp_path)
    a, b = ed(), ecdsa()
    host.offer("github.com", a, b)

    scanned = ok(c.post("/api/ssh/hosts/scan", json={"host": "GitHub.com"}))
    assert host.args() == ["-p", "22", "-T", "10", "--", "github.com"]
    assert scanned["name"] == "github.com" and not scanned["known"] and not scanned["changed"]
    assert [(k["type"], k["fingerprint"], k["status"]) for k in scanned["keys"]] == [
        ("ssh-ed25519", fp(a), "new"),
        ("ecdsa-sha2-nistp256", fp(b), "new"),
    ]
    # A scan trusts nothing.
    assert not paths.known_hosts.exists()

    # A fingerprint the host doesn't offer: nothing is trusted.
    r = c.post("/api/ssh/hosts", json={"host": "github.com", "fingerprints": [fp(ed())]})
    assert r.status_code == 400 and fp(a) in r.json()["detail"]
    assert c.post("/api/ssh/hosts", json={"host": "github.com"}).status_code == 400
    assert not paths.known_hosts.exists()

    # Given without SHA256: or with its padding, as people copy them.
    bare = fp(a).removeprefix("SHA256:") + "="
    added = ok(c.post("/api/ssh/hosts", json={"host": "github.com", "fingerprints": [bare]}))
    assert [k["fingerprint"] for k in added["added"]] == [fp(a)] and added["kept"] == []
    listed = ok(c.get("/api/ssh/hosts"))["hosts"]
    assert [(k["host"], k["port"], k["type"], k["fingerprint"]) for k in listed] == [
        ("github.com", 22, "ssh-ed25519", fp(a))
    ]
    assert listed[0]["key"] == a and listed[0]["added"].startswith("20")
    # OpenSSH's own format, the host plain, its date the comment ssh skips.
    lines = [x for x in paths.known_hosts.read_text().splitlines() if not x.startswith("#")]
    assert lines == [f"github.com {a} added:{listed[0]['added']}"]
    again = ok(c.post("/api/ssh/hosts", json={"host": "github.com", "fingerprints": [fp(a)]}))
    assert again["added"] == [] and [k["fingerprint"] for k in again["kept"]] == [fp(a)]

    scanned = ok(c.post("/api/ssh/hosts/scan", json={"host": "github.com"}))
    assert scanned["known"] and [k["status"] for k in scanned["keys"]] == ["kept", "new"]
    ok(c.post("/api/ssh/hosts", json={"host": "github.com", "fingerprints": [fp(b)]}))

    # The host's key changes: the scan says so, and the new one isn't trusted over the old.
    c2 = ed()
    host.offer("github.com", c2, b)
    scanned = ok(c.post("/api/ssh/hosts/scan", json={"host": "github.com"}))
    assert scanned["changed"] and scanned["keys"][0]["status"] == "changed"
    assert scanned["keys"][0]["kept_fingerprint"] == fp(a)
    # Refused with a code of its own, so Preferences warns of it rather than shows an error.
    r = c.post("/api/ssh/hosts", json={"host": "github.com", "fingerprints": [fp(c2)]})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "host_key_changed"
    said = r.json()["detail"]["message"]
    assert "someone may be in the way" in said and fp(a) in said and fp(c2) in said
    assert r.json()["message"]["values"]["kept"] == fp(a)

    # Removed by one key, then the new one trusted, then the whole host.
    r = c.delete("/api/ssh/hosts/github.com", params={"fingerprint": fp(a)})
    assert [k["fingerprint"] for k in ok(r)["removed"]] == [fp(a)]
    ok(c.post("/api/ssh/hosts", json={"host": "github.com", "fingerprints": [fp(c2)]}))
    gone = ok(c.delete("/api/ssh/hosts/github.com"))["removed"]
    assert {k["fingerprint"] for k in gone} == {fp(b), fp(c2)}
    assert ok(c.get("/api/ssh/hosts"))["hosts"] == []
    assert c.delete("/api/ssh/hosts/github.com").status_code == 404
    log = (paths.logs / "jig.log").read_text()
    assert "Trusted the SSH host keys github.com ssh-ed25519" in log
    assert "Stopped trusting the SSH host keys" in log


def test_ports_as_openssh_writes_them_and_names_that_could_be_options(tmp_path, host):
    c = client(tmp_path, host.environ())
    paths = Paths.under(tmp_path)
    a = ed()
    host.offer("[git.example.org]:2222", a)
    scanned = ok(c.post("/api/ssh/hosts/scan", json={"host": "git.example.org", "port": 2222}))
    assert host.args() == ["-p", "2222", "-T", "10", "--", "git.example.org"]
    assert scanned["name"] == "[git.example.org]:2222" and scanned["port"] == 2222
    # As known_hosts writes it, the port in the host; Port beside it must agree.
    body = {"host": "[git.example.org]:2222", "fingerprints": [fp(a)], "timeout": 0}
    ok(c.post("/api/ssh/hosts", json=body))
    assert "-T" not in (host.args() or [])
    assert f"[git.example.org]:2222 {a} added:" in paths.known_hosts.read_text()
    r = c.post("/api/ssh/hosts/scan", json={"host": "[git.example.org]:2222", "port": 2200})
    assert r.status_code == 400
    # The same host on port 22 is another host.
    assert c.delete("/api/ssh/hosts/git.example.org").status_code == 404
    ok(c.delete("/api/ssh/hosts/git.example.org", params={"port": 2222}))

    host.forget()
    for bad in (
        "-oProxyCommand=touch pwned",
        "-p",
        "two words",
        "a,b",
        "*.example.org",
        "!example.org",
        "|1|c2FsdA==|aGFzaA==",
        "me@example.org",
        "example.org;id",
        "fe80::1%eth0",
        "",
        "-example.org",
        "example..org",
    ):
        r = c.post("/api/ssh/hosts/scan", json={"host": bad})
        assert r.status_code == 400, bad
    for port in (0.5, 70000, -1):
        assert c.post("/api/ssh/hosts/scan", json={"host": "a.org", "port": port}).status_code in (
            400,
            422,
        ), port
    assert host.args() is None
    # Addresses are kept as written compressed, IPv6 in brackets with a port.
    assert ssh.target("2001:DB8:0::1", 2222) == ("2001:db8::1", 2222)
    assert ssh.named("2001:db8::1", 2222) == "[2001:db8::1]:2222"
    assert ssh.target("[10.0.0.5]:2022") == ("10.0.0.5", 2022)


def test_known_hosts_lines_imported_checked_whole(tmp_path):
    c = client(tmp_path)
    paths = Paths.under(tmp_path)
    a, b, d = ed(), ecdsa(), ed()
    text = "\n".join(
        [
            "# from the server's owner",
            "",
            f"github.com,140.82.112.3 {a} a comment",
            f"[build.example.org]:2200 {b}",
        ]
    )
    done = ok(c.post("/api/ssh/hosts/import", json={"text": text}))
    assert [k["name"] for k in done["added"]] == [
        "github.com",
        "140.82.112.3",
        "[build.example.org]:2200",
    ]
    # One host to a line, so each can be removed alone; the pasted comment gives way to the date.
    lines = [x for x in paths.known_hosts.read_text().splitlines() if not x.startswith("#")]
    assert lines[0].startswith(f"github.com {a} added:") and lines[1].startswith("140.82.112.3 ")
    again = ok(c.post("/api/ssh/hosts/import", json={"text": f"github.com {a}"}))
    assert again["added"] == [] and len(again["kept"]) == 1

    before = paths.known_hosts.read_text()
    for bad, said in (
        (f"new.example.org {d}\n|1|c2FsdA==|aGFzaA== {a}", "Line 2: Hashed"),
        (f"@cert-authority *.example.org {a}", "@cert-authority"),
        (f"*.example.org {a}", "pattern"),
        ("example.org ssh-ed25519", "a host, a key type and the key"),
        (f"example.org ssh-rsa {a.split()[1]}", "isn't a ssh-rsa key"),
        ("example.org ssh-ed25519 not*base64", "base64"),
        ("example.org ssh-dss AAAAB3NzaC1kc3M=", "isn't a host key type"),
        ("# nothing", "no known_hosts line"),
    ):
        r = c.post("/api/ssh/hosts/import", json={"text": bad})
        assert r.status_code == 400 and said in r.json()["detail"], (bad, r.text)
    # A changed key, pasted, is refused as Add refuses it, with its code.
    r = c.post("/api/ssh/hosts/import", json={"text": f"new.example.org {d}\ngithub.com {ed()}"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "host_key_changed"
    assert "someone may be in the way" in r.json()["detail"]["message"]
    # Nothing kept from a paste with a wrong line in it.
    assert paths.known_hosts.read_text() == before

    if shutil.which("ssh-keygen"):
        # ssh reads the file as its own: ssh-keygen finds each host in it, offline.
        found = subprocess.run(
            ["ssh-keygen", "-F", "[build.example.org]:2200", "-f", str(paths.known_hosts)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert found.returncode == 0 and b.split()[1] in found.stdout


def test_the_nodes(tmp_path, host):
    a = ed()
    host.offer("example.org", a)
    with client(tmp_path, host.environ()) as c:
        scanned = one(c, "system.scan_ssh_host", {"host": "example.org"}, "fingerprints", "json")
        assert scanned["outputs"]["r"] == [fp(a)]
        changed = one(c, "system.scan_ssh_host", {"host": "example.org"}, "changed", "bool")
        assert changed["outputs"]["r"] is False
        added = one(
            c, "system.add_known_host", {"host": "example.org", "fingerprints": fp(a)}, "host"
        )
        assert added["outputs"]["r"] == "example.org"
        # No fingerprint, no trust: a node can't trust a host blindly.
        none = one(c, "system.add_known_host", {"host": "other.example.org"}, "host")
        assert "fingerprints" in none["outputs"].get("error", "")
        imported = one(
            c, "system.import_known_hosts", {"text": f"[b.example.org]:23 {ed()}"}, "hosts", "json"
        )
        assert imported["outputs"]["r"] == ["[b.example.org]:23"]
        listed = one(c, "system.list_known_hosts", {}, "names", "json")
        assert listed["outputs"]["r"] == ["example.org", "[b.example.org]:23"]
        removed = one(c, "system.remove_known_host", {"host": "[b.example.org]:23"}, "host")
        assert removed["outputs"]["r"] == "[b.example.org]:23"
        assert [k["name"] for k in ok(c.get("/api/ssh/hosts"))["hosts"]] == ["example.org"]


def test_without_ssh_keyscan_it_says_so(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    c = client(tmp_path, {"PATH": str(empty)})
    r = c.post("/api/ssh/hosts/scan", json={"host": "example.org"})
    assert r.status_code == 503 and "ssh-keyscan wasn't found" in r.json()["detail"]


def test_no_keys_from_a_host(tmp_path, host):
    c = client(tmp_path, host.environ())
    r = c.post("/api/ssh/hosts/scan", json={"host": "quiet.example.org"})
    assert r.status_code == 503 and "No SSH host keys came from" in r.json()["detail"]


def test_delete_everything_forgets_the_hosts(tmp_path):
    with client(tmp_path) as c:
        ok(c.post("/api/ssh/hosts/import", json={"text": f"example.org {ed()}"}))
        assert c.post("/api/delete-everything", json={"confirm": "Delete Everything"}).is_success
        assert ok(c.get("/api/ssh/hosts"))["hosts"] == []
        assert not Paths.under(tmp_path).known_hosts.exists()


def test_an_added_comment_that_isnt_a_date_is_dropped():
    key = ed()
    [kept] = ssh.parse(f"example.org {key} added:2026-11-27T18:04:11+00:00")
    assert kept.added == "2026-11-27T18:04:11+00:00"
    [odd] = ssh.parse(f"example.org {key} added:$(rm-rf)")
    assert odd.added == "" and "added:" not in odd.line()
