"""Running programs (docs/editors/terminal.md): commands for Run Command, and the Terminal's
sessions (`sessions.py`), shells on pseudo-terminals among them (`terminals.py`). Both start in
the files folder by default, with the engine's environment, Preferences' variables included
(docs/architecture/deployment/settings.md#settings).

Commands can run with sudo. The password comes from an environment variable the node names, and
reaches sudo through an askpass helper (`sudo -A`), never the command's standard input, so a
command that needs no password can't read it. The helper answers once: a wrong password is tried
once, not three times, which would lock the account on systems that count failures."""

from .commands import (
    ASKPASS,
    MAX_OUTPUT,
    STOP_GRACE,
    UNIX,
    CommandError,
    CommandResult,
    command_line,
    program,
    run_command,
)
from .sessions import BACKLOG, MAX_PENDING_INPUT, Session, size
from .terminals import (
    ENABLE,
    Message,
    Terminal,
    Terminals,
    loopback,
    terminal_allowed,
)

__all__ = [
    "ASKPASS",
    "BACKLOG",
    "CommandError",
    "CommandResult",
    "ENABLE",
    "MAX_OUTPUT",
    "MAX_PENDING_INPUT",
    "Message",
    "STOP_GRACE",
    "Session",
    "Terminal",
    "Terminals",
    "UNIX",
    "command_line",
    "loopback",
    "program",
    "run_command",
    "size",
    "terminal_allowed",
]
