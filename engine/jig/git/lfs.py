"""Git LFS's upload. LFS sends its files from Git's pre-push hook, and hooks never run here
(`settings.ALWAYS`), so a push in a repository that uses LFS runs the upload itself first, as
the hook would."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from .running import GitError, git, reason


async def uses_lfs(cwd: Path, env: Mapping[str, str]) -> bool:
    """Whether the user's own settings give LFS's filter. A repository's own are undone before
    they're read (`settings.guarded`), so a repository can't ask for this."""
    for key in ("filter.lfs.process", "filter.lfs.clean"):
        found = await git(["config", "--get", key], cwd, env, check=False)
        if found.exit_code == 0 and found.stdout.strip():
            return True
    return False


async def upload(
    cwd: Path,
    env: Mapping[str, str],
    remote: str,
    branch: str,
    *,
    extra: Mapping[str, str],
    timeout: float = 0,
    on_progress: Callable[[float | None, str], None] | None = None,
) -> None:
    """Send the LFS files of `branch` the remote hasn't, before its commits go (`git lfs push`).
    Nothing when LFS isn't the user's or isn't installed."""
    if not await uses_lfs(cwd, env):
        return
    result = await git(
        ["lfs", "push", remote, branch],
        cwd,
        env,
        timeout=timeout,
        extra=extra,
        on_progress=on_progress,
        check=False,
    )
    if result.exit_code != 0 and "not a git command" not in result.stderr:
        raise GitError("Git LFS couldn't send its files: {why}", why=reason(result))
