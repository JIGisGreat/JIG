"""A host's SSH keys fetched with `ssh-keyscan` (docs/architecture/ssh-keys/hosts.md#known-hosts),
to show and confirm before any is trusted. The host is checked first (`hosts.target`), and given
after `--`, so nothing reads as an option."""

from __future__ import annotations

import math
from collections.abc import Mapping
from pathlib import Path

from .. import process
from ..messages import Message, Said
from .hosts import HostKey, InvalidHost, named, parse

# Seconds ssh-keyscan waits for a host by default.
SCAN_TIMEOUT = 10.0
# What run_command gives it beyond its own wait, to look the name up and finish.
GRACE = 5.0


class ScanFailed(Said, Exception):
    """The host's keys couldn't be fetched: ssh-keyscan missing, the host not answering."""


def program(env: Mapping[str, str]) -> str:
    try:
        return process.program(env, "ssh-keyscan", "OpenSSH's client", "openssh.com")
    except process.CommandError as e:
        raise ScanFailed(Message.taken(str(e), e.said())) from e


async def scan(
    host: str, port: int, env: Mapping[str, str], cwd: Path, timeout: float = SCAN_TIMEOUT
) -> list[HostKey]:
    """The keys `host` offers on `port`, each of its types, none kept. `timeout` is seconds, 0
    for ssh-keyscan's own wait."""
    argv = [program(env), "-p", str(port)]
    if timeout > 0:
        argv += ["-T", str(max(1, math.ceil(timeout)))]
    argv += ["--", host]
    try:
        result = await process.run_command(
            argv, cwd=cwd, env=env, timeout=timeout + GRACE if timeout > 0 else 0
        )
    except process.CommandError as e:
        raise ScanFailed(Message.taken(str(e), e.said())) from e
    except TimeoutError as e:
        raise ScanFailed(
            "{host} didn't answer within {timeout} s",
            host=named(host, port),
            timeout=f"{timeout:g}",
        ) from e
    found: list[HostKey] = []
    for line in result.stdout.splitlines():
        try:
            keys = parse(line)
        except InvalidHost:
            continue  # a type JIG doesn't keep, such as DSA
        found.extend(k for k in keys if k.at(host, port) and k not in found)
    if not found:
        said = [
            x.strip()
            for x in result.stderr.splitlines()
            if x.strip() and not x.lstrip().startswith("#")
        ]
        raise ScanFailed(
            "No SSH host keys came from {host}: check its name and port, and that it runs an "
            "SSH server{why}",
            host=named(host, port),
            why=f" ({said[-1]})" if said else "",
        )
    return found
