"""Git for the Git nodes (docs/nodes/git.md), through the `git` program as Run Command runs
programs (`process.run_command`): the engine's environment, Preferences' variables included, so
Git's own settings, SSH keys and credential helpers work as they do in a terminal.

Git never asks: a command that would wait for a password or a host key fails instead
(`GIT_TERMINAL_PROMPT=0`, and no terminal, since commands run in a session of their own). Over
SSH, the caller's `ssh` gives the options for the remote's host (JIG's keys and known hosts,
docs/architecture/ssh-keys/agent.md#what-uses-them), and ssh's refusal is said in words
(`SshRefused`). A token reaches Git through a credential helper set in the environment, for the
remote's host only, and never on the command line, where other programs could see it. A
repository's own settings never run a program (`settings.py`): a file system monitor, hooks,
filters, a credential helper or a signing program it names are turned off, the user's own kept.
What's read back is Git's porcelain output, which doesn't change between versions or languages.

Errors are `GitError`s in words, `Invalid` for what was asked."""

from .changing import SshFor, clone, commit, pull, push, switch
from .reading import diff, log, status
from .running import PULL_MODES, GitError, Invalid, SshRefused, credentials, head

__all__ = [
    "PULL_MODES",
    "SshFor",
    "GitError",
    "Invalid",
    "SshRefused",
    "clone",
    "commit",
    "credentials",
    "diff",
    "head",
    "log",
    "pull",
    "push",
    "status",
    "switch",
]
