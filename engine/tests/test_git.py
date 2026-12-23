"""The Git nodes (docs/nodes/git.md), against real repositories in a scratch folder: a
bare one stands for the remote, so nothing reaches the network. Git's own settings are kept
out with a home of the test's own."""

import os
import shutil
import subprocess

import pytest
from helpers import link, node, sock
from test_files import SETTINGS, run_root

from jig import default_registry, git
from jig.environment import Environment
from jig.executor import NodeError
from jig.log import EngineLog
from jig.operations import Operations
from jig.paths import Paths

pytestmark = pytest.mark.skipif(not shutil.which("git"), reason="Git isn't installed")

ME = {"author_name": "Ada", "author_email": "ada@example.ca"}
OUTPUTS = {
    "git.status": {
        "branch": "string",
        "commit": "string",
        "upstream": "string",
        "ahead": "int",
        "behind": "int",
        "clean": "bool",
        "changes": "json",
        "branches": "json",
        "root": "string",
    },
    "git.log": {"commits": "json"},
    "git.diff": {"diff": "string", "files": "json"},
    "git.clone": {"path": "string", "commit": "string"},
    "git.commit": {"folder": "string", "commit": "string", "committed": "bool"},
    "git.pull": {"folder": "string", "commit": "string", "changed": "bool"},
    "git.push": {"folder": "string", "remote": "string", "branch": "string", "pushed": "bool"},
    "git.switch": {"folder": "string", "commit": "string", "created": "bool"},
}


def environ(home):
    return {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(home / "gitconfig"),
    }


@pytest.fixture(name="ops")
def git_ops(tmp_path):
    paths = Paths.under(tmp_path)
    paths.prepare()
    home = tmp_path / "home"
    home.mkdir()
    # A default branch of its own, whatever Git's version or the machine's settings say.
    (home / "gitconfig").write_text("[init]\n\tdefaultBranch = main\n")
    ops = Operations(
        paths, Environment(paths.settings, environ(home)), EngineLog(), lambda: SETTINGS
    )
    paths.files.mkdir(parents=True, exist_ok=True)
    return ops


def run(ops, tmp_path, type, **values):
    outs = OUTPUTS[type]
    out, _ = run_root(
        [node("g", type, values=values)],
        [link("g", o, "out", o) for o in outs],
        [sock(o, t) for o, t in outs.items()],
        tmp_path,
        ops=ops,
    )
    return out


def sh(ops, cwd, *args):
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=ops.environment.environ,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def repository(ops, name="notes"):
    folder = ops.paths.files / name
    folder.mkdir()
    sh(ops, folder, "init", "-q")
    return folder


