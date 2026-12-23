"""What a repository's own settings may not do: run a program. Git reads a repository's
`config` as it reads the user's, and many of its settings name a command it runs, some on a
plain `git status` (`core.fsmonitor`). A repository can come from anyone (a package, a zip
extracted, a clone), so every Git JIG runs turns those off, keeping the user's own settings
(their credential helpers, LFS's filter, their SSH command) as they are."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from .. import process
from ..messages import Said

# Off for every Git, whoever set them: a file system monitor and hooks run on reading, a bare
# repository found without being named is how a folder without `.git` becomes one, `ext::`
# addresses run a command, a signature check runs a signing program, and submodules are
# repositories of their own, with settings this check doesn't read.
ALWAYS = [
    ("core.fsmonitor", "false"),
    ("core.hooksPath", os.devnull),
    ("safe.bareRepository", "explicit"),
    ("protocol.ext.allow", "never"),
    ("log.showSignature", "false"),
    ("submodule.recurse", "false"),
    ("fetch.recurseSubmodules", "false"),
]
# A setting naming a program, by its section and name (the middle part, a driver's or a
# remote's name, left out), and what it is when only the repository set it.
NEUTRAL = {
    ("core", "sshcommand"): "ssh",
    ("core", "askpass"): "",
    ("core", "editor"): ":",
    ("sequence", "editor"): ":",
    ("core", "pager"): "cat",
    ("pager", ""): "false",
    ("core", "alternaterefscommand"): "",
    ("gpg", "program"): "gpg",
    ("gpg.openpgp", "program"): "gpg",
    ("gpg.x509", "program"): "gpgsm",
    ("gpg.ssh", "program"): "ssh-keygen",
    ("gpg.ssh", "defaultkeycommand"): "",
    ("filter", "clean"): "",
    ("filter", "smudge"): "",
    ("filter", "process"): "",
    ("merge", "driver"): "",
    ("diff", "textconv"): "",
    ("remote", "uploadpack"): "git-upload-pack",
    ("remote", "receivepack"): "git-receive-pack",
    ("http", "savecookies"): "false",
}
# Where a setting comes from: the repository's own files, or the user's and the machine's.
REPOSITORY = ("local", "worktree")
USERS = ("system", "global")
# Diffs and logs that never run a diff program or a text conversion the settings name.
NO_PROGRAMS = ["--no-ext-diff", "--no-textconv"]


def _parts(key: str) -> tuple[str, str, str]:
    """A key's section, middle part and name, as Git compares them: the section and name in
    lower case, the middle as written."""
    section, _, rest = key.partition(".")
    middle, _, last = rest.rpartition(".")
    return section.lower(), middle, last.lower()


def _kind(key: str) -> tuple[str, str] | None:
    """The `NEUTRAL` entry a key is, or None for one that runs nothing."""
    section, middle, last = _parts(key)
    if section == "gpg" and middle.lower() in ("openpgp", "x509", "ssh"):
        found = (f"gpg.{middle.lower()}", last)
    elif section in ("filter", "merge", "diff", "remote", "pager", "http"):
        found = (section, "" if section == "pager" else last)
    else:
        found = (section, last) if not middle else None
    return found if found in NEUTRAL else None


def read(listing: str) -> list[tuple[str, str, str]]:
    """`git config --list --show-scope -z` as (scope, key, value): a scope, then a key and its
    value on two lines, each ended by a NUL."""
    parts = listing.split("\0")
    out = []
    for scope, entry in zip(parts[0::2], parts[1::2], strict=False):
        key, _, value = entry.partition("\n")
        if key:
            out.append((scope, key, value))
    return out


def overrides(entries: list[tuple[str, str, str]]) -> tuple[list[tuple[str, str]], bool]:
    """The settings that undo a repository's programs, read after its own, and whether it
    names a proxy command (which a later setting can't undo)."""
    out: list[tuple[str, str]] = []
    users: dict[str, str] = {}
    helpers: list[tuple[str, str]] = []
    for scope, key, value in entries:
        if scope in USERS:
            users[key.lower()] = value
            if _is_helper(key):
                helpers.append((key, value))
    proxy = False
    reset_helpers = False
    drivers: set[str] = set()
    for scope, key, _ in entries:
        if scope not in REPOSITORY:
            continue
        if _is_helper(key):
            reset_helpers = True
        elif key.lower() == "core.gitproxy":
            proxy = True
        elif kind := _kind(key):
            out.append((key, users.get(key.lower(), NEUTRAL[kind])))
            section, middle, _ = _parts(key)
            if section == "filter" and middle not in drivers:
                drivers.add(middle)
                out.append((f"filter.{middle}.required", "false"))
    if reset_helpers:
        # An empty helper drops every helper named so far; the user's own come back after it.
        out += [("credential.helper", ""), *helpers]
    return out, proxy


def _is_helper(key: str) -> bool:
    section, _, last = _parts(key)
    return section == "credential" and last == "helper"


def environment(
    env: Mapping[str, str], settings: list[tuple[str, str]], proxy: bool
) -> dict[str, str]:
    """`env` with `settings` first among Git's settings from the environment
    (`GIT_CONFIG_COUNT`), so those already there, a token's helper and the user's own, are
    read after them."""
    have = []
    try:
        count = int(env.get("GIT_CONFIG_COUNT") or 0)
    except ValueError:
        count = 0
    for i in range(count):
        have.append((env.get(f"GIT_CONFIG_KEY_{i}", ""), env.get(f"GIT_CONFIG_VALUE_{i}", "")))
    out = {
        k: v
        for k, v in env.items()
        if not k.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")) and k != "GIT_CONFIG_COUNT"
    }
    every = [*ALWAYS, *settings, *have]
    out["GIT_CONFIG_COUNT"] = str(len(every))
    for i, (key, value) in enumerate(every):
        out[f"GIT_CONFIG_KEY_{i}"] = key
        out[f"GIT_CONFIG_VALUE_{i}"] = value
    if proxy and "GIT_PROXY_COMMAND" not in out:
        out["GIT_PROXY_COMMAND"] = ""  # no proxy command for git:// rather than the repository's
    return out


class Unchecked(Said, Exception):
    """The repository's settings couldn't all be read, so what they run couldn't be turned off."""


async def guarded(argv0: str, cwd: Path, env: Mapping[str, str]) -> dict[str, str]:
    """`env` for running Git in `cwd` with what the repository there may not run turned off.
    Git isn't run when its settings couldn't be read whole: a listing cut short, one that took
    too long or one Git wouldn't give, because what follows the cut could be a filter."""
    first = environment(env, [], False)
    try:
        result = await process.run_command(
            [argv0, "config", "--list", "--show-scope", "-z"], cwd=cwd, env=first, timeout=30
        )
    except TimeoutError as e:
        raise Unchecked(
            "Git's settings for this folder took too long to read, so Git wasn't run"
        ) from e
    except process.CommandError as e:
        raise Unchecked(
            "Git's settings for this folder couldn't be read, so Git wasn't run: {why}", why=e
        ) from e
    if result.cut:
        raise Unchecked(
            "Git's settings for this folder are too long to check, so Git wasn't run on it"
        )
    if result.exit_code != 0:
        raise Unchecked(
            "Git's settings for this folder couldn't be read, so Git wasn't run: {why}",
            why=(result.stderr.strip() or f"git exited with {result.exit_code}")[:300],
        )
    entries = read(result.stdout)
    await _own_worktree(argv0, cwd, first, entries)
    settings, proxy = overrides(entries)
    return environment(env, settings, proxy)


def _belongs(worktree: Path, gitdir: Path) -> bool:
    """Whether `worktree` is the working folder of the repository kept in `gitdir`: its `.git`
    is that folder, or a file saying so (a submodule's or a linked working tree's)."""
    dot = worktree / ".git"
    try:
        if dot.is_dir():
            return dot.resolve() == gitdir
        said = dot.read_text(errors="replace").strip()
    except OSError:
        return False
    if not said.startswith("gitdir:"):
        return False
    return (worktree / said.removeprefix("gitdir:").strip()).resolve() == gitdir


async def _own_worktree(
    argv0: str, cwd: Path, env: Mapping[str, str], entries: list[tuple[str, str, str]]
) -> None:
    """A repository's own `core.worktree` is followed only to its own working folder. Pointed
    elsewhere, a checkout or a switch would write there."""
    named = [v for scope, k, v in entries if scope in REPOSITORY and k.lower() == "core.worktree"]
    if not named:
        return
    try:
        found = await process.run_command(
            [argv0, "rev-parse", "--absolute-git-dir"], cwd=cwd, env=env, timeout=30
        )
    except (process.CommandError, TimeoutError):
        found = None
    gitdir = Path(found.stdout.strip()).resolve() if found and found.exit_code == 0 else None
    if gitdir is None or not all(_belongs(gitdir / v, gitdir) for v in named):
        raise Unchecked(
            "This repository's settings name a working folder that isn't its own "
            "(core.worktree), so Git wasn't run on it"
        )
