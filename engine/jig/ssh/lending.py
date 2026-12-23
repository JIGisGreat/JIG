"""What Git is given to reach a remote over SSH
(docs/architecture/ssh-keys/agent.md#what-uses-them): the remote's host read from its address, the
keys for that host (a key that names hosts is used only for them), the `ssh` command line with JIG's
known hosts and strict checking, and what ssh said when it refused, in words."""

from __future__ import annotations

import fnmatch
import re
import shlex
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from .hosts import BRACKETED, PORT
from .store import SshKey

SCHEMES = ("ssh", "git+ssh", "ssh+git")
# `[user@]host:path`, as scp writes it: a colon before any slash, and no `://`. Git also takes
# `[host:port]:path` and `[user@host:port]:path`, and an IPv6 address in brackets.
SCP = re.compile(r"^(?:[^@/\[]+@)?(\[[^\]/]+\]|[^:/\[\]]+):(?!//)")
UNKNOWN = re.compile(r"No (\S+) host key is known for (\S+) and you have requested strict")
CHANGED = re.compile(r"Host key for (\S+) has changed and you have requested strict")
SENT = re.compile(r"key sent by the remote host is\s+(SHA256:[A-Za-z0-9+/]+)")
REFUSED = re.compile(r"(\S+): Permission denied \(([^)]*publickey[^)]*)\)")


def remote(url: str) -> tuple[str, int] | None:
    """The host and port an SSH remote's address names, lower case; None for any other address
    (https://, a folder, file://)."""
    url = (url or "").strip()
    if "://" in url:
        parts = urlsplit(url)
        if parts.scheme.lower() not in SCHEMES or not parts.hostname:
            return None
        try:
            return parts.hostname.lower(), parts.port or PORT
        except ValueError:
            return parts.hostname.lower(), PORT
    found = SCP.match(url)
    # A drive letter (`C:\…`) is a folder on Windows, as Git reads it.
    if not found or len(found[1]) == 1:
        return None
    if not found[1].startswith("["):
        return found[1].lower(), PORT
    inside = found[1][1:-1].rpartition("@")[2]
    host, colon, port = inside.rpartition(":")
    # `[host:port]`, as Git reads it; an IPv6 address has colons of its own and no port.
    if colon and host and ":" not in host and port.isdigit() and 0 < int(port) < 65536:
        return host.lower(), int(port)
    return inside.lower(), PORT


def matches(patterns: Iterable[str], host: str, port: int = PORT) -> bool:
    """Whether a key's hosts take `host`, as SSH's `Host` does: a pattern matching it, and no
    `!pattern` matching it. A pattern `[name]:port` also takes the host on that port."""
    names = [host] if port == PORT else [host, f"[{host}]:{port}"]
    taken = False
    for pattern in patterns:
        negated = pattern.startswith("!")
        p = pattern.removeprefix("!").lower()
        if bracketed := BRACKETED.match(p):
            hit = port == int(bracketed[2]) and fnmatch.fnmatchcase(host, bracketed[1])
        else:
            hit = any(fnmatch.fnmatchcase(n, p) for n in names)
        if hit and negated:
            return False
        taken = taken or hit
    return taken


def for_host(keys: Iterable[SshKey], host: str, port: int = PORT) -> list[SshKey]:
    """The keys Git uses for `host`: those naming it, or when none does, those naming no host;
    active keys first, then those Rotate replaced and kept, so a server the new key isn't on
    yet still takes the old one."""
    keys = sorted(keys, key=lambda k: k.state != "active")
    named = [k for k in keys if k.hosts and matches(k.hosts, host, port)]
    return named or [k for k in keys if not k.hosts]


def _file(path: Path | str) -> str:
    """A path as ssh's options read it: forward slashes, in double quotes when it has a space."""
    text = path.as_posix() if isinstance(path, Path) else path
    return f'"{text}"' if " " in text else text


def known_files(jigs: Path, env: Mapping[str, str]) -> list[str]:
    """JIG's known hosts, then the user's own: in the home the programs get, or ssh's `~`."""
    home = env.get("HOME") or env.get("USERPROFILE")
    own = (Path(home) / ".ssh" / "known_hosts").as_posix() if home else "~/.ssh/known_hosts"
    return [_file(jigs), _file(own)]


def options(
    known: list[str], identities: list[Path] | None, config: Path | None = None
) -> list[str]:
    """ssh's arguments checking hosts against `known` only, never asking anything; with
    `identities` (public halves, whose private halves the agent holds), only those keys, in
    that order; with `config`, JIG's SSH config, its host nicknames. Git's and Install Public
    Key's alike."""
    said = [
        f"UserKnownHostsFile={' '.join(known)}",
        "StrictHostKeyChecking=yes",
        "BatchMode=yes",
    ]
    if identities is not None:
        said.append("IdentitiesOnly=yes")
    words: list[str] = ["-F", config.as_posix()] if config is not None else []
    for option in said:
        words += ["-o", option]
    for file in identities or []:
        words += ["-i", PurePosixPath(file.as_posix()).as_posix()]
    return words


def command(known: list[str], identities: list[Path] | None, config: Path | None = None) -> str:
    """`GIT_SSH_COMMAND`: ssh with `options`, quoted for Git's shell."""
    return " ".join(["ssh", *(shlex.quote(w) for w in options(known, identities, config))])


@dataclass(frozen=True)
class Refusal:
    """Why ssh didn't connect: `unknown` (no key kept for the host), `changed` (a different key
    from the one kept) or `keys` (the host took none of the keys offered)."""

    kind: str
    host: str
    port: int = PORT
    fingerprint: str = ""


def _target(text: str) -> tuple[str, int]:
    if found := BRACKETED.match(text):
        return found[1].lower(), int(found[2])
    return text.rpartition("@")[2].lower(), PORT


def refusal(stderr: str) -> Refusal | None:
    """What ssh said when it wouldn't connect, read from its standard error; None for anything
    else, which Git's own reason says."""
    if found := UNKNOWN.search(stderr):
        return Refusal("unknown", *_target(found[2]))
    if found := CHANGED.search(stderr):
        sent = SENT.search(stderr)
        return Refusal("changed", *_target(found[1]), sent[1] if sent else "")
    if found := REFUSED.search(stderr):
        return Refusal("keys", *_target(found[1]))
    return None