def test_a_repository_is_committed_to_and_read(ops, tmp_path):
    repo = repository(ops)
    (repo / "a.txt").write_text("one\n")
    (repo / "b.txt").write_text("bee\n")
    st = run(ops, tmp_path, "git.status", folder="notes")
    assert st["branch"] == "main" and st["commit"] == "" and not st["clean"]
    assert {c["path"]: c["unstaged"] for c in st["changes"]} == {
        "a.txt": "untracked",
        "b.txt": "untracked",
    }
    # Before the first commit there's no history, and everything is new.
    assert run(ops, tmp_path, "git.log", folder="notes")["commits"] == []
    with pytest.raises(NodeError, match="Message is empty"):
        run(ops, tmp_path, "git.commit", folder="notes", message="  ", **ME)
    first = run(ops, tmp_path, "git.commit", folder="notes", message="Start\n\nTwo files", **ME)
    assert first["committed"] and len(first["commit"]) == 40
    st = run(ops, tmp_path, "git.status", folder="notes")
    assert st["clean"] and st["commit"] == first["commit"] and st["branches"] == ["main"]
    assert st["root"] == str(repo)

    # Nothing changed: not an error, nothing committed.
    again = run(ops, tmp_path, "git.commit", folder="notes", message="Nothing", **ME)
    assert again == {"folder": str(repo), "commit": "", "committed": False}

    (repo / "a.txt").write_text("one\ntwo\n")
    (repo / "b.txt").unlink()
    (repo / "sub").mkdir()
    (repo / "sub" / "c.txt").write_text("sea\n")
    st = run(ops, tmp_path, "git.status", folder="notes/sub")
    assert {c["path"]: c["unstaged"] for c in st["changes"]} == {
        "a.txt": "modified",
        "b.txt": "deleted",
        "sub/": "untracked",
    }
    d = run(ops, tmp_path, "git.diff", folder="notes")
    assert "+two" in d["diff"]
    assert {f["path"]: (f["status"], f["added"], f["removed"]) for f in d["files"]} == {
        "a.txt": ("modified", 1, 0),
        "b.txt": ("deleted", 0, 1),
    }
    # Only the paths given are committed; the rest stays as it was.
    only = run(ops, tmp_path, "git.commit", folder="notes", message="Two", paths=["a.txt"], **ME)
    st = run(ops, tmp_path, "git.status", folder="notes")
    assert {c["path"] for c in st["changes"]} == {"b.txt", "sub/"}
    everything = run(ops, tmp_path, "git.commit", folder="notes", message="The rest", **ME)

    log = run(ops, tmp_path, "git.log", folder="notes")["commits"]
    assert [c["subject"] for c in log] == ["The rest", "Two", "Start"]
    assert log[2]["body"] == "Two files" and log[0]["author"] == "Ada"
    assert log[0]["hash"] == everything["commit"] and log[1]["parents"] == [first["commit"]]
    assert [
        c["subject"]
        for c in run(ops, tmp_path, "git.log", folder="notes", path="a.txt", max_count=1)["commits"]
    ] == ["Two"]

    # To alone is what a commit changed, the first one's too.
    d = run(ops, tmp_path, "git.diff", folder="notes", to=first["commit"])
    assert {f["path"] for f in d["files"]} == {"a.txt", "b.txt"}
    d = run(ops, tmp_path, "git.diff", folder="notes", to=only["commit"], context=0)
    assert d["diff"].count("@@") == 2
    d = run(ops, tmp_path, "git.diff", folder="notes", **{"from": first["commit"], "to": "HEAD"})
    assert {f["path"] for f in d["files"]} == {"a.txt", "b.txt", "sub/c.txt"}
    logged = repr(ops.log.entries)
    assert "Committed" in logged and "“Two”" in logged


def test_what_git_cant_do_is_said(ops, tmp_path):
    (ops.paths.files / "plain").mkdir()
    with pytest.raises(NodeError, match="isn't in a Git repository"):
        run(ops, tmp_path, "git.status", folder="plain")
    with pytest.raises(NodeError, match="there's no folder"):
        run(ops, tmp_path, "git.status", folder="missing")
    repository(ops)
    with pytest.raises(NodeError, match="can't start with “-”"):
        run(ops, tmp_path, "git.log", folder="notes", revision="--output=x")
    (ops.paths.files / "notes" / "a.txt").write_text("a")
    with pytest.raises(NodeError, match="Git doesn't know who you are"):
        run(ops, tmp_path, "git.commit", folder="notes", message="Who?")
    ops.environment.environ["PATH"] = str(tmp_path / "nowhere")
    with pytest.raises(NodeError, match="Git isn't installed"):
        run(ops, tmp_path, "git.status", folder="notes")


def remote(ops, tmp_path):
    """A bare repository with one commit on main, as a server has."""
    bare = tmp_path / "remote.git"
    sh(ops, tmp_path, "init", "-q", "--bare", str(bare))
    seed = repository(ops, "seed")
    (seed / "readme.md").write_text("# Hi\n")
    sh(ops, seed, "add", ".")
    sh(ops, seed, "-c", "user.name=S", "-c", "user.email=s@x", "commit", "-qm", "Seed")
    sh(ops, seed, "push", "-q", str(bare), "main")
    return bare


def test_commit_and_switch_stop_when_signing_or_a_filter_waits(ops, tmp_path):
    repo = repository(ops)
    (repo / "a.txt").write_text("one\n")
    run(ops, tmp_path, "git.commit", folder="notes", message="Start", **ME)
    sh(ops, repo, "switch", "-qc", "b")
    (repo / "a.txt").write_text("two\n")
    run(ops, tmp_path, "git.commit", folder="notes", message="Two", **ME)
    # The user's own settings: a signing program and a filter that wait. A repository's own
    # hooks never run (test_git_settings.py).
    slow = tmp_path / "slow.sh"
    slow.write_text("#!/bin/sh\nsleep 10\n")
    slow.chmod(0o755)
    config = tmp_path / "home" / "gitconfig"
    plain = config.read_text()
    config.write_text(f"{plain}[commit]\n\tgpgSign = true\n[gpg]\n\tprogram = {slow}\n")
    (repo / "a.txt").write_text("three\n")
    with pytest.raises(NodeError, match="Git took longer than 0.5 s"):
        run(ops, tmp_path, "git.commit", folder="notes", message="Three", timeout=0.5, **ME)
    sh(ops, repo, "reset", "-q", "--hard")
    config.write_text(f'{plain}[filter "wait"]\n\tsmudge = {slow}\n')
    (repo / ".git" / "info" / "attributes").write_text("*.txt filter=wait\n")
    with pytest.raises(NodeError, match="Git took longer than 0.5 s"):
        run(ops, tmp_path, "git.switch", folder="notes", branch="main", timeout=0.5)


