"""A key's public half added to a host's `~/.ssh/authorized_keys`, or taken out of it
(docs/architecture/ssh-keys/keys.md#installing-on-a-host), through ssh with Git's options. What runs
on the host is one of two fixed scripts, never built from what's given: the public line goes on
ssh's standard input, and the host, port and user are checked strictly first and given as ssh's
own arguments, the host after `--`.

The scripts are POSIX sh, run by `sh -c '…'` whatever the user's own shell is, on one line and
without `'` or `!`, so a csh or fish login shell passes them on as they are. A line matches by its
key's type and data, whatever its comment or options (`from="…" ssh-ed25519 AAAA… me@laptop`)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .hosts import InvalidHost

# A user's name as `ssh -l` takes it: letters, digits, `.`, `_` and `-`, never `-` first.
USER = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]{0,63}$")

# The first two fields of the line on standard input, the key's type and data; then whether a
# line of the file has those two fields one after the other, as `awk` reads its words.
_READ = 'IFS= read -r l; set -f; set -- $l; t=$1; b=$2; [ -n "$b" ] || exit 2; cd || exit 3; '
_HAS = (
    'awk -v t="$t" -v b="$b" "{for(i=1;i<NF;i++) if(\\$i==t&&\\$(i+1)==b) f=1} '
    'END{exit f?0:1}" "$f"'
)

# Add the line unless it's there: `~/.ssh` made 0700 and the file 0600 when they're missing, as
# OpenSSH asks; those there already are left as they are. A file not ending in a new line gets
# one first.
INSTALL = (
    _READ + "[ -d .ssh ] || mkdir -m 700 .ssh || exit 3; f=.ssh/authorized_keys; "
    '[ -e "$f" ] || (umask 077 && : > "$f") || exit 3; '
    f"if {_HAS}; then echo present; exit 0; fi; "
    'if [ -s "$f" ] && [ -n "$(tail -c 1 "$f")" ]; then echo >> "$f" || exit 3; fi; '
    'printf "%s\\n" "$l" >> "$f" || exit 3; echo added'
)

# Take out every line with the key, keeping the others in order: written to a copy beside it,
# then back over the file, so its permissions, owner and links stay as they were.
REMOVE = (
    _READ + 'f=.ssh/authorized_keys; [ -f "$f" ] || { echo absent; exit 0; }; '
    f"if {_HAS}; then :; else echo absent; exit 0; fi; "
    'n="$f.jig.$$"; umask 077; '
    'awk -v t="$t" -v b="$b" "{for(i=1;i<NF;i++) if(\\$i==t&&\\$(i+1)==b) next; print}" '
    '"$f" > "$n" || { rm -f "$n"; exit 3; }; '
    'cat "$n" > "$f" || { rm -f "$n"; exit 3; }; rm -f "$n"; echo removed'
)

# What each script says it did, on its last line.
SAID = {"added", "present", "removed", "absent"}


def user_name(value: object) -> str:
    """A user's name to sign in as, refused when it could be read as an option or is anything
    but a name."""
    name = value.strip() if isinstance(value, str) else ""
    if not name:
        raise InvalidHost("Give the user to sign in to the host as, such as deploy")
    if not USER.match(name):
        raise InvalidHost(
            "{user} isn't a user's name: letters, digits, dots, _ and -, not starting with -",
            user=repr(name),
        )
    return name


def remote(script: str) -> str:
    """The command ssh gives the host's shell: the script, quoted for it."""
    assert "'" not in script and "!" not in script and "\n" not in script
    return f"sh -c '{script}'"


def argv(
    program: str, options: list[str], host: str, port: int, user: str, script: str, wait: float
) -> list[str]:
    """ssh's command line: Git's options, the wait to connect, the port and user, then the host
    after `--` and the fixed script."""
    connect = ["-o", f"ConnectTimeout={max(1, round(wait))}"] if wait > 0 else []
    return [program, *options, *connect, "-p", str(port), "-l", user, "--", host, remote(script)]


@dataclass(frozen=True)
class Done:
    """What a script said it did (`added`, `present`, `removed` or `absent`), or None when it
    didn't get that far, with why."""

    said: str | None
    why: str = ""


def outcome(code: int, stdout: str, stderr: str) -> Done:
    lines = [x.strip() for x in stdout.splitlines() if x.strip()]
    if code == 0 and lines and lines[-1] in SAID:
        return Done(lines[-1])
    said = [x.strip() for x in stderr.splitlines() if x.strip()]
    if code == 2:
        return Done(None, "the key's public line didn't reach the host")
    return Done(None, said[-1] if said else f"it exited with {code}")
