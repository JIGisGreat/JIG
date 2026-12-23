"""JIG's own container, when it runs in one
(docs/editors/containers/managing.md#jigs-own-container): its id from the files Docker and Podman
mount into it, or its host name, which Docker sets to the id's first twelve digits."""

from __future__ import annotations

import re
import socket
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

# The files a container is given at these places come from its own folder, whose path has its id.
_GIVEN = ("/etc/hostname", "/etc/hosts", "/etc/resolv.conf")
_ID = re.compile(r"(?:containers/|overlay-containers/|libpod-|docker-|docker/)([0-9a-f]{64})")
_SHORT = re.compile(r"^[0-9a-f]{12}$")


@dataclass(frozen=True)
class Hints:
    """What this process can tell of the container it's in: an id read from its mounts or
    cgroup, its host name, and whether it's in a container at all (`/.dockerenv`,
    `/run/.containerenv`)."""

    id: str | None
    hostname: str
    inside: bool


def _from_mounts(text: str) -> str | None:
    """The id in the root of a mount at one of `_GIVEN`; a line of the host's own mounts that
    names a container's folder is never at those places."""
    for line in text.splitlines():
        fields = line.split()
        if len(fields) > 4 and fields[4] in _GIVEN and (m := _ID.search(fields[3])):
            return m.group(1)
    return None


def _from_cgroup(text: str) -> str | None:
    for line in text.splitlines():
        if m := _ID.search(line):
            return m.group(1)
    return None


def hints() -> Hints:
    """Read from `/proc/self`; tests replace it, so no test reads the machine's own."""
    found: str | None = None
    for path, read in (
        (Path("/proc/self/mountinfo"), _from_mounts),
        (Path("/proc/self/cgroup"), _from_cgroup),
    ):
        try:
            found = read(path.read_text())
        except OSError:
            continue
        if found:
            break
    inside = Path("/.dockerenv").exists() or Path("/run/.containerenv").exists()
    return Hints(found, socket.gethostname(), inside or found is not None)


def own_id(ids: Iterable[str], h: Hints) -> str | None:
    """Which of the containers' ids is JIG's own: the one its mounts name, or, inside a
    container, the one its host name begins, when only one does."""
    ids = list(ids)
    if h.id and h.id in ids:
        return h.id
    if h.inside and _SHORT.match(h.hostname):
        starts = [i for i in ids if i.startswith(h.hostname)]
        if len(starts) == 1:
            return starts[0]
    return None