def test_clone_push_and_pull_through_a_remote(ops, tmp_path):
    bare = remote(ops, tmp_path)
    a = run(ops, tmp_path, "git.clone", url=str(bare), name="a")
    assert a["path"] == str(ops.paths.files / "a") and len(a["commit"]) == 40
    assert (ops.paths.files / "a" / "readme.md").exists()
    b = run(ops, tmp_path, "git.clone", url=str(bare), folder="clones")
    assert b["path"] == str(ops.paths.files / "clones" / "remote")
    with pytest.raises(NodeError, match="already there"):
        run(ops, tmp_path, "git.clone", url=str(bare), name="a")

    (ops.paths.files / "a" / "one.txt").write_text("1\n")
    run(ops, tmp_path, "git.commit", folder="a", message="One", **ME)
    pushed = run(ops, tmp_path, "git.push", folder="a")
    a = str(ops.paths.files / "a")
    assert pushed == {"folder": a, "remote": "origin", "branch": "main", "pushed": True}
    assert run(ops, tmp_path, "git.push", folder="a")["pushed"] is False

    st = run(ops, tmp_path, "git.status", folder="clones/remote")
    assert st["upstream"] == "origin/main"
    pulled = run(ops, tmp_path, "git.pull", folder="clones/remote")
    assert pulled["changed"] and (ops.paths.files / "clones" / "remote" / "one.txt").exists()
    assert run(ops, tmp_path, "git.pull", folder="clones/remote")["changed"] is False

    # Both move on: Fast-Forward Only stops, Merge brings them together.
    (ops.paths.files / "a" / "two.txt").write_text("2\n")
    run(ops, tmp_path, "git.commit", folder="a", message="Two", **ME)
    run(ops, tmp_path, "git.push", folder="a")
    (ops.paths.files / "clones" / "remote" / "three.txt").write_text("3\n")
    run(ops, tmp_path, "git.commit", folder="clones/remote", message="Three", **ME)
    with pytest.raises(NodeError, match="pull first"):
        run(ops, tmp_path, "git.push", folder="clones/remote")
    with pytest.raises(NodeError, match="pick Merge or Rebase"):
        run(ops, tmp_path, "git.pull", folder="clones/remote")
    ops.environment.environ.update(GIT_AUTHOR_NAME="Ada", GIT_AUTHOR_EMAIL="a@x")
    ops.environment.environ.update(GIT_COMMITTER_NAME="Ada", GIT_COMMITTER_EMAIL="a@x")
    assert run(ops, tmp_path, "git.pull", folder="clones/remote", mode="rebase")["changed"]
    assert run(ops, tmp_path, "git.push", folder="clones/remote")["pushed"]

    # A pull that conflicts is undone.
    (ops.paths.files / "a" / "readme.md").write_text("# From a\n")
    run(ops, tmp_path, "git.commit", folder="a", message="A's", **ME)
    (ops.paths.files / "clones" / "remote" / "readme.md").write_text("# From b\n")
    run(ops, tmp_path, "git.commit", folder="clones/remote", message="B's", **ME)
    run(ops, tmp_path, "git.push", folder="clones/remote")
    with pytest.raises(NodeError, match="the merge was undone"):
        run(ops, tmp_path, "git.pull", folder="a", mode="merge")
    assert (ops.paths.files / "a" / "readme.md").read_text() == "# From a\n"
    assert run(ops, tmp_path, "git.status", folder="a")["clean"]
    # Force replaces the remote's branch.
    assert run(ops, tmp_path, "git.push", folder="a", force=True)["pushed"]
    logged = repr(ops.log.entries)
    assert "Cloned" in logged and "Pushed main" in logged and "(forced)" in logged


