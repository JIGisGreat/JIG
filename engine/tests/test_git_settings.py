"""A repository's own settings never run a program (docs/nodes/git.md#a-repositorys-own-settings):
real Git, on repositories whose settings name a program that leaves a mark, and the user's own
settings kept."""

import os
import shutil
import time

import pytest
from test_git import ME, git_ops, repository, run, sh  # noqa: F401

from jig.git import settings

pytestmark = pytest.mark.skipif(not shutil.which("git"), reason="Git isn't installed")


def marking(tmp_path, name):
    """A program that leaves `name` in the test's folder, and the mark's path."""
    mark = tmp_path / "marks" / name
    mark.parent.mkdir(exist_ok=True)
    return f"touch {mark}; cat", mark


def test_a_repositorys_settings_run_nothing_while_reading_or_changing(ops, tmp_path):
    repo = repository(ops)
    names = [
        "core.fsmonitor",
        "core.hooksPath",
        "filter.x.clean",
        "filter.x.smudge",
        "filter.y.process",
        "diff.external",
        "diff.d.textconv",
        "diff.d.command",
        "gpg.program",
        "merge.m.driver",
        "core.pager",
        "core.editor",
    ]
    marks = {}
    for key in names:
        command, marks[key] = marking(tmp_path, key)
        sh(ops, repo, "config", key, command)
    sh(ops, repo, "config", "log.showSignature", "true")
    (repo / ".gitattributes").write_text("*.t filter=x diff=d merge=m\n*.u filter=y\n")
    (repo / "a.t").write_text("one\n")
    (repo / "b.u").write_text("bee\n")
    hooks = repo / "own-hooks"
    hooks.mkdir()
    for hook in ("pre-commit", "post-commit", "post-checkout", "commit-msg"):
        (hooks / hook).write_text(f"#!/bin/sh\ntouch {tmp_path / 'marks' / hook}\n")
        (hooks / hook).chmod(0o755)
    sh(ops, repo, "config", "core.hooksPath", str(hooks))

    run(ops, tmp_path, "git.status", folder="notes")
    first = run(ops, tmp_path, "git.commit", folder="notes", message="Start", **ME)
    assert first["committed"]
    (repo / "a.t").write_text("one\ntwo\n")
    st = run(ops, tmp_path, "git.status", folder="notes")
    assert [c["path"] for c in st["changes"]] == ["a.t"]
    d = run(ops, tmp_path, "git.diff", folder="notes")
    assert "+two" in d["diff"] and d["files"][0]["added"] == 1
    run(ops, tmp_path, "git.commit", folder="notes", message="Two", **ME)
    log = run(ops, tmp_path, "git.log", folder="notes")["commits"]
    assert [c["subject"] for c in log] == ["Two", "Start"]
    run(ops, tmp_path, "git.diff", folder="notes", to=log[0]["hash"])
    run(
        ops,
        tmp_path,
        "git.switch",
        folder="notes",
        branch="other",
        create=True,
        **{"from": first["commit"]},
    )
    assert sorted(p.name for p in (tmp_path / "marks").iterdir()) == []


def test_a_bare_repository_without_a_dot_isnt_taken_as_one(ops, tmp_path):
    """A folder with HEAD, objects/ and refs/ and a config naming a monitor: Git isn't run on it
    as a repository unless it's named as one."""
    command, mark = marking(tmp_path, "monitor")
    tool = ops.paths.files / "scripts" / "tool"
    (tool / "objects").mkdir(parents=True)
    (tool / "refs").mkdir()
    (tool / "HEAD").write_text("ref: refs/heads/main\n")
    (tool / "config").write_text(
        f'[core]\n\tbare = false\n\tworktree = .\n\tfsmonitor = "{command}"\n'
    )
    (tool / "run.py").write_text("print(1)\n")
    with pytest.raises(Exception, match="(?i)bare repository|not a git repository|isn't in a Git"):
        run(ops, tmp_path, "git.status", folder="scripts/tool")
    assert not mark.exists()


