"""JIG's ssh-agent and what uses it (docs/architecture/ssh-keys/agent.md#the-agent): the keys lent
to a real ssh-agent of JIG's own and taken out as they go, its socket given to Run Command and
Python Script, Git's SSH options (JIG's known hosts, a key's own hosts), ssh's refusals in words, a
locked key failing as a locked secret does, and Windows and a missing OpenSSH said plainly. A
stand-in ssh and ssh-keyscan on PATH answer, so nothing reaches the network, and the developer's
own agent and ~/.ssh are never used: every test has a home and an environment of its own."""

from __future__ import annotations

import asyncio
import os
import shutil
import socket
import stat
import subprocess
import time
from pathlib import Path

import pytest
from test_files import SETTINGS

from jig import ssh
from jig.environment import Environment
from jig.log import EngineLog
from jig.operations import Operations
from jig.operations.errors import Invalid, Unavailable
from jig.paths import Paths
from jig.ssh import agent as agent_module
from jig.ssh import lending


def can_listen() -> bool:
    """Whether a Unix socket can be made here: a sandbox may refuse it."""
    try:
        folder = agent_module.private_folder()
    except agent_module.AgentFailed:
        return False
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.bind(str(folder / "try"))
        return True
    except OSError:
        return False
    finally:
        shutil.rmtree(folder, ignore_errors=True)


HAS_AGENT = bool(shutil.which("ssh-agent") and shutil.which("ssh-add")) and can_listen()
needs_agent = pytest.mark.skipif(
    not HAS_AGENT, reason="OpenSSH's ssh-agent isn't installed, or no Unix socket can be made"
)
needs_git = pytest.mark.skipif(not shutil.which("git"), reason="Git isn't installed")

# The stand-in ssh: writes its arguments and SSH_AUTH_SOCK beside itself, then says what ssh says
# of a host it doesn't know.
SSH = """#!/bin/sh
here=$(dirname "$0")
printf '%s\\n' "$@" > "$here/args"
printf '%s' "$SSH_AUTH_SOCK" > "$here/sock"
for a; do before=$last; last=$a; done
echo "No ED25519 host key is known for ${before#*@} and you have requested strict checking." >&2
echo "Host key verification failed." >&2
exit 255
"""
KEYSCAN = """#!/bin/sh
here=$(dirname "$0")
[ -f "$here/offered" ] && cat "$here/offered"
exit 0
"""
HOST_KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIA6lOnKSC6Qv9e/+Df+G6J5T0YzvcN9MbImHL5nKyF//"


def make_ops(folder: Path, path: str | None = None) -> Operations:
    paths = Paths.under(folder)
    paths.prepare()
    home = folder / "home"
    home.mkdir(exist_ok=True)
    (home / "gitconfig").write_text("[init]\n\tdefaultBranch = main\n")
    environ = {
        "PATH": os.environ["PATH"] if path is None else path,
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(home / "gitconfig"),
    }
    ops = Operations(paths, Environment(paths.settings, environ), EngineLog(), lambda: SETTINGS)
    paths.files.mkdir(parents=True, exist_ok=True)
    return ops


def stand_ins(folder: Path) -> Path:
    """A bin with the stand-in ssh and ssh-keyscan, first on the PATH."""
    bin = folder / "bin"
    bin.mkdir()
    for name, text in (("ssh", SSH), ("ssh-keyscan", KEYSCAN)):
        (bin / name).write_text(text)
        (bin / name).chmod(0o755)
    (bin / "offered").write_text(f"example.invalid {HOST_KEY}\n")
    return bin


def listed(sock: str) -> str:
    env = {"PATH": os.environ["PATH"], "SSH_AUTH_SOCK": sock}
    done = subprocess.run(["ssh-add", "-l"], env=env, capture_output=True, text=True, timeout=10)
    return done.stdout