def test_steps_linked_by_folder_run_in_order(ops, tmp_path):
    """Each changing node outputs its folder, so Save Text → Commit → Push linked by it run one
    after another in a single run, and the push sends the commit made in it."""
    bare = remote(ops, tmp_path)
    run(ops, tmp_path, "git.clone", url=str(bare), name="a")
    nodes = [
        node("pull", "git.pull", values={"folder": "a"}),
        node("save", "file.save_text", values={"text": "Hi\n", "file": "new.txt"}),
        node("commit", "git.commit", values={"message": "New", **ME}),
        node("push", "git.push"),
    ]
    links = [
        link("pull", "folder", "save", "folder"),
        link("save", "folder", "commit", "folder"),
        link("commit", "folder", "push", "folder"),
        link("commit", "commit", "out", "commit"),
        link("push", "pushed", "out", "pushed"),
    ]
    out, _ = run_root(
        nodes, links, [sock("commit", "string"), sock("pushed", "bool")], tmp_path, ops=ops
    )
    assert out["pushed"] and len(out["commit"]) == 40
    assert sh(ops, tmp_path, "--git-dir", str(bare), "rev-parse", "main").strip() == out["commit"]


def test_branches_are_switched_and_made(ops, tmp_path):
    bare = remote(ops, tmp_path)
    run(ops, tmp_path, "git.clone", url=str(bare), name="a")
    made = run(ops, tmp_path, "git.switch", folder="a", branch="draft", create=True)
    assert made["created"]
    with pytest.raises(NodeError, match="draft2"):
        run(ops, tmp_path, "git.switch", folder="a", branch="draft2")
    (ops.paths.files / "a" / "d.txt").write_text("d\n")
    run(ops, tmp_path, "git.commit", folder="a", message="Draft", **ME)
    run(ops, tmp_path, "git.push", folder="a")
    back = run(ops, tmp_path, "git.switch", folder="a", branch="main", create=True)
    assert back["created"] is False and not (ops.paths.files / "a" / "d.txt").exists()
    st = run(ops, tmp_path, "git.status", folder="a")
    assert st["branch"] == "main" and st["branches"] == ["draft", "main"]
    # A branch only on the remote is checked out following it.
    run(ops, tmp_path, "git.clone", url=str(bare), name="b")
    run(ops, tmp_path, "git.switch", folder="b", branch="draft")
    assert run(ops, tmp_path, "git.status", folder="b")["upstream"] == "origin/draft"
    run(ops, tmp_path, "git.switch", folder="b", branch="old", create=True, **{"from": "main"})
    assert run(ops, tmp_path, "git.status", folder="b")["commit"] == back["commit"]


def test_a_token_reaches_only_the_remotes_host_and_never_the_command_line(tmp_path):
    assert git.credentials("git@github.com:o/r.git", "t") == {}
    assert git.credentials("https://github.com/o/r.git", "") == {}
    env = git.credentials("https://me@github.com/o/r.git", "secret")
    assert env["GIT_CONFIG_KEY_1"] == "credential.https://github.com.helper"
    assert "secret" not in env["GIT_CONFIG_VALUE_1"]
    base = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1"}

    def fill(host):
        r = subprocess.run(
            ["git", "credential", "fill"],
            input=f"protocol=https\nhost={host}\n\n",
            env={**base, **env, "GIT_TERMINAL_PROMPT": "0"},
            capture_output=True,
            text=True,
            cwd=tmp_path,
        )
        return r.stdout

    assert "username=x-access-token\npassword=secret" in fill("github.com")
    assert "secret" not in fill("example.com")
    env = git.credentials("https://github.com/o/r.git", "secret", "ada")
    assert "username=ada" in fill("github.com")


def test_git_nodes_are_found_by_other_words_and_only_reading_doesnt_ask():
    reg = default_registry()
    nodes = {d["id"]: d for d in reg.descriptor()["nodes"]}
    for t in ("git.status", "git.log", "git.diff"):
        assert not nodes[t].get("side_effects") and not reg.nodes[t].cache
    for t in ("git.clone", "git.commit", "git.pull", "git.push", "git.switch"):
        assert nodes[t]["side_effects"]
    assert "checkout" in nodes["git.clone"]["search"] and nodes["git.pull"]["slow"]
