"""Rotating SSH keys (docs/architecture/ssh-keys/keys.md#rotation): Rotate keeps the old key as
replaced and lent, the new one taking its name, hosts and Rotate After; Install and Remove Public
Key run their fixed scripts through a stand-in ssh that runs them against a home of its own, so
what changes a host's authorized_keys is tried for real without a network; and a key due to be
rotated is one notification in the tray until it's rotated, dismissed or given another date.

JIG's agent is stood in for (`FakeAgent`), since a Unix socket can't be made in every sandbox;
`test_a_rotated_key_lent_by_a_real_agent` uses a real one where it can. The developer's own
agent and ~/.ssh are never used: every test has a home and an environment of its own."""

from __future__ import annotations

import asyncio
import json
import os
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec
from test_operations import client, one
from test_ssh_agent import HOST_KEY, KEYSCAN, listed, make_ops, needs_agent

from jig import ssh
from jig.operations import Operations
from jig.operations.errors import Invalid, NotFound, Unavailable
from jig.ssh import authorized, lending

# The stand-in ssh: keeps its arguments and standard input beside itself; says what ssh says of
# a host it doesn't know when `unknown` is there; otherwise runs the command it was given, the
# fixed script, as the host's shell would, with `remote` as the home.
SSH = """#!/bin/sh
here=$(dirname "$0")
printf '%s\\n' "$@" > "$here/args"
for a; do last=$a; done
if [ -f "$here/unknown" ]; then
  cat > "$here/stdin"
  echo "No ED25519 host key is known for host.invalid and you have requested strict checking." >&2
  echo "Host key verification failed." >&2
  exit 255
fi
tee "$here/stdin" | HOME="$here/remote" sh -c "$last"
"""


