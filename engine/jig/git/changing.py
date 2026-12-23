"""Changing a repository: clone, commit, pull, push and switch."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import Any

from . import lfs
from .running import (
    PULL_MODES,
    GitError,
    Invalid,
    credentials,
    default_name,
    git,
    head,
    name,
    reason,
    remote_url,
)
from .settings import NO_PROGRAMS
from .staging import add_all

# What Git is given to reach a remote's address over SSH: the caller's options for its host.
SshFor = Callable[[str], Awaitable[Mapping[str, str]]]


async def _extra(url: str, token: str, username: str, ssh: SshFor | None) -> dict[str, str]:
    return {**credentials(url, token, username), **(await ssh(url) if ssh else {})}


async def clone(
    url: str,
    parent: Path,
    folder_name: str,
    env: Mapping[str, str],
    *,
    branch: str = "",
    depth: int = 0,
    token: str = "",
    username: str = "",
    timeout: float = 0,
    on_progress: Callable[[float | None, str], None] | None = None,
    ssh: SshFor | None = None,
) -> Path:
    """Clone `url` into `parent/folder_name` (default: named after the address, as Git names
    it). Returns the repository's folder."""
    url = name(url, "URL")
    if not url:
        raise Invalid("URL is empty")
    branch = name(branch, "Branch")
    target = parent / (folder_name.strip() or default_name(url))
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise Invalid("{target} is already there and isn't an empty folder", target=target)
    parent.mkdir(parents=True, exist_ok=True)
    args = ["clone", "--progress"]
    if branch:
        args += ["--branch", branch]
    if depth > 0:
        args += [f"--depth={int(depth)}"]
    args += ["--end-of-options", url, str(target)]
    await git(
        args,
        parent,
        env,
        timeout=timeout,
        extra=await _extra(url, token, username, ssh),
        on_progress=on_progress,
    )
    return target


async def commit(
    cwd: Path,
    env: Mapping[str, str],
    message: str,
    paths: list[str] | None = None,
    author_name: str = "",
    author_email: str = "",
    amend: bool = False,
    timeout: float = 0,
) -> str:
    """Commit every change (`paths` empty), new and deleted files too, or only the changes to
    `paths`. Returns the new commit, or empty when there was nothing to commit. `timeout` stops
    Git when a hook or a signing prompt waits."""
    if not message.strip() and not amend:
        raise Invalid("Message is empty: say what the commit changes")
    paths = [str(p) for p in paths or [] if str(p).strip()]
    for p in paths:
        name(p, "A path")
    await add_all(cwd, env, paths, timeout)
    if not amend:
        staged = await git(
            ["diff", "--cached", "--quiet", *NO_PROGRAMS, "--", *paths],
            cwd,
            env,
            timeout=timeout,
            check=False,
        )
        if staged.exit_code == 0:
            return ""
    who: dict[str, str] = {}
    if author_name.strip():
        who["GIT_AUTHOR_NAME"] = who["GIT_COMMITTER_NAME"] = author_name.strip()
    if author_email.strip():
        who["GIT_AUTHOR_EMAIL"] = who["GIT_COMMITTER_EMAIL"] = author_email.strip()
    args = ["commit", "--quiet"]
    if amend:
        args.append("--amend")
    args += ["--file=-"] if message.strip() else ["--no-edit"]
    if paths:
        args += ["--", *paths]
    stdin = message.strip() + "\n" if message.strip() else ""
    await git(args, cwd, env, stdin=stdin, timeout=timeout, extra=who)
    return await head(cwd, env)


async def _upstream(cwd: Path, env: Mapping[str, str]) -> tuple[str, str]:
    """The branch checked out's remote and its branch there, each empty when it has none."""
    result = await git(
        ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"],
        cwd,
        env,
        check=False,
    )
    remote_branch = result.stdout.strip() if result.exit_code == 0 else ""
    if "/" not in remote_branch:
        return "", ""
    remote, _, branch = remote_branch.partition("/")
    return remote, branch