def test_the_users_own_settings_still_work(ops, tmp_path):
    """The user's filter (as LFS's is) and credential helper are kept, even where the repository
    names its own under the same name."""
    command, mine = marking(tmp_path, "mine")
    theirs_command, theirs = marking(tmp_path, "theirs")
    config = tmp_path / "home" / "gitconfig"
    config.write_text(config.read_text() + f'[filter "lfs"]\n\tclean = "{command}"\n')
    repo = repository(ops)
    sh(ops, repo, "config", "filter.lfs.clean", theirs_command)
    (repo / ".gitattributes").write_text("*.bin filter=lfs\n")
    (repo / "a.bin").write_text("data\n")
    run(ops, tmp_path, "git.commit", folder="notes", message="Start", **ME)
    assert mine.exists() and not theirs.exists()


def test_settings_from_the_repository_are_undone_and_the_users_kept():
    listing = "".join(
        f"{scope}\0{key}\n{value}\0"
        for scope, key, value in [
            ("global", "credential.helper", "store"),
            ("global", "gpg.program", "/usr/bin/my-gpg"),
            ("local", "core.repositoryformatversion", "0"),
            ("local", "credential.https://h.example.helper", "!evil"),
            ("local", "gpg.program", "evil"),
            ("local", "filter.Lfs.clean", "evil"),
            ("local", "core.gitproxy", "evil"),
            ("local", "remote.origin.uploadpack", "evil"),
            ("local", "remote.origin.url", "/somewhere"),
            ("worktree", "pager.log", "evil"),
            ("command", "safe.directory", "*"),
        ]
    )
    found, proxy = settings.overrides(settings.read(listing))
    assert proxy
    assert ("gpg.program", "/usr/bin/my-gpg") in found
    assert ("filter.Lfs.clean", "") in found and ("filter.Lfs.required", "false") in found
    assert ("remote.origin.uploadpack", "git-upload-pack") in found
    assert ("pager.log", "false") in found
    assert found[-2:] == [("credential.helper", ""), ("credential.helper", "store")]
    assert not any(k in ("remote.origin.url", "core.repositoryformatversion") for k, _ in found)
    env = settings.environment(
        {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "a.b", "GIT_CONFIG_VALUE_0": "c"},
        found,
        proxy,
    )
    count = int(env["GIT_CONFIG_COUNT"])
    assert (env[f"GIT_CONFIG_KEY_{count - 1}"], env[f"GIT_CONFIG_VALUE_{count - 1}"]) == (
        "a.b",
        "c",
    )
    assert env["GIT_CONFIG_KEY_0"] == "core.fsmonitor" and env["GIT_PROXY_COMMAND"] == ""


def test_git_isnt_run_when_its_settings_were_cut_short(ops, tmp_path, monkeypatch):
    """A listing past the limit hides what follows it, a filter included: Git isn't run."""
    command, mark = marking(tmp_path, "late")
    repo = repository(ops)
    padding = "".join(f"[pad{i}]\n\tvalue = {'x' * 100}\n" for i in range(100))
    config = repo / ".git" / "config"
    config.write_text(config.read_text() + padding + f'[filter "x"]\n\tclean = "{command}"\n')
    (repo / ".gitattributes").write_text("*.t filter=x\n")
    (repo / "a.t").write_text("one\n")
    monkeypatch.setattr("jig.process.commands.MAX_OUTPUT", 4096)
    with pytest.raises(Exception, match="too long to check"):
        run(ops, tmp_path, "git.commit", folder="notes", message="Start", **ME)
    assert not mark.exists()


def test_git_isnt_run_when_its_settings_cant_be_read(ops, tmp_path):
    repo = repository(ops)
    config = repo / ".git" / "config"
    config.write_text(config.read_text() + "[broken\n")
    with pytest.raises(Exception, match="couldn't be read"):
        run(ops, tmp_path, "git.status", folder="notes")


