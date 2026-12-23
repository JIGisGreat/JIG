"""Running the `git` program: never asking, a token through a credential helper scoped to the
remote's host, names that look like options refused, and Git's errors in words."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from pathlib import Path
from urllib.parse import urlsplit

from .. import process
from ..messages import Message, Said
from ..ssh.hosts import named
from ..ssh.lending import Refusal, refusal
from .settings import Unchecked, guarded

# Git's tree with nothing in it, to compare against before a first commit.
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
PULL_MODES = [
    ("fast_forward", "Fast-Forward Only"),
    ("merge", "Merge"),
    ("rebase", "Rebase"),
]
# Who pushes and pulls with a token when Username is empty: GitHub, GitLab and Gitea take any
# name beside a token, and GitHub's own apps use this one.
TOKEN_USER = "x-access-token"
# A credential helper answering with the token from the environment, never on its command line.
HELPER = (
    "!f() { test \"$1\" = get && printf 'username=%s\\npassword=%s\\n' "
    '"$JIG_GIT_USERNAME" "$JIG_GIT_TOKEN"; }; f'
)
STATUS_WORDS = {
    "M": "modified",
    "T": "type changed",
    "A": "added",
    "D": "deleted",
    "R": "renamed",
    "C": "copied",
    "U": "conflict",
}
# Git never asks anyone anything: not at a terminal, nor through a credential manager's window.
QUIET = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
PROGRESS = re.compile(r"([A-Z][a-z]+(?: [a-z]+)*):\s+(\d+)%")


class GitError(Said, Exception):
    """Git couldn't do it: its reason, in words."""


class Invalid(GitError):
    """What was asked for can't be done as given."""


class SshRefused(GitError):
    """SSH wouldn't connect to the remote's host: unknown, its key changed, or no key taken."""

    def __init__(self, found: Refusal):
        self.refusal = found
        host = named(found.host, found.port)
        if found.kind == "unknown":
            super().__init__(
                "JIG doesn't know the SSH host {host}, so Git didn't connect to it: check its "
                "fingerprints with whoever runs it (Scan SSH Host shows them), then add it to the "
                "known hosts in Preferences › Connections › SSH Keys, or with Add Known Host",
                host=host,
            )
        elif found.kind == "changed" and found.fingerprint:
            super().__init__(
                "The SSH host key of {host} has changed, to {fingerprint}, so Git didn't connect "
                "to it: the host may have been set up again, or someone may be in the way. Check "
                "with whoever runs it before removing the key kept for it from the known hosts",
                host=host,
                fingerprint=found.fingerprint,
            )
        elif found.kind == "changed":
            super().__init__(
                "The SSH host key of {host} has changed, so Git didn't connect to it: the host "
                "may have been set up again, or someone may be in the way. Check with whoever "
                "runs it before removing the key kept for it from the known hosts",
                host=host,
            )
        else:
            super().__init__(
                "{host} didn't accept any of the SSH keys offered: give it a key's public half "
                "(Get Public Key), or check the hosts each key is for",
                host=host,
            )


def program(env: Mapping[str, str]) -> str:
    try:
        return process.program(env, "git", "Git", "git-scm.com")
    except process.CommandError as e:
        raise GitError(Message.taken(str(e), e.said())) from e


def credentials(url: str, token: str, username: str = "") -> dict[str, str]:
    """Environment variables giving Git `token` for `url`'s host, through a credential helper
    that only that host's requests use. Nothing for no token, or for an address that isn't
    https:// or http://, which a token doesn't sign in to."""
    if not token:
        return {}
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return {}
    scope = f"credential.{parts.scheme}://{parts.netloc.rpartition('@')[2]}"
    # Git reads settings from GIT_CONFIG_KEY_n / GIT_CONFIG_VALUE_n; an empty helper first drops
    # the helpers Git's settings name for that host, so only the token answers.
    return {
        "GIT_CONFIG_COUNT": "2",
        "GIT_CONFIG_KEY_0": f"{scope}.helper",
        "GIT_CONFIG_VALUE_0": "",
        "GIT_CONFIG_KEY_1": f"{scope}.helper",
        "GIT_CONFIG_VALUE_1": HELPER,
        "JIG_GIT_USERNAME": username.strip() or TOKEN_USER,
        "JIG_GIT_TOKEN": token,
    }


