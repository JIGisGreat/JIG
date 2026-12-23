"""Git nodes (docs/nodes/git.md), in File › Git: reading a repository (Status, Log, Diff),
which agents do without asking and which isn't cached, and changing it (Clone, Commit, Pull,
Push, Switch Branch), which declares side effects. All are the `git_*` operations over `git.py`,
which runs the `git` program; any other Git command is Run Command's."""

from . import change, clone, read

MODULES = (read, clone, change)
