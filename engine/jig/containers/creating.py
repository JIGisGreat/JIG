"""A container made from Add Container's short form
(docs/editors/containers/managing.md#creating-one): an image, a name, published ports, volumes and
folders, environment and a restart policy, as `docker run` writes them, turned into the body
Docker's `/containers/create` takes."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from ..messages import Message, msg
from .acting import container_name
from .client import Api, checked
from .errors import Refused

RESTART = ("no", "always", "unless-stopped", "on-failure")
NO_IMAGE = msg("There's no image {name} here: pull it first, with Pull Container Image")
TAKEN = msg("There's already a container named {name}")

# [ip:][public:]private[/tcp|udp|sctp], as `docker run -p` takes it; an IPv6 address in [].
_PORT = re.compile(
    r"^(?:(?P<ip>\[[0-9A-Fa-f:.]+\]|\d{1,3}(?:\.\d{1,3}){3}):)?(?:(?P<public>\d{1,5}):)?"
    r"(?P<private>\d{1,5})(?:/(?P<type>tcp|udp|sctp))?$"
)
_VARIABLE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")


def _bad(what: str, value: Any) -> Refused:
    return Refused(Message("{value} isn't {what}", value=repr(value), what=Message(what)))


def ports(given: Any) -> tuple[dict[str, Any], dict[str, list[dict[str, str]]]]:
    """Ports to publish, each `8080:80`, `127.0.0.1:8080:80/tcp` or `80` (any free port): what
    the container exposes and what's bound on the host."""
    exposed: dict[str, Any] = {}
    bound: dict[str, list[dict[str, str]]] = {}
    for p in given or []:
        m = _PORT.match(str(p).strip())
        if not m or not 0 < int(m["private"]) < 65536 or int(m["public"] or 1) > 65535:
            raise _bad(msg("a port to publish, such as 8080:80"), p)
        key = f"{int(m['private'])}/{m['type'] or 'tcp'}"
        exposed[key] = {}
        bound.setdefault(key, []).append(
            {"HostIp": (m["ip"] or "").strip("[]"), "HostPort": m["public"] or ""}
        )
    return exposed, bound


def binds(given: Any) -> list[str]:
    """Volumes and folders to mount, each `name:/path`, `/host/folder:/path` or with `:ro`."""
    out: list[str] = []
    for b in given or []:
        parts = str(b).strip().split(":")
        mode = parts.pop() if len(parts) == 3 else ""
        if len(parts) != 2 or not parts[0] or not parts[1].startswith("/"):
            raise _bad(msg("a volume to mount, such as data:/var/lib/data"), b)
        if mode not in ("", "ro", "rw"):
            raise _bad(msg("a volume to mount, such as data:/var/lib/data"), b)
        out.append(":".join([*parts, *([mode] if mode else [])]))
    return out


def environment(given: Any) -> list[str]:
    """Variables, as an object of names and values or a list of `NAME=value`."""
    pairs: list[tuple[str, str]] = []
    if isinstance(given, Mapping):
        pairs = [(str(k), "" if v is None else str(v)) for k, v in given.items()]
    else:
        for line in given or []:
            name, eq, value = str(line).partition("=")
            if not eq:
                raise _bad(msg("a variable, such as NAME=value"), line)
            pairs.append((name, value))
    for name, _ in pairs:
        if not _VARIABLE.match(name):
            raise _bad(msg("a variable's name"), name)
    return [f"{k}={v}" for k, v in pairs]


def body(image: str, given_ports: Any, volumes: Any, env: Any, restart: str) -> dict[str, Any]:
    """Docker's body for `/containers/create`."""
    if restart not in RESTART:
        raise _bad(msg("a restart policy: no, always, unless-stopped or on-failure"), restart)
    exposed, bound = ports(given_ports)
    return {
        "Image": image,
        "Env": environment(env),
        "ExposedPorts": exposed,
        "HostConfig": {
            "PortBindings": bound,
            "Binds": binds(volumes),
            "RestartPolicy": {"Name": "" if restart == "no" else restart},
        },
    }


async def create(
    api: Api,
    image: str,
    name: str = "",
    given_ports: Any = (),
    volumes: Any = (),
    env: Any = None,
    restart: str = "no",
) -> dict[str, Any]:
    """A container made, not started: its id, name and Docker's warnings."""
    image = image.strip()
    checked(image, "image")
    params = {"name": container_name(name)} if name.strip() else {}
    _, made = await api.send(
        "POST",
        "/containers/create",
        params,
        body(image, given_ports, volumes, env, restart),
        missing=Message(NO_IMAGE, name=image),
        conflict=Message(TAKEN, name=params.get("name", "")),
    )
    cid = str((made or {}).get("Id") or "")
    doc = await api.get(f"/containers/{cid}/json", what="container", name=cid)
    return {
        "id": cid,
        "name": str(doc.get("Name") or cid[:12]).lstrip("/"),
        "warnings": [str(w) for w in (made or {}).get("Warnings") or []],
    }
