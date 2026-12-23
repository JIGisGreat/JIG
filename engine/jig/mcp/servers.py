"""MCP servers (docs/ai/mcp/servers.md#servers): the servers JIG reaches tools through, each a
command run on this machine (stdio) or an address (Streamable HTTP), saved in `settings.json` under
`mcp_servers`, beside the connections and accounts, as they are: a command run here doesn't belong
in a file that's shared.

A key is never saved here. An argument, an environment variable's value or a header names a
variable instead, `${GITHUB_TOKEN}`, filled in when the server is started from the variables,
which a project can override and a secret keeps sealed
(docs/architecture/sign-in/secrets.md#secrets). A server's id is made once from its first name and
kept through renames."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ..messages import Said, msg
from ..storage import read_json, write_json

VARIABLE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# A variable named in a value: `${NAME}`.
REFERENCE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
# A header's name, as HTTP has it.
HEADER = re.compile(r"^[!#$%&'*+.^_`|~0-9A-Za-z-]+$")

# How a server is reached, in the order Preferences offers them.
TRANSPORTS = {
    "stdio": msg("Command"),
    "http": msg("Address"),
}

# What `change` takes.
FIELDS = (
    "name",
    "transport",
    "command",
    "args",
    "env",
    "url",
    "headers",
    "read_only",
    "client_id",
    "client_secret",
)
TEXT = ("name", "transport", "command", "url", "client_id", "client_secret")
# What a server is, for its Trusted and Read Only: changing any of these makes it another, no
# longer trusted and with no tool marked Read Only, as the program or what it's given has changed.
# What they come to with their variables filled in counts too (`McpServer.print`), so a variable
# changed elsewhere that changes what runs does as well.
WHO = ("transport", "command", "args", "env", "url", "headers", "client_id", "client_secret")
# Where each server's sign-in is kept, sealed (`oauth.Grants`).
GRANTS = "mcp_tokens"


class InvalidServer(Said, ValueError):
    pass


@dataclass(frozen=True)
class McpServer:
    id: str
    name: str
    transport: str = "stdio"
    # stdio's: the program, its arguments and the variables it's given besides the usual few.
    command: str = ""
    args: tuple[str, ...] = ()
    env: dict[str, str] = field(default_factory=dict)
    # Streamable HTTP's: its address, and headers sent with every request.
    url: str = ""
    headers: dict[str, str] = field(default_factory=dict)
    # The tools the user has said change nothing: every other tool is a side effect
    # (docs/ai/mcp/servers.md#read-only-tools).
    read_only: tuple[str, ...] = ()
    # The user's own OAuth client, for a server that doesn't register JIG itself: its id, and
    # its secret as a variable, `${NAME}` (docs/ai/mcp/signing-in.md).
    client_id: str = ""
    client_secret: str = ""
    # Its tools' results don't count as read from outside: the user's alone to set
    # (`Servers.trust`, docs/architecture/safeguards/untrusted-content.md#trusted-mcp-servers).
    trusted: bool = False
    # What it came to, with its variables filled in, when Trusted or Read Only were last set or
    # checked (`print`): a hash, never the values. Empty until the first check.
    seen: str = ""

    def print(self, environ: Mapping[str, str]) -> str:
        """A hash of what it runs or reaches, its `WHO` fields with the variables they name
        filled in from `environ`, salted by its id."""

        def filled(value: Any) -> Any:
            if isinstance(value, str):
                return fill(value, environ)
            if isinstance(value, Mapping):
                return {k: filled(v) for k, v in value.items()}
            if isinstance(value, tuple | list):
                return [filled(v) for v in value]
            return value

        who = {k: filled(getattr(self, k)) for k in WHO}
        return hashlib.sha256(json.dumps([self.id, who], sort_keys=True).encode()).hexdigest()

    def values(self) -> list[str]:
        """What may name variables: the command and its arguments and environment, or the
        address and headers."""
        if self.transport == "stdio":
            return [self.command, *self.args, *self.env.values()]
        return [self.url, *self.headers.values(), self.client_secret]

    def variables(self) -> list[str]:
        """The variables it names, each once, in order."""
        found: list[str] = []
        for text in self.values():
            found += [n for n in REFERENCE.findall(text) if n not in found]
        return found

    def stored(self) -> dict[str, Any]:
        return {**asdict(self), "args": list(self.args), "read_only": list(self.read_only)}


def fill(text: str, environ: Mapping[str, str]) -> str:
    """A value with the variables it names filled in; one that isn't set is empty."""
    return REFERENCE.sub(lambda m: environ.get(m.group(1), ""), text)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "server"


def _url(text: str) -> bool:
    try:
        parts = urlsplit(text)
        _ = parts.port  # raises for a port that isn't one
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.hostname) and " " not in text


def _texts(value: Any, what: str) -> tuple[str, ...]:
    if not isinstance(value, list | tuple) or not all(isinstance(v, str) for v in value):
        raise InvalidServer("{what} is a list of text", what=what)
    return tuple(value)


def _mapping(value: Any, what: str) -> dict[str, str]:
    if not isinstance(value, Mapping) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in value.items()
    ):
        raise InvalidServer("{what} is an object of names and text", what=what)
    return dict(value)