class FakeAgent:
    """JIG's agent as the operations see it: the keys it's given are lent, their public halves
    written beside a socket that isn't there."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)
        self.lent: set[str] = set()
        self.order: list[str] = []
        self.why = None

    def running(self) -> bool:
        return bool(self.lent)

    async def sync(self, wanted, env) -> None:
        self.order = list(wanted)
        self.lent = set(wanted)
        for id, (public, _) in wanted.items():
            (self.folder / f"{id}.pub").write_text(public + "\n")

    def public_file(self, id: str) -> Path:
        return self.folder / f"{id}.pub"

    def environ(self) -> dict[str, str]:
        return {"SSH_AUTH_SOCK": str(self.folder / "sock")} if self.lent else {}

    async def stop(self) -> None:
        self.lent = set()


def with_ssh(tmp_path: Path) -> tuple[Operations, Path, FakeAgent]:
    """Operations whose PATH has the stand-in ssh and ssh-keyscan first, and a stand-in agent."""
    bin = tmp_path / "bin"
    bin.mkdir(parents=True)
    for name, text in (("ssh", SSH), ("ssh-keyscan", KEYSCAN)):
        (bin / name).write_text(text)
        (bin / name).chmod(0o755)
    (bin / "offered").write_text(f"host.invalid {HOST_KEY}\n")
    (bin / "remote").mkdir()
    ops = make_ops(tmp_path / "jig", f"{bin}:{os.environ['PATH']}")
    agent = FakeAgent(tmp_path / "agent")
    ops.__dict__["ssh_agent"] = agent
    return ops, bin, agent


def kept_keys(ops: Operations) -> dict[str, dict]:
    return {k["id"]: k for k in ops.list_ssh_keys()}


def test_rotate_keeps_the_old_key_replaced_and_lent(tmp_path):
    ops, _, agent = with_ssh(tmp_path)
    old = ops.create_ssh_key("Deploy", comment="me@laptop", hosts=["*.invalid"], rotate_after=90)
    done = ops.rotate_ssh_key(old["id"])
    new, was = done["key"], done["replaced"]
    assert new["id"] != old["id"] and new["fingerprint"] != old["fingerprint"]
    assert (new["name"], new["comment"], new["hosts"], new["rotate_after"]) == (
        "Deploy",
        "me@laptop",
        ["*.invalid"],
        90,
    )
    assert new["type"] == "ed25519" and new["state"] == "active" and new["replaced_by"] == ""
    assert was["id"] == old["id"] and was["state"] == "replaced"
    assert was["replaced_by"] == new["id"] and was["fingerprint"] == old["fingerprint"]
    assert kept_keys(ops)[old["id"]]["state"] == "replaced"

    # Both lent, the active one first; Git to a host they're for offers the new one first.
    asyncio.run(ops.ssh_agent_settled())
    assert agent.order == [new["id"], old["id"]]
    for_host = lending.for_host(ops.ssh_keys.items(), "git.invalid")
    assert [k.id for k in for_host] == [new["id"], old["id"]]

    # A replaced key isn't rotated again; deleting it stops it being lent.
    with pytest.raises(Invalid, match="replaced already"):
        ops.rotate_ssh_key(old["id"])
    ops.delete_ssh_key(old["id"])
    asyncio.run(ops.ssh_agent_settled())
    assert agent.order == [new["id"]]
    with pytest.raises(NotFound):
        ops.rotate_ssh_key("nothere")


def test_rotate_keeps_rsa_and_makes_ecdsa_ed25519(tmp_path):
    ops = make_ops(tmp_path)
    rsa = ops.rotate_ssh_key(ops.create_ssh_key("Old server", type="rsa")["id"])["key"]
    assert (rsa["type"], rsa["bits"]) == ("rsa", 4096)
    pem = (
        ec.generate_private_key(ec.SECP256R1())
        .private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption())
        .decode()
    )
    curve = ops.import_ssh_key(text=pem, name="Curve")
    assert curve["type"] == "ecdsa"
    made = ops.rotate_ssh_key(curve["id"])["key"]
    assert (made["type"], made["name"]) == ("ed25519", "Curve")


def test_rotate_is_refused_while_the_secrets_are_locked(tmp_path):
    ops = make_ops(tmp_path)
    ops.environment.sealing = lambda: True
    ops.environment.key = os.urandom(32)
    k = ops.create_ssh_key("Work")
    ops.environment.key = None
    with pytest.raises(Invalid, match="The secrets are locked"):
        ops.rotate_ssh_key(k["id"])
    assert [x["state"] for x in ops.list_ssh_keys()] == ["active"]


def test_install_and_remove_run_their_scripts_on_the_host(tmp_path):
    ops, bin, _ = with_ssh(tmp_path)
    signer = ops.create_ssh_key("Old")
    new = ops.create_ssh_key("New", comment="me@laptop")
    remote = bin / "remote"
    keys = remote / ".ssh" / "authorized_keys"

    async def go():
        done = await ops.install_public_key(new["id"], "host.invalid", 2222, "deploy", signer["id"])
        assert done == {"key": new["id"], "host": "deploy@[host.invalid]:2222", "added": True}
        args = (bin / "args").read_text().splitlines()
        known = lending.known_files(ops.paths.known_hosts, ops.environ())
        assert args[:6] == [
            "-o",
            f"UserKnownHostsFile={' '.join(known)}",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "BatchMode=yes",
        ]
        public = str(ops.ssh_agent.public_file(signer["id"]))
        assert args[6:10] == ["-o", "IdentitiesOnly=yes", "-i", public]
        at = args.index("-p")
        assert args[at : at + 6] == ["-p", "2222", "-l", "deploy", "--", "host.invalid"]
        assert args[-1] == f"sh -c '{authorized.INSTALL}'"
        assert (bin / "stdin").read_text() == new["public_key"] + "\n"
        # Made as OpenSSH asks, and the line added once.
        assert stat.S_IMODE((remote / ".ssh").stat().st_mode) == 0o700
        assert stat.S_IMODE(keys.stat().st_mode) == 0o600
        assert keys.read_text() == new["public_key"] + "\n"
        again = await ops.install_public_key(new["id"], "host.invalid", 2222, "deploy")
        assert again["added"] is False and keys.read_text() == new["public_key"] + "\n"
        assert "IdentitiesOnly=yes" not in (bin / "args").read_text()

        # A file of its own: the key there under another comment and options is there already,
        # and a last line without its new line gets one.
        bare = new["public_key"].rsplit(" ", 1)[0]
        others = "ssh-ed25519 AAAAother one@x\n# a comment\nssh-rsa AAAArsa two@y"
        keys.write_text(f'{others.splitlines()[0]}\nfrom="10.0.0.1" {bare} elsewhere\n')
        keys.chmod(0o640)
        assert (await ops.install_public_key(new["id"], "host.invalid", 22, "deploy"))[
            "added"
        ] is False
        keys.write_text(others)
        assert (await ops.install_public_key(new["id"], "host.invalid", 22, "deploy"))["added"]
        assert keys.read_text() == others + "\n" + new["public_key"] + "\n"
        keys.write_text(f'{others}\n{bare} old-comment\nfrom="x" {bare}\n')

        # Removed whatever its comment, the other lines and the file's mode kept.
        gone = await ops.remove_public_key(new["id"], "host.invalid", 22, "deploy", signer["id"])
        assert gone == {"key": new["id"], "host": "deploy@host.invalid", "removed": True}
        assert keys.read_text() == others + "\n"
        assert stat.S_IMODE(keys.stat().st_mode) == 0o640
        assert not list((remote / ".ssh").glob("*.jig.*"))
        assert (await ops.remove_public_key(new["id"], "host.invalid", 22, "deploy"))[
            "removed"
        ] is False
        keys.unlink()
        assert (await ops.remove_public_key(new["id"], "host.invalid", 22, "deploy"))[
            "removed"
        ] is False
        assert not keys.exists()

    asyncio.run(go())
    log = (ops.paths.logs / "jig.log").read_text() if (ops.paths.logs / "jig.log").exists() else ""
    assert "PRIVATE" not in log


def test_what_install_is_given_is_checked_before_ssh_runs(tmp_path):
    ops, bin, _ = with_ssh(tmp_path)
    k = ops.create_ssh_key("Key")

    async def refused(**given):
        args = {"host": "host.invalid", "port": 22, "user": "deploy", **given}
        with pytest.raises((Invalid, NotFound)) as e:
            await ops.install_public_key(k["id"], **args)
        return str(e.value)

    async def go():
        assert "isn't a host's name" in await refused(host="-oProxyCommand=touch")
        assert "isn't a host's name" in await refused(host="a b")
        assert "is a pattern" in await refused(host="*.invalid")
        assert "A port is a whole number" in await refused(port=70000)
        assert "Give the user" in await refused(user="")
        for user in ("-oProxyCommand=x", "a;b", "a b", "$(id)", "x'y"):
            assert "isn't a user's name" in await refused(user=user)
        assert "There's no SSH key" in await refused(sign_with="nothere")
        with pytest.raises(NotFound):
            await ops.remove_public_key("nothere", "host.invalid", 22, "deploy")
        assert not (bin / "args").exists()

    asyncio.run(go())


def test_an_unknown_host_or_a_locked_key_is_said_plainly(tmp_path):
    ops, bin, _ = with_ssh(tmp_path)
    k = ops.create_ssh_key("Key")
    (bin / "unknown").write_text("")

    async def go():
        with pytest.raises(Unavailable) as e:
            await ops.install_public_key(k["id"], "host.invalid", 22, "deploy")
        said = str(e.value)
        assert "JIG doesn't know the SSH host host.invalid, which offers ssh-ed25519" in said
        assert ssh.keys.fingerprint(HOST_KEY) in said and "Add Known Host" in said
        assert not (bin / "remote" / ".ssh").exists()

    asyncio.run(go())

    locked, bin2, _ = with_ssh(tmp_path / "locked")
    locked.environment.sealing = lambda: True
    locked.environment.key = os.urandom(32)
    signer = locked.create_ssh_key("Work")
    locked.environment.key = None

    async def locked_out():
        with pytest.raises(Invalid, match="“Work” can't be used yet"):
            await locked.install_public_key(
                signer["id"], "host.invalid", 22, "deploy", signer["id"]
            )
        assert not (bin2 / "args").exists()

    asyncio.run(locked_out())


def aged(ops: Operations, id: str, days: float) -> None:
    """Key `id` made `days` ago, as if it had been."""
    data = json.loads(ops.paths.ssh_keys.read_text())
    for k in data["keys"]:
        if k["id"] == id:
            when = datetime.now(UTC) - timedelta(days=days)
            k["created"] = when.isoformat(timespec="seconds")
    ops.paths.ssh_keys.write_text(json.dumps(data))


def test_a_key_due_to_be_rotated_is_one_notification(tmp_path):
    ops = make_ops(tmp_path)
    k = ops.create_ssh_key("Deploy", rotate_after=30)
    ops.create_ssh_key("Never")
    seen: list[dict] = []
    ops.listeners.add(lambda e: seen.append(e))

    async def ssh_notices() -> list[dict]:
        return [n for n in await ops.list_notifications() if n["kind"] == "ssh_key"]

    async def go():
        assert await ssh_notices() == [] and not kept_keys(ops)[k["id"]]["due"]
        aged(ops, k["id"], 31)
        listed = kept_keys(ops)[k["id"]]
        assert listed["due"] and listed["due_at"]
        found = await ssh_notices()
        assert [(n["id"], n["name"], n["due"]) for n in found] == [
            (f"ssh_key:{k['id']}", "Deploy", listed["due_at"])
        ]
        # The engine's loop announces it once it comes, from start-up.
        watching = asyncio.ensure_future(ops.watch_notifications())
        await asyncio.sleep(0.05)
        watching.cancel()
        assert any(e.get("what") == "notifications" for e in seen)

        # Dismissed, it stays dismissed for that due date...
        assert (await ops.dismiss_notifications([f"ssh_key:{k['id']}"]))["dismissed"]
        assert await ssh_notices() == []
        # ...until its Rotate After changes it.
        ops.edit_ssh_key(k["id"], {"rotate_after": 20})
        assert len(await ssh_notices()) == 1

        # Rotated: the old key isn't due, and the new one starts again.
        done = ops.rotate_ssh_key(k["id"])
        assert await ssh_notices() == []
        assert not done["replaced"]["due"] and not done["key"]["due"]
        assert done["key"]["rotate_after"] == 20 and ops.notices.ssh == {}

    asyncio.run(go())


def test_the_nodes_and_endpoints(tmp_path):
    with client(tmp_path) as c:
        made = c.post("/api/ssh/keys", json={"name": "Deploy", "hosts": ["*.invalid"]}).json()
        rotated = one(c, "system.rotate_ssh_key", {"key": made["id"]}, "replaced")
        assert rotated["outputs"]["r"] == made["id"]
        keys = {k["id"]: k for k in c.get("/api/ssh/keys").json()["keys"]}
        new = next(k for k in keys.values() if k["state"] == "active")
        assert keys[made["id"]]["replaced_by"] == new["id"]
        r = c.post(f"/api/ssh/keys/{made['id']}/rotate")
        assert r.status_code == 400 and "replaced already" in r.text
        again = c.post(f"/api/ssh/keys/{new['id']}/rotate").json()
        assert again["replaced"]["id"] == new["id"]
        r = c.post(f"/api/ssh/keys/{new['id']}/install", json={"host": "-x", "user": "deploy"})
        assert r.status_code == 400 and "isn't a host's name" in r.text
        r = c.post(f"/api/ssh/keys/{new['id']}/uninstall", json={"host": "h.invalid", "user": ""})
        assert r.status_code == 400 and "Give the user" in r.text
        node = one(c, "system.install_public_key", {"key": new["id"], "host": "a b"}, "added")
        assert "isn't a host's name" in node["outputs"].get("error", "")


@needs_agent
def test_a_rotated_key_lent_by_a_real_agent(tmp_path):
    ops = make_ops(tmp_path)
    old = ops.create_ssh_key("Deploy")

    async def go():
        new = ops.rotate_ssh_key(old["id"])["key"]
        await ops.ssh_agent_settled()
        sock = ops.ssh_agent_env()["SSH_AUTH_SOCK"]
        keys = listed(sock)
        assert old["fingerprint"] in keys and new["fingerprint"] in keys
        ops.delete_ssh_key(old["id"])
        await ops.ssh_agent_settled()
        assert old["fingerprint"] not in listed(sock)
        await ops.stop_ssh_agent()

    asyncio.run(go())
