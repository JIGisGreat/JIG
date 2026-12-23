"""A container's actions (docs/editors/containers/managing.md#actions) over an open `Api`: each
finds the container first, by name or id, so it acts on the one it checked and names it, and refuses
JIG's own for what would stop it or cut it off. A stack is a Compose project's containers,
found by their label and started or stopped one by one."""

from __future__ import annotations

import re
from typing import Any

from ..messages import Message, msg
from . import listing, own
from .client import Api, checked
from .errors import Missing, Refused

# What JIG won't do to its own container, each said whole.
OWN = {
    "stop": msg("{name} is JIG's own container: JIG can't stop it"),
    "restart": msg("{name} is JIG's own container: JIG can't restart it"),
    "pause": msg("{name} is JIG's own container: JIG can't pause it"),
    "kill": msg("{name} is JIG's own container: JIG can't kill it"),
    "rename": msg("{name} is JIG's own container: JIG can't rename it"),
    "remove": msg("{name} is JIG's own container: JIG can't remove it"),
    "disconnect": msg("{name} is JIG's own container: JIG can't disconnect it from a network"),
}
NOT_RUNNING = msg("Container {name} isn't running")
NOT_PAUSED = msg("Container {name} isn't paused")
NAME_TAKEN = msg("There's already a container named {name}")
STILL_RUNNING = msg("Container {name} is running: stop it first, or remove it with Force")

# A container's name as Docker takes one.
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_SIGNAL = re.compile(r"^(SIG)?[A-Z0-9+-]+$")
RUNNING = ("running", "restarting", "paused")


def container_name(name: str) -> str:
    """A new container's name, refused when Docker wouldn't take it."""
    name = name.strip().lstrip("/")
    if not _NAME.match(name):
        raise Refused(
            Message(
                "{name} isn't a container's name: letters, digits, _ . and -, starting with a "
                "letter or digit",
                name=repr(name),
            )
        )
    return name


async def found(api: Api, name: str) -> dict[str, Any]:
    """A container by its name, id or the start of it, as listed, with Docker's document."""
    doc = await api.get(
        f"/containers/{checked(name, 'container')}/json", what="container", name=name
    )
    mine = own.own_id([str(doc.get("Id") or "")], own.hints())
    return {**listing.container(doc, mine), "inspect": doc}


async def target(api: Api, name: str, action: str = "") -> dict[str, Any]:
    """The container `name` is, refused when it's JIG's own and `action` is one of `OWN`."""
    c = await found(api, name)
    if c["own"] and action in OWN:
        raise Refused(Message(OWN[action], name=c["name"]))
    return c


def _done(c: dict[str, Any], changed: bool) -> dict[str, Any]:
    return {"id": c["id"], "name": c["name"], "changed": changed}


async def act(api: Api, name: str, action: str, **given: Any) -> dict[str, Any]:
    """Start, stop, restart, pause, resume or kill a container: its id, name, and whether it
    changed (starting one started already doesn't)."""
    c = await target(api, name, action)
    url = f"/containers/{c['id']}"
    shown = c["name"]
    if action == "start":
        changed, _ = await api.send("POST", f"{url}/start", what="container", name=shown)
    elif action in ("stop", "restart"):
        t = max(0, int(given.get("timeout", 10)))
        changed, _ = await api.send(
            "POST", f"{url}/{action}", {"t": t}, what="container", name=shown, wait=t
        )
    elif action == "pause":
        conflict = Message(NOT_RUNNING, name=shown)
        changed, _ = await api.send(
            "POST", f"{url}/pause", what="container", name=shown, conflict=conflict
        )
    elif action == "resume":
        conflict = Message(NOT_PAUSED, name=shown)
        changed, _ = await api.send(
            "POST", f"{url}/unpause", what="container", name=shown, conflict=conflict
        )
    elif action == "kill":
        signal = str(given.get("signal") or "SIGKILL").strip().upper()
        if not _SIGNAL.match(signal):
            raise Refused(Message("{signal} isn't a signal", signal=repr(signal)))
        conflict = Message(NOT_RUNNING, name=shown)
        changed, _ = await api.send(
            "POST",
            f"{url}/kill",
            {"signal": signal},
            what="container",
            name=shown,
            conflict=conflict,
        )
    else:
        raise ValueError(action)
    return _done(c, changed)


async def rename(api: Api, name: str, new: str) -> dict[str, Any]:
    """A container given a new name: its id, the name it had and the name it has."""
    new = container_name(new)
    c = await target(api, name, "rename")
    await api.send(
        "POST",
        f"/containers/{c['id']}/rename",
        {"name": new},
        what="container",
        name=c["name"],
        conflict=Message(NAME_TAKEN, name=new),
    )
    return {"id": c["id"], "name": new, "was": c["name"]}


async def remove(api: Api, name: str, force: bool, volumes: bool) -> dict[str, Any]:
    """A container removed, stopped first when `force`, its anonymous volumes with it when
    `volumes`: its id and name."""
    c = await target(api, name, "remove")
    await api.send(
        "DELETE",
        f"/containers/{c['id']}",
        {"force": str(force).lower(), "v": str(volumes).lower()},
        what="container",
        name=c["name"],
        conflict=Message(STILL_RUNNING, name=c["name"]),
    )
    return {"id": c["id"], "name": c["name"], "volumes": volumes}


async def stack(api: Api, project: str, action: str) -> dict[str, Any]:
    """Start or stop every container of a Compose project, by name; JIG's own is skipped when
    stopping. What was done to each, which were skipped, and which failed and why: one that
    fails doesn't stop the rest."""
    project = project.strip()
    listed = await api.get("/containers/json", {"all": "true"})
    mine = own.own_id((str(c.get("Id") or "") for c in listed or []), own.hints())
    members = sorted(
        (
            listing.container(c, mine)
            for c in listed or []
            if (c.get("Labels") or {}).get(listing.PROJECT) == project
        ),
        key=listing.by_name,
    )
    if not project or not members:
        raise Missing(Message("There's no stack {name}", name=project))
    done: list[str] = []
    skipped: list[str] = []
    failed: list[dict[str, Any]] = []
    for c in members:
        if action == "stop" and c["own"]:
            skipped.append(c["name"])
            continue
        if action == "start" and c["state"] == "running":
            continue
        if action == "stop" and c["state"] not in RUNNING:
            continue
        doing = "resume" if action == "start" and c["state"] == "paused" else action
        try:
            await act(api, c["id"], doing)
        except (Missing, Refused) as e:
            failed.append({"name": c["name"], "error": str(e)})
            continue
        done.append(c["name"])
    return {"project": project, "done": done, "skipped": skipped, "failed": failed}
