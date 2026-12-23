"""Where Docker's or Podman's socket is (docs/editors/containers/access.md#finding-the-socket): the
places tried in order, the first that's a socket JIG may open used, and why none was when none
is."""

from __future__ import annotations

import os
import stat
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from ..messages import Message, msg
from . import own
from .errors import Unreachable

Found = Literal["ok", "missing", "denied", "not_socket"]

# What each place is, as the status names it.
DOCKER_HOST = "DOCKER_HOST"
DOCKER = "docker"
PODMAN_ROOTLESS = "podman_rootless"
PODMAN = "podman"

NO_SOCKET = msg(
    "No Docker or Podman socket was found. Start Docker or Podman, or give JIG one: set "
    "DOCKER_HOST to unix:// and its path, or in Docker mount /var/run/docker.sock into JIG's "
    "container (compose.yaml has the line)."
)
# In a container, the mount reaches it only once the container is made again: `restart`, and
# sometimes `up -d`, keep the old one (docs/editors/containers/access.md#access).
NO_SOCKET_INSIDE = msg(
    "No Docker or Podman socket was found. JIG runs in a container: mount /var/run/docker.sock "
    "into it (compose.yaml has the line), then recreate it with docker compose up -d "
    "--force-recreate, since a restart, and sometimes up -d, keeps the old container without "
    "the mount."
)
DENIED = msg(
    "JIG can't open {path}: the user it runs as isn't allowed. Add them to the socket's group "
    "(docker), or use rootless Podman's socket, which is theirs."
)


@dataclass(frozen=True)
class Candidate:
    path: str
    source: str


def candidates(environ: Mapping[str, str]) -> list[Candidate]:
    """The places a socket may be, in the order they're tried: `DOCKER_HOST` when it names a
    `unix://` socket, Docker's own, rootless Podman's under `$XDG_RUNTIME_DIR`, then Podman's
    run as root. Tests replace it."""
    out: list[Candidate] = []
    host = environ.get("DOCKER_HOST", "").strip()
    if host.startswith("unix://") and len(host) > len("unix://"):
        out.append(Candidate(host.removeprefix("unix://"), DOCKER_HOST))
    out.append(Candidate("/var/run/docker.sock", DOCKER))
    if runtime := environ.get("XDG_RUNTIME_DIR", "").strip():
        out.append(Candidate(f"{runtime.rstrip('/')}/podman/podman.sock", PODMAN_ROOTLESS))
    out.append(Candidate("/run/podman/podman.sock", PODMAN))
    return out


def probe(path: str) -> Found:
    """Whether `path` is a socket this process may open; only looked at, never connected to.
    Tests replace it, so no test sees the machine's own sockets."""
    try:
        st = os.stat(path)
    except PermissionError:
        return "denied"
    except OSError:
        return "missing"
    if not stat.S_ISSOCK(st.st_mode):
        return "not_socket"
    if not os.access(path, os.R_OK | os.W_OK):
        return "denied"
    return "ok"


@dataclass(frozen=True)
class Socket:
    """The socket used, the place it came from, and every place tried with what was there."""

    path: str
    source: str
    tried: list[dict[str, str]]


def tried(environ: Mapping[str, str]) -> list[dict[str, str]]:
    """Each place, in order, with what's there; a `DOCKER_HOST` JIG doesn't reach (`tcp://`,
    `ssh://`) as `unsupported`."""
    out: list[dict[str, str]] = []
    host = environ.get("DOCKER_HOST", "").strip()
    if host and not host.startswith("unix://"):
        out.append({"path": host, "source": DOCKER_HOST, "found": "unsupported"})
    for c in candidates(environ):
        out.append({"path": c.path, "source": c.source, "found": probe(c.path)})
    return out


def find(environ: Mapping[str, str]) -> Socket:
    """The first place with a socket JIG may open; `Unreachable` naming one it may not, or saying
    how to give one when there's none."""
    places = tried(environ)
    for p in places:
        if p["found"] == "ok":
            return Socket(p["path"], p["source"], places)
    denied = next((p for p in places if p["found"] == "denied"), None)
    if denied is not None:
        raise Unreachable(Message(DENIED, path=denied["path"]))
    raise Unreachable(NO_SOCKET_INSIDE if own.hints().inside else NO_SOCKET)