def _valid(s: McpServer) -> McpServer:
    if s.transport not in TRANSPORTS:
        raise InvalidServer(
            "unknown transport {transport}: they're {transports}",
            transport=repr(s.transport),
            transports=", ".join(TRANSPORTS),
        )
    if not s.name.strip():
        raise InvalidServer("give the server a name")
    url = s.url.strip()
    if url and not REFERENCE.search(url) and not _url(url):
        raise InvalidServer("the address is a URL, such as https://mcp.example.com/mcp")
    for name in s.env:
        if not VARIABLE.match(name):
            raise InvalidServer(
                "{name} isn't an environment variable's name: letters, digits and underscores, "
                "not starting with a digit",
                name=repr(name),
            )
    for name, value in s.headers.items():
        if not HEADER.match(name):
            raise InvalidServer("{name} isn't a header's name", name=repr(name))
        if "\r" in value or "\n" in value:
            raise InvalidServer("the header {name} is one line", name=name)
    secret = s.client_secret.strip()
    if secret and not REFERENCE.fullmatch(secret):
        raise InvalidServer(
            "the client secret names a variable, such as {reference}, never the secret itself",
            reference="${MCP_CLIENT_SECRET}",
        )
    return replace(
        s,
        name=s.name.strip(),
        client_id=s.client_id.strip(),
        client_secret=secret,
        command=s.command.strip(),
        url=url,
        read_only=tuple(dict.fromkeys(s.read_only)),
    )


def _read(stored: Mapping[str, Any]) -> McpServer:
    return _valid(
        McpServer(
            **{
                **stored,
                "args": _texts(stored.get("args", []), "args"),
                "env": _mapping(stored.get("env", {}), "env"),
                "headers": _mapping(stored.get("headers", {}), "headers"),
                "read_only": _texts(stored.get("read_only", []), "read_only"),
                "trusted": stored.get("trusted") is True,
                "seen": stored["seen"] if isinstance(stored.get("seen"), str) else "",
            }
        )
    )


class Servers:
    def __init__(self, file: Path):
        self.file = file
        self.items: list[McpServer] = []
        self.load()

    def load(self) -> None:
        self.items = []
        stored = read_json(self.file).get("mcp_servers")
        for s in stored if isinstance(stored, list) else []:
            try:
                self.items.append(_read(s))
            except (TypeError, AttributeError, InvalidServer):
                continue  # one written by a later JIG, or by hand: left out, not fatal

    def _save(self) -> None:
        data = read_json(self.file)
        data["mcp_servers"] = [s.stored() for s in self.items]
        grants = data.get(GRANTS)
        if isinstance(grants, dict):
            ids = {s.id for s in self.items}
            data[GRANTS] = {k: v for k, v in grants.items() if k in ids}
        write_json(self.file, data)

    def reset(self) -> None:
        """None at all, as on a first start."""
        data = read_json(self.file)
        data.pop("mcp_servers", None)
        data.pop(GRANTS, None)
        write_json(self.file, data)
        self.load()

    def get(self, id: str) -> McpServer:
        found = next((s for s in self.items if s.id == id), None)
        if found is None:
            raise LookupError(f"There's no MCP server {id!r}")
        return found

    def free_id(self, name: str) -> str:
        taken = {s.id for s in self.items}
        base = slug(name)
        id, n = base, 2
        while id in taken:
            id, n = f"{base}-{n}", n + 1
        return id

    def add(self, made: McpServer) -> McpServer:
        made = _valid(replace(made, id=self.free_id(made.name)))
        self.items.append(made)
        self._save()
        return made

    def change(
        self, id: str, changes: Mapping[str, Any], environ: Mapping[str, str] | None = None
    ) -> McpServer:
        """Set fields of a server (`FIELDS`). Its id stays. With `environ`, the variables it
        names as they are now, it's another server too when what its fields come to filled in
        has changed, and what it is now is kept (`checked`)."""
        wrong = sorted(set(changes) - set(FIELDS))
        if wrong:
            raise InvalidServer(
                "an MCP server has no field {wrong}: it has {fields}",
                wrong=repr(wrong[0]),
                fields=", ".join(FIELDS),
            )
        fields = {k: ("" if v is None and k in TEXT else v) for k, v in changes.items()}
        for k in TEXT:
            if k in fields and not isinstance(fields[k], str):
                raise InvalidServer("{field} is text", field=k)
        for k in ("args", "read_only"):
            if k in fields:
                fields[k] = _texts(fields[k] or [], k)
        for k in ("env", "headers"):
            if k in fields:
                fields[k] = _mapping(fields[k] or {}, k)
        was = self.get(id) if environ is None else self.checked(id, environ)
        now = _valid(replace(was, **fields))
        if any(getattr(now, k) != getattr(was, k) for k in WHO) or (
            environ is not None and now.print(environ) != was.print(environ)
        ):
            now = replace(now, trusted=False, read_only=())
        if environ is not None:
            now = replace(now, seen=now.print(environ))
        self.items = [now if s.id == id else s for s in self.items]
        self._save()
        return now

    def checked(self, id: str, environ: Mapping[str, str]) -> McpServer:
        """The server, its Trusted and Read Only cleared when what it runs or reaches, with its
        variables filled in from `environ`, isn't what it was when they were last set: a variable
        changed elsewhere (Preferences, a project) changes it as a changed field does. The first
        check only notes what it is."""
        s = self.get(id)
        now = s.print(environ)
        if s.seen == now:
            return s
        s = replace(s, seen=now, **({"trusted": False, "read_only": ()} if s.seen else {}))
        self.items = [s if x.id == id else x for x in self.items]
        self._save()
        return s

    def trust(self, id: str, trusted: bool, environ: Mapping[str, str] | None = None) -> McpServer:
        """Set whether its tools' results count as read from outside: never `change`'s, so
        only the user's own request reaches it (`operations.mcp.trust_mcp_server`)."""
        was = self.get(id) if environ is None else self.checked(id, environ)
        now = replace(was, trusted=trusted)
        self.items = [now if s.id == id else s for s in self.items]
        self._save()
        return now

    def remove(self, id: str) -> McpServer:
        gone = self.get(id)
        self.items = [s for s in self.items if s.id != id]
        self._save()
        return gone
