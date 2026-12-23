"""When JIG may reach Docker or Podman at all (docs/editors/containers/access.md#access): the socket
is root on the host, so containers are kept to this machine as the Terminal is."""

from __future__ import annotations

from collections.abc import Mapping

from ..messages import Message
from ..process import UNIX, loopback

ENABLE = "JIG_CONTAINERS"


def turned_on(environ: Mapping[str, str]) -> bool:
    return environ.get(ENABLE, "").strip().lower() in ("1", "true", "yes", "on")


def turned_off(environ: Mapping[str, str]) -> bool:
    return environ.get(ENABLE, "").strip().lower() in ("0", "false", "no", "off")


def containers_allowed(environ: Mapping[str, str]) -> tuple[bool, Message | None]:
    """Whether containers may be managed, and if not, why: only through a Unix socket (Linux and
    macOS), and only while the engine listens on this machine alone, unless `JIG_CONTAINERS`
    turns them on; `JIG_CONTAINERS=0` turns them off anywhere (scratch engines do, so a test
    never reaches the machine's own). `environ` is what the engine started with: where it
    listens can't be saved."""
    if turned_off(environ):
        return False, Message(
            "Containers are turned off: the engine was started with {setting}={value}.",
            setting=ENABLE,
            value=environ.get(ENABLE, "").strip(),
        )
    if not UNIX:
        return False, Message("Containers need Linux or macOS.")
    host = environ.get("JIG_HOST", "127.0.0.1")
    if loopback(host) or turned_on(environ):
        return True, None
    return False, Message(
        "JIG listens on {host}, where anyone who can reach it could run containers as root on "
        "this machine, so containers are off. Set {setting}=1 when starting the engine to turn "
        "them on.",
        host=host,
        setting=ENABLE,
    )
