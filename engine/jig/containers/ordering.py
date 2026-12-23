"""A listing searched, narrowed and sorted before it's cut into pages
(docs/editors/containers/managing.md#whats-listed), so the editor can ask for a page at a time of
hundreds and still sort and search the whole: words matched as the editor's search matches them, a
kind's own filter (`show`), a column to sort by, and containers grouped by their Compose project."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..matching import matches

Item = dict[str, Any]


def _first_ip(c: Item) -> str:
    ips = c.get("ips") or []
    return str(ips[0].get("ip") or "") if ips else ""


def _first_port(c: Item) -> int:
    ports = c.get("ports") or []
    return int(ports[0].get("public") or 0) if ports else 0


# Each kind's columns that sort, by the key the editor names them with; the first is the order
# the engine lists them in anyway.
SORTS: dict[str, dict[str, Callable[[Item], Any]]] = {
    "containers": {
        "name": lambda c: str(c.get("name") or "").lower(),
        "state": lambda c: str(c.get("state") or ""),
        "image": lambda c: str(c.get("image") or "").lower(),
        "created": lambda c: str(c.get("created") or ""),
        "project": lambda c: str(c.get("project") or "").lower(),
        "ip": _first_ip,
        "ports": _first_port,
    },
    "images": {
        "tags": lambda i: i["tags"][0].lower() if i.get("tags") else "￿",
        "size": lambda i: int(i.get("size") or 0),
        "created": lambda i: str(i.get("created") or ""),
        "containers": lambda i: int(i.get("containers") or 0),
    },
    "networks": {
        "name": lambda n: str(n.get("name") or "").lower(),
        "driver": lambda n: str(n.get("driver") or ""),
        "scope": lambda n: str(n.get("scope") or ""),
        "created": lambda n: str(n.get("created") or ""),
        "containers": lambda n: int(n.get("containers") or 0),
    },
    "volumes": {
        "name": lambda v: str(v.get("name") or "").lower(),
        "driver": lambda v: str(v.get("driver") or ""),
        "project": lambda v: str(v.get("project") or "").lower(),
        "created": lambda v: str(v.get("created") or ""),
        "containers": lambda v: int(v.get("containers") or 0),
    },
}

STOPPED = ("exited", "created", "dead", "removing")


def _searched(kind: str, item: Item) -> list[str]:
    """The fields the search looks in, the name first."""
    if kind == "containers":
        fields = ["name", "image", "project", "service", "state", "status", "short_id"]
        ips = [str(x.get("ip") or "") for x in item.get("ips") or []]
        return [str(item.get(f) or "") for f in fields] + ips
    if kind == "images":
        return [" ".join(item.get("tags") or []), str(item.get("short_id") or "")]
    return [str(item.get(f) or "") for f in ("name", "driver", "project", "short_id")]


def shows(kind: str, item: Item, show: str) -> bool:
    """Whether a kind's filter leaves the item: a container's state (running, stopped, paused),
    and whether an image, network or volume is used (used, unused), an image untagged too
    (dangling)."""
    if not show:
        return True
    if kind == "containers":
        state = str(item.get("state") or "")
        return state in STOPPED if show == "stopped" else state == show
    if show == "dangling":
        return not item.get("tags")
    used = int(item.get("containers") or 0) > 0
    return used if show == "used" else not used


def counts(kind: str, items: list[Item]) -> dict[str, int]:
    """How many each of the kind's filters would leave, for the editor's filter."""
    names = ["running", "paused", "stopped"] if kind == "containers" else ["used", "unused"]
    if kind == "images":
        names.append("dangling")
    return {"all": len(items), **{n: sum(shows(kind, i, n) for i in items) for n in names}}


def narrowed(
    kind: str,
    items: list[Item],
    query: str = "",
    sort: str = "",
    descending: bool = False,
    show: str = "",
    grouped: bool = False,
) -> list[Item]:
    """The items the search and filter leave, sorted by `sort` (a key of `SORTS`, the listing's
    own order otherwise), then by name; `grouped` containers by project first, those in none
    last, `descending` reversing only within a project."""
    out = [i for i in items if shows(kind, i, show) and matches(query, *_searched(kind, i))]
    by = SORTS.get(kind, {}).get(sort)
    if by is not None:
        # Steady: the listing's order among those that sort alike.
        out.sort(key=by, reverse=descending)
    elif descending:
        out.reverse()
    if grouped and kind == "containers":
        out.sort(key=lambda c: (not c.get("project"), str(c.get("project") or "").lower()))
    return out


def stacks(items: list[Item]) -> dict[str, dict[str, int]]:
    """Each Compose project's containers and how many run, for a stack's heading: every one,
    whatever the page or the search shows."""
    out: dict[str, dict[str, int]] = {}
    for c in items:
        if project := c.get("project"):
            s = out.setdefault(project, {"containers": 0, "running": 0})
            s["containers"] += 1
            s["running"] += c.get("state") == "running"
    return out
