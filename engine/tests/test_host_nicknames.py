"""Host nicknames (docs/architecture/ssh-keys/hosts.md#host-nicknames): a nickname for a known host
added, listed and removed through the API and the nodes, kept in JIG's own SSH config beside its
known_hosts, and given to the programs JIG starts: `ssh`, `scp` and `sftp` of JIG's first on their
PATH, and Git's ssh with `-F`. A stand-in ssh answers, and nothing reads the user's ~/.ssh."""

from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path

from test_known_hosts import ed
from test_operations import client, one
from test_ssh_agent import make_ops
from test_ssh_keys import ok

from jig.operations import Operations
from jig.paths import Paths
from jig.ssh import nicknames

# The stand-in ssh: writes its arguments beside itself.
SSH = """#!/bin/sh
printf '%s\\n' "$@" > "$(dirname "$0")/args"
"""


def ops_with_host(folder: Path) -> tuple[Operations, Path]:
    """Operations with a stand-in ssh first on the PATH, and build.example.org a known host."""
    bin = folder / "bin"
    bin.mkdir()
    (bin / "ssh").write_text(SSH)
    (bin / "ssh").chmod(0o755)
    ops = make_ops(folder, f"{bin}{os.pathsep}{os.environ['PATH']}")
    ops.import_known_hosts(f"build.example.org {ed()}")
    return ops, bin


def test_a_nickname_added_for_a_known_host_listed_and_removed(tmp_path):
    c = client(tmp_path)
    paths = Paths.under(tmp_path)
    body = {"nickname": "Work", "host": "build.example.org", "port": 2222, "user": "deploy"}

    # Only for a known host.
    r = c.post("/api/ssh/nicknames", json=body)
    assert r.status_code == 400 and "add it to the known hosts first" in r.json()["detail"]
    assert not paths.ssh_config.exists()

    ok(c.post("/api/ssh/hosts/import", json={"text": f"[build.example.org]:2222 {ed()}"}))
    added = ok(c.post("/api/ssh/nicknames", json=body))
    assert added["nickname"] == "work" and added["new"] and added["known"]
    assert added["target"] == "deploy@[build.example.org]:2222"
    listed = ok(c.get("/api/ssh/nicknames"))["nicknames"]
    assert [(n["nickname"], n["host"], n["port"], n["user"]) for n in listed] == [
        ("work", "build.example.org", 2222, "deploy")
    ]

    # JIG's own config: the block, then every host again with the user's own config included.
    text = paths.ssh_config.read_text()
    assert "Host work\n" in text and "\tHostName build.example.org\n" in text
    assert "\tPort 2222\n" in text and "\tUser deploy\n" in text
    assert f"\tUserKnownHostsFile {paths.known_hosts.as_posix()} ~/.ssh/known_hosts\n" in text
    assert text.endswith("Match all\nInclude ~/.ssh/config\nInclude /etc/ssh/ssh_config\n")
    assert os.stat(paths.ssh_config).st_mode & 0o777 == 0o600

    # The same again changes nothing; the nickname for anything else is refused.
    again = ok(c.post("/api/ssh/nicknames", json=body))
    assert not again["new"] and again["added"] == added["added"]
    r = c.post("/api/ssh/nicknames", json={**body, "user": "root"})
    assert r.status_code == 400 and "remove it first" in r.json()["detail"]

    # Nothing ssh could read as an option or a pattern.
    for bad in ({"nickname": "-oProxyCommand=x"}, {"nickname": "a*"}, {"user": "-l"}):
        r = c.post("/api/ssh/nicknames", json={**body, **bad})
        assert r.status_code == 400, bad

    # Its host removed, it's listed as unknown, until it's removed too.
    ok(c.delete("/api/ssh/hosts/build.example.org", params={"port": 2222}))
    assert not ok(c.get("/api/ssh/nicknames"))["nicknames"][0]["known"]
    gone = ok(c.delete("/api/ssh/nicknames/work"))
    assert gone["target"] == "deploy@[build.example.org]:2222"
    assert not paths.ssh_config.exists()
    assert c.delete("/api/ssh/nicknames/work").status_code == 404
    log = (paths.logs / "jig.log").read_text()
    assert "Added the SSH host nickname work" in log and "Removed the SSH host nickname" in log


