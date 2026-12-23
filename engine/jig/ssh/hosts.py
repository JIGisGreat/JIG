"""Known hosts' names, keys and lines (docs/architecture/ssh-keys/hosts.md#known-hosts): a host's
name or address checked strictly, so nothing given to `ssh-keyscan` or written to the file can be
read as an option or a pattern; OpenSSH's `known_hosts` lines read and written, `[host]:port` for a
port other than 22, as OpenSSH writes them; and SHA256 fingerprints as `ssh-keygen -l` gives
them."""

from __future__ import annotations

import base64
import binascii
import ipaddress
import re
import struct
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ..messages import Said
from .keys import fingerprint

PORT = 22
# The host key types JIG keeps, the ones ssh-keyscan fetches; DSA is left out, as OpenSSH
# leaves it out.
TYPES = (
    "ssh-ed25519",
    "ssh-rsa",
    "ecdsa-sha2-nistp256",
    "ecdsa-sha2-nistp384",
    "ecdsa-sha2-nistp521",
    "sk-ssh-ed25519@openssh.com",
    "sk-ecdsa-sha2-nistp256@openssh.com",
)
# One part of a host's name between dots: letters, digits, `_` and `-`, never `-` first, so no
# name reads as an option.
LABEL = re.compile(r"^[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,61}[A-Za-z0-9_])?$")
BRACKETED = re.compile(r"^\[([^\[\]]+)\]:(\d{1,5})$")
SHA256 = re.compile(r"^[A-Za-z0-9+/]{43}$")
NAME_MOST = 253
# What JIG writes after a key, which ssh reads as a comment: when it was added.
ADDED = "added:"


class InvalidHost(Said, ValueError):
    """A host, port, line or fingerprint that can't be used."""


class HostKeyChanged(InvalidHost):
    """A host key that differs from the one of its type JIG keeps for that host."""


@dataclass(frozen=True)
class HostKey:
    host: str
    port: int
    type: str
    # The key's base64, as known_hosts has it.
    key: str
    added: str = ""

    @property
    def name(self) -> str:
        """The host as known_hosts names it: `host`, or `[host]:port` for another port."""
        return named(self.host, self.port)

    @property
    def fingerprint(self) -> str:
        return fingerprint(f"{self.type} {self.key}")

    def line(self) -> str:
        """Its known_hosts line, its date as the comment ssh skips."""
        tail = f" {ADDED}{self.added}" if self.added else ""
        return f"{self.name} {self.type} {self.key}{tail}"

    def at(self, host: str, port: int) -> bool:
        return self.host == host and self.port == port


def named(host: str, port: int) -> str:
    return host if port == PORT else f"[{host}]:{port}"


def host_name(value: Any) -> str:
    """A host's name or address, lower case, as ssh compares them; refused when it's anything
    else: empty, with a space or a comma, a pattern, hashed, or starting with `-`."""
    name = value.strip() if isinstance(value, str) else ""
    if not name:
        raise InvalidHost("Give a host's name or address, such as github.com")
    if name.startswith("|"):
        raise InvalidHost(
            "Hashed host names can't be listed: give the line ssh-keyscan writes without -H"
        )
    if any(c in name for c in "*?!"):
        raise InvalidHost(
            "{host} is a pattern: JIG keeps a host's own name or address", host=repr(name)
        )
    try:
        address = ipaddress.ip_address(name)
    except ValueError:
        address = None
    if address is not None:
        if isinstance(address, ipaddress.IPv6Address) and address.scope_id:
            raise InvalidHost("Give an address without a zone (%…): {host}", host=repr(name))
        return address.compressed
    if len(name) > NAME_MOST or not all(LABEL.match(part) for part in name.split(".")):
        raise InvalidHost(
            "{host} isn't a host's name or address: letters, digits, dots and hyphens, not "
            "starting with a hyphen",
            host=repr(name),
        )
    return name.lower()


def port_number(value: Any) -> int:
    if value is None or value == "" or value == 0:
        return PORT
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or value != int(value)
        or not 1 <= value <= 65535
    ):
        raise InvalidHost("A port is a whole number from 1 to 65535, not {port}", port=repr(value))
    return int(value)


def target(host: Any, port: Any = PORT) -> tuple[str, int]:
    """A host and its port, from the host alone or as `[host]:port`, as known_hosts writes it;
    a port given beside that must be 22 (the default) or the same."""
    text = host.strip() if isinstance(host, str) else ""
    given = port_number(port)
    if found := BRACKETED.match(text):
        inside = port_number(int(found[2]))
        if given not in (PORT, inside):
            raise InvalidHost(
                "{host} says port {inside}, and Port says {port}: give one",
                host=text,
                inside=inside,
                port=given,
            )
        return host_name(found[1]), inside
    return host_name(text), given


def fingerprint_given(value: Any) -> str:
    """A SHA256 fingerprint as given, with or without `SHA256:` and its padding, as kept."""
    text = value.strip() if isinstance(value, str) else ""
    bare = text[7:] if text.upper().startswith("SHA256:") else text
    bare = bare.rstrip("=")
    if not SHA256.match(bare):
        raise InvalidHost(
            "{fingerprint} isn't a SHA256 fingerprint, as ssh-keygen -l and Scan SSH Host give "
            "them: SHA256: and 43 characters",
            fingerprint=repr(text),
        )
    return "SHA256:" + bare


def _checked_key(type: str, key: str) -> None:
    """A host key's base64: it decodes, and names its own type first, as SSH's keys do."""
    if type not in TYPES:
        raise InvalidHost(
            "{type} isn't a host key type JIG keeps: it keeps {types}",
            type=repr(type),
            types=", ".join(TYPES),
        )
    try:
        data = base64.b64decode(key, validate=True)
    except (binascii.Error, ValueError) as e:
        raise InvalidHost("The {type} key isn't base64", type=type) from e
    inside = b""
    if len(data) >= 4:
        (size,) = struct.unpack(">I", data[:4])
        inside = data[4 : 4 + size]
    if inside != type.encode():
        raise InvalidHost("The key's data isn't a {type} key", type=type)


def _date(text: str) -> str:
    """The date after `added:` when it is one (ISO 8601, as JIG writes it); otherwise none, so
    whatever else a line said there isn't listed or written back."""
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return ""
    return text


def parse(line: str) -> list[HostKey]:
    """A known_hosts line as host keys, one for each host it names (`a,b ssh-ed25519 AAAA…`),
    with the date JIG wrote after it, if any. Refused: markers (@cert-authority, @revoked),
    hashed names, patterns, and keys that aren't what they say."""
    fields = line.split()
    if not fields or fields[0].startswith("#"):
        return []
    if fields[0].startswith("@"):
        raise InvalidHost("JIG keeps host keys, not {marker} lines", marker=fields[0])
    if len(fields) < 3:
        raise InvalidHost(
            "A known_hosts line is a host, a key type and the key, such as ssh-keyscan writes"
        )
    hosts, type, key = fields[:3]
    comment = fields[3] if len(fields) > 3 else ""
    added = _date(comment[len(ADDED) :]) if comment.startswith(ADDED) else ""
    _checked_key(type, key)
    out: list[HostKey] = []
    for one in hosts.split(","):
        host, port = target(one)
        found = HostKey(host, port, type, key, added)
        if found not in out:
            out.append(found)
    return out