@needs_agent
def test_keys_lent_to_an_agent_of_jigs_own_and_taken_out(tmp_path):
    ops = make_ops(tmp_path)
    one = ops.create_ssh_key("One")
    two = ops.create_ssh_key("Two", type="rsa")

    async def go():
        assert ops.ssh_agent_env() == {}
        await ops.ssh_agent_settled()
        sock = ops.ssh_agent_env()["SSH_AUTH_SOCK"]
        folder = Path(sock).parent
        assert stat.S_IMODE(folder.stat().st_mode) == 0o700 and len(sock) < 104
        keys = listed(sock)
        assert one["fingerprint"] in keys and two["fingerprint"] in keys
        # Only public halves are written; the private ones went in on standard input.
        files = [p for p in folder.iterdir() if p.is_file()]
        assert sorted(p.name for p in files if p.suffix == ".pub") == sorted(
            [f"{one['id']}.pub", f"{two['id']}.pub"]
        )
        assert not any("PRIVATE" in p.read_text() for p in files)
        assert ops.ssh_agent_status()["lent"] == sorted([one["id"], two["id"]])
        # Run Command and Python Script get the socket.
        echoed = await ops.run_command('printf %s "$SSH_AUTH_SOCK"', shell=True)
        assert echoed.stdout == sock
        out, _ = await ops.run_script(
            code="import os\nsock = os.environ.get('SSH_AUTH_SOCK')", outputs=["sock"]
        )
        assert out == {"sock": sock}

        ops.delete_ssh_key(one["id"])
        await ops.ssh_agent_settled()
        keys = listed(sock)
        assert one["fingerprint"] not in keys and two["fingerprint"] in keys
        ops.delete_ssh_key(two["id"])
        await ops.ssh_agent_settled()
        assert not folder.exists() and ops.ssh_agent_env() == {}

        ops.create_ssh_key("Three")
        await ops.ssh_agent_settled()
        sock = ops.ssh_agent_env()["SSH_AUTH_SOCK"]
        await ops.stop_ssh_agent()
        assert not Path(sock).exists() and not Path(sock).parent.exists()

    asyncio.run(go())


@needs_git
def test_git_given_known_hosts_and_unknown_hosts_named(tmp_path):
    bin = stand_ins(tmp_path)
    ops = make_ops(tmp_path / "with space", f"{bin}:{os.environ['PATH']}")

    async def go():
        with pytest.raises(Unavailable) as e:
            await ops.git_clone("ssh://git@example.invalid/x.git")
        said = str(e.value)
        assert "JIG doesn't know the SSH host example.invalid, which offers ssh-ed25519" in said
        assert ssh.keys.fingerprint(HOST_KEY) in said and "Add Known Host" in said
        args = (bin / "args").read_text().splitlines()
        home = tmp_path / "with space" / "home"
        known = f'"{ops.paths.known_hosts}"'
        assert args[:6] == [
            "-o",
            f'UserKnownHostsFile={known} "{home / ".ssh" / "known_hosts"}"',
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "BatchMode=yes",
        ]
        assert "IdentitiesOnly=yes" not in args and ops.ssh_agent_env() == {}
        # Without its fingerprints, when the scan gets none.
        (bin / "offered").unlink()
        with pytest.raises(Unavailable) as e:
            await ops.git_clone("git@example.invalid:x.git")
        assert "Scan SSH Host shows them" in str(e.value)

        # A user's own GIT_SSH_COMMAND is left as it is.
        ops.environment.set("GIT_SSH_COMMAND", f"{bin / 'ssh'} -o Theirs=yes")
        with pytest.raises(Unavailable):
            await ops.git_clone("ssh://git@example.invalid/x.git")
        assert (bin / "args").read_text().splitlines()[:2] == ["-o", "Theirs=yes"]

    asyncio.run(go())


@needs_agent
@needs_git
def test_git_given_a_hosts_own_key(tmp_path):
    bin = stand_ins(tmp_path)
    ops = make_ops(tmp_path, f"{bin}:{os.environ['PATH']}")
    ops.create_ssh_key("Anywhere")
    mine = ops.create_ssh_key("Mine", hosts=["*.invalid", "!other.invalid"])

    async def go():
        with pytest.raises(Unavailable):
            await ops.git_clone("ssh://git@example.invalid/x.git")
        args = (bin / "args").read_text().splitlines()
        public = ops.ssh_agent.public_file(mine["id"])
        assert args[6:10] == ["-o", "IdentitiesOnly=yes", "-i", str(public)]
        assert public is not None and public.read_text().startswith("ssh-ed25519 ")
        assert (bin / "sock").read_text() == ops.ssh_agent_env()["SSH_AUTH_SOCK"]

        # A host no key names: the key for any host alone.
        with pytest.raises(Unavailable):
            await ops.git_clone("git@other.invalid:x.git")
        args = (bin / "args").read_text().splitlines()
        assert "-i" in args and str(public) not in args
        await ops.stop_ssh_agent()

    asyncio.run(go())


@needs_git
def test_a_locked_key_fails_git_as_a_locked_secret_does(tmp_path):
    bin = stand_ins(tmp_path)
    ops = make_ops(tmp_path, f"{bin}:{os.environ['PATH']}")
    ops.environment.sealing = lambda: True
    ops.environment.key = os.urandom(32)
    ops.create_ssh_key("Work", hosts=["example.invalid"])
    ops.environment.key = None

    async def go():
        with pytest.raises(Invalid) as e:
            await ops.git_clone("ssh://example.invalid/x.git")
        assert "The secrets are locked until someone signs in" in str(e.value)
        assert "“Work”" in str(e.value)
        assert not (bin / "args").exists() and ops.ssh_agent_env() == {}
        # A host it isn't for runs, without it.
        with pytest.raises(Unavailable):
            await ops.git_clone("ssh://elsewhere.invalid/x.git")

    asyncio.run(go())


