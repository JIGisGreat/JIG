"""Reading a repository: status, log and diff, from Git's porcelain output."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .running import EMPTY_TREE, STATUS_WORDS, git, head, name
from .settings import NO_PROGRAMS

# A submodule is a repository of its own, whose settings aren't checked: its commit is compared,
# never its files.
SUBMODULES = "--ignore-submodules=dirty"


async def status(cwd: Path, env: Mapping[str, str]) -> dict[str, Any]:
    """The branch, its upstream and how far apart they are, the commit checked out, what has
    changed since (each path once, relative to the repository's top folder) and the local
    branches."""
    st, refs, top = await asyncio.gather(
        git(
            ["--no-optional-locks", "status", "--porcelain=v2", "--branch", "-z", SUBMODULES],
            cwd,
            env,
        ),
        git(["for-each-ref", "--format=%(refname:short)", "refs/heads"], cwd, env),
        git(["rev-parse", "--show-toplevel"], cwd, env),
    )
    out: dict[str, Any] = {
        "branch": "",
        "commit": "",
        "upstream": "",
        "ahead": 0,
        "behind": 0,
        "changes": [],
        "branches": refs.stdout.split(),
        "root": top.stdout.strip(),
    }
    fields = st.stdout.split("\0")
    i = 0
    while i < len(fields):
        entry = fields[i]
        i += 1
        if entry.startswith("# branch.oid "):
            oid = entry.split()[2]
            out["commit"] = "" if oid == "(initial)" else oid
        elif entry.startswith("# branch.head "):
            branch = entry.split(" ", 2)[2]
            out["branch"] = "" if branch == "(detached)" else branch
        elif entry.startswith("# branch.upstream "):
            out["upstream"] = entry.split(" ", 2)[2]
        elif entry.startswith("# branch.ab "):
            ahead, behind = entry.split()[2:4]
            out["ahead"], out["behind"] = int(ahead), -int(behind)
        elif entry.startswith(("1 ", "2 ", "u ")):
            kind = entry[0]
            parts = entry.split(" ", {"1": 8, "2": 9, "u": 10}[kind])
            xy, path = parts[1], parts[-1]
            change = {
                "path": path,
                "staged": STATUS_WORDS.get(xy[0], ""),
                "unstaged": STATUS_WORDS.get(xy[1], ""),
            }
            if kind == "u":
                change["staged"] = change["unstaged"] = "conflict"
            if kind == "2":
                change["from"] = fields[i]
                i += 1
            out["changes"].append(change)
        elif entry.startswith("? "):
            out["changes"].append({"path": entry[2:], "staged": "", "unstaged": "untracked"})
    return out


async def log(
    cwd: Path,
    env: Mapping[str, str],
    revision: str = "",
    path: str = "",
    count: int = 20,
    since: str = "",
) -> list[dict[str, Any]]:
    """Commits, newest first: those `revision` reaches (a branch, tag, commit or a range such as
    main..feature; empty: the one checked out), touching `path` when given, after `since`."""
    revision = name(revision, "Revision")
    args = [
        "log",
        *NO_PROGRAMS,
        "--format=%H%x1f%h%x1f%an%x1f%ae%x1f%aI%x1f%P%x1f%s%x1f%b%x1e",
    ]
    if count > 0:
        args.append(f"--max-count={int(count)}")
    if since.strip():
        args.append(f"--since={since.strip()}")
    args += ["--end-of-options", revision or "HEAD", "--"]
    if path.strip():
        args.append(path.strip())
    if not revision and not await head(cwd, env):
        await git(["rev-parse", "--git-dir"], cwd, env)  # not a repository says so
        return []
    result = await git(args, cwd, env)
    commits = []
    for record in result.stdout.split("\x1e"):
        parts = record.strip("\n").split("\x1f")
        if len(parts) != 8:
            continue
        full, short, author, email, date, parents, subject, body = parts
        commits.append(
            {
                "hash": full,
                "short": short,
                "author": author,
                "email": email,
                "date": date,
                "parents": parents.split(),
                "subject": subject,
                "body": body.strip(),
            }
        )
    return commits


async def diff(
    cwd: Path,
    env: Mapping[str, str],
    old: str = "",
    new: str = "",
    path: str = "",
    context: int = 3,
) -> dict[str, Any]:
    """Changes as a patch and file by file. Neither commit given: what isn't committed, beside
    the commit checked out. `old` alone: from it to the files as they are. `new` alone: what that
    commit changed. Both: from one to the other."""
    old, new = name(old, "From"), name(new, "To")
    if not old and not new:
        old = await head(cwd, env) or EMPTY_TREE
        if old == EMPTY_TREE:
            await git(["rev-parse", "--git-dir"], cwd, env)
    elif new and not old:
        parent = await git(["rev-parse", "--verify", "-q", f"{new}^"], cwd, env, check=False)
        old = parent.stdout.strip() if parent.exit_code == 0 else EMPTY_TREE
    revs = [old, *([new] if new else [])]
    tail = ["--end-of-options", *revs, "--", *([path.strip()] if path.strip() else [])]
    base = ["-c", "core.quotePath=false", "diff", "--find-renames", "--no-color", *NO_PROGRAMS]
    base.append(SUBMODULES)
    patch, numstat, names = await asyncio.gather(
        git([*base, f"--unified={max(0, int(context))}", *tail], cwd, env),
        git([*base, "--numstat", "-z", *tail], cwd, env),
        git([*base, "--name-status", "-z", *tail], cwd, env),
    )
    files: list[dict[str, Any]] = []
    fields = names.stdout.split("\0")
    i = 0
    while i < len(fields) - 1:
        code = fields[i]
        i += 1
        entry: dict[str, Any] = {"path": "", "status": STATUS_WORDS.get(code[:1], code)}
        if code[:1] in "RC":
            entry["from"], entry["path"] = fields[i], fields[i + 1]
            i += 2
        else:
            entry["path"] = fields[i]
            i += 1
        files.append(entry)
    counts = _numstat(numstat.stdout)
    for f in files:
        added, removed = counts.get(f["path"], (None, None))
        f["added"], f["removed"] = added, removed
    return {"diff": patch.stdout, "files": files}


def _numstat(text: str) -> dict[str, tuple[int | None, int | None]]:
    """Lines added and removed by path, from `--numstat -z`; None for a binary file's."""
    out: dict[str, tuple[int | None, int | None]] = {}
    fields = text.split("\0")
    i = 0
    while i < len(fields) - 1:
        added, removed, path = (fields[i].split("\t", 2) + ["", ""])[:3]
        i += 1
        if not path:  # a rename: the old path, then the new
            path = fields[i + 1]
            i += 2
        out[path] = (
            int(added) if added.isdigit() else None,
            int(removed) if removed.isdigit() else None,
        )
    return out