async def pull(
    cwd: Path,
    env: Mapping[str, str],
    *,
    remote: str = "",
    branch: str = "",
    mode: str = "fast_forward",
    token: str = "",
    username: str = "",
    timeout: float = 0,
    on_progress: Callable[[float | None, str], None] | None = None,
    ssh: SshFor | None = None,
) -> tuple[str, str]:
    """Bring in a remote branch's commits (default: the branch's upstream). A merge or rebase
    that conflicts is undone and is an error. Returns the commit checked out before and after."""
    if mode not in {v for v, _ in PULL_MODES}:
        raise Invalid("Mode is fast_forward, merge or rebase, not {mode}", mode=repr(mode))
    remote, branch = name(remote, "Remote"), name(branch, "Branch")
    upstream_remote, upstream_branch = await _upstream(cwd, env)
    remote = remote or upstream_remote or "origin"
    if not branch and not upstream_branch:
        current = (await git(["branch", "--show-current"], cwd, env)).stdout.strip()
        if not current:
            raise Invalid("No branch is checked out: give a Branch to pull")
        branch = current
    url = await remote_url(cwd, env, remote)
    if not url:
        raise Invalid("The repository has no remote named {remote}", remote=repr(remote))
    before = await head(cwd, env)
    flag = {"fast_forward": "--ff-only", "merge": "--no-rebase", "rebase": "--rebase"}[mode]
    args = ["pull", "--progress", flag, "--end-of-options", remote, *([branch] if branch else [])]
    result = await git(
        args,
        cwd,
        env,
        timeout=timeout,
        extra=await _extra(url, token, username, ssh),
        on_progress=on_progress,
        check=False,
    )
    if result.exit_code != 0:
        text = reason(result)
        undone = ""
        for what, marks in _BUSY.items():
            for mark in marks:
                busy = await git(["rev-parse", "--git-path", mark], cwd, env)
                if (cwd / busy.stdout.strip()).exists():
                    await git([what, "--abort"], cwd, env, check=False)
                    undone = f"; the {what} was undone, leaving things as they were"
                    break
        if "Not possible to fast-forward" in text or "Diverging branches" in text:
            text = "the branch and the remote's have each moved on: pick Merge or Rebase for Mode"
        raise GitError(text + undone)
    return before, await head(cwd, env)


# What Git leaves in the repository while a rebase or a merge waits for conflicts to be fixed.
_BUSY = {"rebase": ("rebase-merge", "rebase-apply"), "merge": ("MERGE_HEAD",)}


async def push(
    cwd: Path,
    env: Mapping[str, str],
    *,
    remote: str = "",
    branch: str = "",
    set_upstream: bool = True,
    force: bool = False,
    tags: bool = False,
    token: str = "",
    username: str = "",
    timeout: float = 0,
    on_progress: Callable[[float | None, str], None] | None = None,
    ssh: SshFor | None = None,
) -> dict[str, Any]:
    """Send a branch's commits to a remote (default: the branch checked out, to its upstream or
    origin). Force replaces the remote's branch, but only if it's where it was last fetched.
    Returns the remote, the branch and whether anything was sent."""
    remote, branch = name(remote, "Remote"), name(branch, "Branch")
    upstream_remote, _ = await _upstream(cwd, env)
    remote = remote or upstream_remote or "origin"
    if not branch:
        branch = (await git(["branch", "--show-current"], cwd, env)).stdout.strip()
        if not branch:
            raise Invalid("No branch is checked out: give a Branch to push")
    url = await remote_url(cwd, env, remote, push=True)
    if not url:
        raise Invalid("The repository has no remote named {remote}", remote=repr(remote))
    extra = await _extra(url, token, username, ssh)
    await lfs.upload(
        cwd, env, remote, branch, extra=extra, timeout=timeout, on_progress=on_progress
    )
    args = ["push", "--porcelain", "--progress"]
    if set_upstream:
        args.append("--set-upstream")
    if force:
        args.append("--force-with-lease")
    if tags:
        args.append("--follow-tags")
    args += ["--end-of-options", remote, branch]
    result = await git(
        args,
        cwd,
        env,
        timeout=timeout,
        extra=extra,
        on_progress=on_progress,
        check=False,
    )
    flags = [
        line.split("\t", 1)[0]
        for line in result.stdout.splitlines()
        if "\t" in line and len(line.split("\t", 1)[0]) == 1
    ]
    if result.exit_code != 0 or "!" in flags:
        text = reason(result)
        if "!" in flags and not force:
            text = (
                "the remote's branch has commits this one hasn't: pull first, or turn on Force "
                "to replace them"
            )
        elif "stale info" in result.stdout:
            text = "the remote's branch moved since it was last fetched: pull first"
        raise GitError(text)
    return {"remote": remote, "branch": branch, "pushed": any(f in " +-*" for f in flags)}


async def switch(
    cwd: Path,
    env: Mapping[str, str],
    branch: str,
    *,
    create: bool = False,
    start: str = "",
    timeout: float = 0,
) -> bool:
    """Check out a branch. With `create`, one that doesn't exist is made first, from `start`
    (default: the commit checked out). Returns whether it was made. `timeout` stops Git when a
    hook waits."""
    branch, start = name(branch, "Branch"), name(start, "From")
    if not branch:
        raise Invalid("Branch is empty")
    ref = f"refs/heads/{branch}"
    exists = await git(
        ["show-ref", "--verify", "--quiet", ref], cwd, env, timeout=timeout, check=False
    )
    if exists.exit_code == 0 or not create:
        await git(["switch", "--end-of-options", branch], cwd, env, timeout=timeout)
        return False
    await git(
        ["switch", "--create", branch, "--end-of-options", *([start] if start else [])],
        cwd,
        env,
        timeout=timeout,
    )
    return True