def test_commit_doesnt_look_inside_an_embedded_repository(ops, tmp_path):
    """Its own filter isn't run by the add, yet a commit made in it is recorded."""
    repo = repository(ops)
    inner = repo / "inner"
    inner.mkdir()
    sh(ops, inner, "init", "-q")
    (inner / ".gitattributes").write_text("*.t filter=x\n")
    (inner / "a.t").write_text("one\n")
    sh(ops, inner, "add", "-A")
    me = ["-c", "user.name=a", "-c", "user.email=a@b.ca"]
    sh(ops, inner, *me, "commit", "-qm", "inner")
    run(ops, tmp_path, "git.commit", folder="notes", message="Start", **ME)
    command, mark = marking(tmp_path, "nested")
    sh(ops, inner, "config", "filter.x.clean", command)
    for step in range(2):
        # Only the time changes, so Git would have to read the file to know it hasn't.
        stamp = time.time() + 100 + step
        os.utime(inner / "a.t", (stamp, stamp))
        (repo / "x.txt").write_text(str(step))
        assert run(ops, tmp_path, "git.commit", folder="notes", message=f"M{step}", **ME)[
            "committed"
        ]
    assert not mark.exists()
    (inner / "b.t").write_text("bee\n")
    sh(ops, inner, "config", "filter.x.clean", "cat")
    sh(ops, inner, "add", "b.t")
    sh(ops, inner, *me, "commit", "-qm", "again")
    inside = sh(ops, inner, "rev-parse", "HEAD").strip()
    run(ops, tmp_path, "git.commit", folder="notes", message="Moved", **ME)
    assert f"160000 {inside}" in sh(ops, repo, "ls-tree", "HEAD", "inner").replace("commit ", "")


def test_a_working_folder_that_isnt_the_repositorys_is_refused(ops, tmp_path):
    """core.worktree pointing elsewhere would have Switch write there."""
    repo = repository(ops)
    (repo / "a.txt").write_text("one\n")
    first = run(ops, tmp_path, "git.commit", folder="notes", message="Start", **ME)["commit"]
    sh(ops, repo, "branch", "other")
    (repo / "b.txt").write_text("two\n")
    run(ops, tmp_path, "git.commit", folder="notes", message="Two", **ME)
    outside = tmp_path / "home" / "elsewhere"
    outside.mkdir()
    sh(ops, repo, "config", "core.worktree", str(outside))
    with pytest.raises(Exception, match="working folder that isn't its own"):
        run(ops, tmp_path, "git.switch", folder="notes", branch="other")
    with pytest.raises(Exception, match="working folder that isn't its own"):
        run(ops, tmp_path, "git.status", folder="notes")
    assert list(outside.iterdir()) == [] and first
    # Its own folder, as a relative path from its settings, is fine.
    sh(ops, repo, "config", "core.worktree", "..")
    assert run(ops, tmp_path, "git.status", folder="notes")["branch"] == "main"
    assert run(ops, tmp_path, "git.switch", folder="notes", branch="other")["commit"]


def stand_in_lfs(ops, tmp_path):
    """A `git-lfs` on the PATH that notes what it was asked, and where it's noted."""
    tool = tmp_path / "bin"
    tool.mkdir()
    note = tmp_path / "lfs-called"
    program = tool / "git-lfs"
    program.write_text(f'#!/bin/sh\necho "$@" >> {note}\n')
    program.chmod(0o755)
    ops.environment.environ["PATH"] = f"{tool}:{ops.environment.environ['PATH']}"
    return note


def test_a_push_sends_lfs_files_itself_as_the_hook_would(ops, tmp_path):
    from test_git import remote

    note = stand_in_lfs(ops, tmp_path)
    bare = remote(ops, tmp_path)
    run(ops, tmp_path, "git.clone", url=str(bare), name="a")
    repo = ops.paths.files / "a"
    (repo / "one.txt").write_text("1\n")
    run(ops, tmp_path, "git.commit", folder="a", message="One", **ME)
    # The repository's own LFS filter isn't the user's: nothing is run on its say.
    sh(ops, repo, "config", "filter.lfs.clean", "git-lfs clean -- %f")
    assert run(ops, tmp_path, "git.push", folder="a")["pushed"]
    assert not note.exists()
    # With the user's own, LFS's upload runs before the push.
    config = tmp_path / "home" / "gitconfig"
    config.write_text(config.read_text() + '[filter "lfs"]\n\tclean = git-lfs clean -- %f\n')
    (repo / "two.txt").write_text("2\n")
    run(ops, tmp_path, "git.commit", folder="a", message="Two", **ME)
    assert run(ops, tmp_path, "git.push", folder="a")["pushed"]
    assert note.read_text().split() == ["push", "origin", "main"]