def test_without_openssh_or_on_windows_keys_are_not_lent(tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    ops = make_ops(tmp_path, str(empty))
    ops.create_ssh_key("Any")

    async def go():
        await ops.ssh_agent_settled()
        status = ops.ssh_agent_status()
        assert not status["running"] and "isn't installed" in status["why"]
        with pytest.raises(Unavailable) as e:
            await ops.git_clone("git@example.invalid:x.git")
        assert "isn't installed" in str(e.value)

        monkeypatch.setattr(agent_module, "PLATFORM", "win32")
        ops._ssh_agent_due()
        await ops.ssh_agent_settled()
        assert "on Windows" in ops.ssh_agent_status()["why"]

    asyncio.run(go())
    log = (ops.paths.logs / "jig.log").read_text() if (ops.paths.logs / "jig.log").exists() else ""
    assert log.count("isn't installed") <= 1


def test_ssh_remotes_and_hosts_read():
    remote = lending.remote
    assert remote("ssh://git@GitHub.com/a/b.git") == ("github.com", 22)
    assert remote("ssh://git@[::1]:2222/x") == ("::1", 2222)
    assert remote("git+ssh://host.example:2200/x") == ("host.example", 2200)
    assert remote("git@github.com:a/b.git") == ("github.com", 22)
    assert remote("github.com:a/b.git") == ("github.com", 22)
    assert remote("[git.example.org]:a/b") == ("git.example.org", 22)
    # Git's own `[host:port]:path`, so a key for `[host]:port` matches it.
    assert remote("[git.example.org:2222]:a/b") == ("git.example.org", 2222)
    assert remote("[git@git.example.org:2222]:a/b") == ("git.example.org", 2222)
    assert remote("git@[::1]:a/b") == ("::1", 22)
    for local in ("https://github.com/a/b", "/srv/repo.git", "file:///x", r"C:\repo", "./a:b"):
        assert remote(local) is None, local

    matches = lending.matches
    assert matches(["*.example.org"], "git.example.org")
    assert not matches(["*.example.org", "!old.example.org"], "old.example.org")
    assert matches(["[git.example.org]:2222"], "git.example.org", 2222)
    assert not matches(["[git.example.org]:2222"], "git.example.org", 22)
    assert not matches(["!x"], "y")


def test_ssh_refusals_read():
    unknown = lending.refusal(
        "No ECDSA host key is known for [git.example.org]:2222 and you have requested strict "
        "checking.\nHost key verification failed.\nfatal: Could not read from remote repository."
    )
    assert unknown == lending.Refusal("unknown", "git.example.org", 2222)
    changed = lending.refusal(
        "@@@@\n@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @\n@@@@\n"
        "The fingerprint for the ED25519 key sent by the remote host is\n"
        "SHA256:D8hBr168aqg4gKtYUqZJFXoQZ3HmIuhEY5M5cczzSXA.\n"
        "Host key for github.com has changed and you have requested strict checking.\n"
        "Host key verification failed."
    )
    assert changed == lending.Refusal(
        "changed", "github.com", 22, "SHA256:D8hBr168aqg4gKtYUqZJFXoQZ3HmIuhEY5M5cczzSXA"
    )
    refused = lending.refusal("git@github.com: Permission denied (publickey).")
    assert refused == lending.Refusal("keys", "github.com")
    assert lending.refusal("fatal: repository not found") is None


def test_git_ssh_command_quotes_paths():
    command = lending.command(['"/a b/known_hosts"', "/h/.ssh/known_hosts"], [Path("/k y/1.pub")])
    assert command == (
        "ssh -o 'UserKnownHostsFile=\"/a b/known_hosts\" /h/.ssh/known_hosts' "
        "-o StrictHostKeyChecking=yes -o BatchMode=yes -o IdentitiesOnly=yes -i '/k y/1.pub'"
    )


def test_sweep_removes_only_old_unanswered_folders(tmp_path, monkeypatch):
    agents = agent_module
    monkeypatch.setattr(agents, "places", lambda: [str(tmp_path)])
    old, young = tmp_path / "jig-ssh-old", tmp_path / "jig-ssh-young"
    other = tmp_path / "not-jig"
    for folder in (old, young, other):
        folder.mkdir()
    long_ago = time.time() - 3600
    for folder in (old, other):
        os.utime(folder, (long_ago, long_ago))
    assert agents.sweep() == [old]
    assert not old.exists() and young.exists() and other.exists()
