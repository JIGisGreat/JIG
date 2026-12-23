"""Staging changes without looking inside embedded repositories. `git add` checks whether a
repository it holds (a submodule's folder, a clone inside the folder) has changed by running
`git status` in it, with the settings of that repository, which JIG hasn't read. So the add
leaves them out, and a new commit in one is staged here, read by a Git run in that folder
(where its own settings are read first)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from .running import git

GITLINK = "160000"


async def _gitlinks(cwd: Path, env: Mapping[str, str], timeout: float) -> dict[str, str]:
    """The embedded repositories the index holds, by their paths from `cwd`, and the commit
    each is recorded at."""
    result = await git(["ls-files", "--stage", "-z"], cwd, env, timeout=timeout, check=False)
    found: dict[str, str] = {}
    for entry in result.stdout.split("\0"):
        head, _, path = entry.partition("\t")
        mode, _, rest = head.partition(" ")
        if mode == GITLINK and path:
            found[path] = rest.split(" ")[0]
    return found


def _covered(path: str, paths: list[str]) -> bool:
    """Whether the paths asked for take in `path`: all of them when none are named."""
    if not paths:
        return True
    return any(
        path == (q := p.strip().rstrip("/")) or path.startswith(q + "/") or q in ("", ".")
        for p in paths
    )


async def add_all(cwd: Path, env: Mapping[str, str], paths: list[str], timeout: float = 0) -> None:
    """`git add --all` for `paths` (everything when empty), the embedded repositories apart:
    each one a commit has been made in since is recorded at its new commit."""
    nested = {
        path: sha
        for path, sha in (await _gitlinks(cwd, env, timeout)).items()
        if (cwd / path / ".git").exists()
    }
    skip = [f":(exclude,literal){path}" for path in nested]
    await git(["add", "--all", "--", *paths, *skip], cwd, env, timeout=timeout)
    for path, recorded in nested.items():
        if not _covered(path, paths):
            continue
        now = await git(
            ["rev-parse", "--verify", "-q", "HEAD"], cwd / path, env, timeout=timeout, check=False
        )
        sha = now.stdout.strip()
        if now.exit_code == 0 and sha and sha != recorded:
            await git(
                ["update-index", "--cacheinfo", f"{GITLINK},{sha},{path}"],
                cwd,
                env,
                timeout=timeout,
            )