def name(value: str, what: str) -> str:
    """A branch, remote or revision as given, refused when Git would read it as an option."""
    value = (value or "").strip()
    if value.startswith("-"):
        raise Invalid("{what} can't start with “-”: {value}", what=what, value=repr(value))
    return value


def reason(result: process.CommandResult) -> str:
    """What Git said went wrong, without its hints."""
    lines = [
        line.strip()
        for line in (result.stderr or result.stdout).splitlines()
        if line.strip() and not line.startswith("hint:")
    ]
    said = [
        re.sub(r"^(fatal|error): ", "", line)
        for line in lines
        if line.startswith(("fatal:", "error:"))
    ]
    text = "; ".join(said or lines[-3:])
    return text or f"git exited with {result.exit_code}"


async def git(
    args: list[str],
    cwd: Path,
    env: Mapping[str, str],
    *,
    stdin: str = "",
    timeout: float = 0,
    extra: Mapping[str, str] | None = None,
    on_progress: Callable[[float | None, str], None] | None = None,
    check: bool = True,
) -> process.CommandResult:
    """Run `git args` in `cwd`. With `check`, an exit code that isn't 0 is a `GitError` saying
    why. `on_progress(fraction, phase)` gets what `--progress` reports. Nothing the
    repository's own settings name is run (`settings.guarded`)."""
    full = {**env, **(extra or {}), **QUIET}
    argv = [program(full), *args]
    try:
        full = await guarded(argv[0], cwd, full)
    except Unchecked as e:
        raise GitError(Message(e.key, **e.values)) from e

    def output(text: str, stream: str) -> None:
        if on_progress and stream == "stderr":
            for line in re.split(r"[\r\n]", text):
                if found := PROGRESS.search(line):
                    on_progress(int(found[2]) / 100, found[1])

    try:
        result = await process.run_command(
            argv,
            cwd=cwd,
            env=full,
            stdin=stdin,
            timeout=timeout,
            on_output=output if on_progress else None,
        )
    except process.CommandError as e:
        raise GitError(Message.taken(str(e), e.said())) from e
    except TimeoutError as e:
        raise GitError(
            "Git took longer than {timeout} s and was stopped", timeout=f"{timeout:g}"
        ) from e
    if result.exit_code != 0 and (found := refusal(result.stderr)):
        raise SshRefused(found)
    if check and result.exit_code != 0:
        text = reason(result)
        if "not a git repository" in text.lower():
            raise GitError(
                "{cwd} isn't in a Git repository: clone one, or run git init there", cwd=cwd
            )
        if "user.email" in result.stderr or "user.name" in result.stderr:
            raise GitError(
                "Git doesn't know who you are: give an Author Name and Author Email, or set "
                "user.name and user.email in Git's settings (git config --global)"
            )
        raise GitError(text)
    return result


async def remote_url(cwd: Path, env: Mapping[str, str], remote: str, push: bool = False) -> str:
    """Where a remote points, or empty when there's no such remote."""
    args = ["remote", "get-url", *(["--push"] if push else []), "--end-of-options", remote]
    result = await git(args, cwd, env, check=False)
    return result.stdout.strip() if result.exit_code == 0 else ""


async def head(cwd: Path, env: Mapping[str, str]) -> str:
    """The commit checked out, or empty before the first."""
    result = await git(["rev-parse", "--verify", "-q", "HEAD"], cwd, env, check=False)
    return result.stdout.strip() if result.exit_code == 0 else ""


def default_name(url: str) -> str:
    """The folder `git clone` names after an address: its last part without `.git`."""
    last = re.split(r"[/:\\]", url.rstrip("/\\"))[-1]
    last = last.removesuffix(".git") or "repository"
    return last