def test_the_nodes_add_and_remove_a_nickname(tmp_path):
    c = client(tmp_path)
    ok(c.post("/api/ssh/hosts/import", json={"text": f"github.com {ed()}"}))
    values = {"nickname": "gh", "host": "github.com", "user": "git"}
    assert one(c, "system.add_host_nickname", values, "nickname")["outputs"]["r"] == "gh"
    out = one(c, "system.remove_host_nickname", {"nickname": "gh"}, "target")
    assert out["outputs"]["r"] == "git@github.com"


def test_a_block_written_by_hand_is_left_out():
    text = (
        "Host ok\n\t# added:2026-11-29T10:00:00+00:00\n\tHostName example.org\n\tPort 22\n"
        "Host bad*\n\tHostName example.org\n"
        "Host worse\n\tHostName -oProxyCommand=x\n"
        "Match all\nInclude ~/.ssh/config\nHost after\n\tHostName example.org\n"
    )
    found = nicknames.parse(text)
    assert [(n.nickname, n.host, n.added) for n in found] == [
        ("ok", "example.org", "2026-11-29T10:00:00+00:00")
    ]


def test_programs_given_jigs_ssh_and_git_its_config(tmp_path):
    ops, bin = ops_with_host(tmp_path)
    assert "ssh-bin" not in ops._program_env()["PATH"]
    ops.add_host_nickname("work", "build.example.org", 22, "deploy")

    env = ops._program_env()
    first = env["PATH"].split(os.pathsep)[0]
    assert first == str(ops.paths.cache / "ssh-bin")
    # JIG's ssh runs the real one with -F, the nickname as given.
    done = subprocess.run(
        ["ssh", "work", "true"], env=env, capture_output=True, text=True, timeout=10
    )
    assert done.returncode == 0, done.stderr
    assert (bin / "args").read_text().splitlines() == [
        "-F",
        str(ops.paths.ssh_config),
        "work",
        "true",
    ]

    # Git's ssh gets -F too, and a nickname's host is its keys' host.
    command = asyncio.run(ops._git_ssh("git@work:x.git", env))["GIT_SSH_COMMAND"]
    assert command.startswith(f"ssh -F {ops.paths.ssh_config.as_posix()} -o ")
    assert ops.nicknamed("work", 22) == ("build.example.org", 22)
    assert ops.nicknamed("work", 2200) == ("build.example.org", 2200)

    # The last one removed: programs get their own PATH again.
    ops.remove_host_nickname("work")
    assert "ssh-bin" not in ops._program_env()["PATH"]


def test_scripts_outlive_the_config_and_find_ssh_at_run_time(tmp_path):
    ops, bin = ops_with_host(tmp_path)
    ops.add_host_nickname("work", "build.example.org", 22, "deploy")
    env = ops._program_env()
    script = ops.paths.cache / "ssh-bin" / "ssh"
    text = script.read_text()
    # The same for a program with another PATH, and nothing of either one's in it.
    folder, config = ops.paths.cache / "ssh-bin", ops.paths.ssh_config
    other = nicknames.wrappers(folder, config, {"PATH": "/usr/bin"})
    assert script.read_text() == text and str(bin) not in text and other

    # The last nickname removed: scripts already handed out still run, without -F.
    ops.remove_host_nickname("work")
    assert not ops.paths.ssh_config.exists()
    done = subprocess.run(["ssh", "work"], env=env, capture_output=True, text=True, timeout=10)
    assert done.returncode == 0, done.stderr
    assert (bin / "args").read_text().splitlines() == ["work"]

    # No real program on the PATH: a clear message.
    done = subprocess.run(
        [str(script), "x"], env={"PATH": str(script.parent)}, capture_output=True, text=True
    )
    assert done.returncode == 127 and "no ssh found" in done.stderr
