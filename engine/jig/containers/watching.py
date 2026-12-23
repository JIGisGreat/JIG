"""What keeps the Containers editor live (docs/editors/containers/editor.md#kept-live): Docker's
event stream read as changes to what's listed, and one container's stats read as its CPU and memory.
Both are streamed lines of JSON, followed until the stream ends or the task reading it is
cancelled; nothing is polled."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from ..messages import Message, msg
from .client import Api, checked

# What the editor lists, the only kinds of event asked for.
KINDS = ("container", "image", "network", "volume")
# Events that change nothing listed: a process run inside, a terminal resized, a file copied.
QUIET = ("exec_", "attach", "resize", "top", "archive-path", "extract-to-dir", "export", "copy")

EVENTS_FAILED = msg("Docker's events couldn't be followed: {why}")
STATS_FAILED = msg("Container {name}'s stats couldn't be read: {why}")


def change_of(line: dict[str, Any]) -> dict[str, str] | None:
    """An event as JIG announces it: the `kind` of thing, the `event` (start, die, destroy…),
    its `id` and `name`, and for a network's, the `container` connected or disconnected. None
    for one that changes nothing listed."""
    kind = str(line.get("Type") or line.get("type") or "")
    event = str(line.get("Action") or line.get("status") or "")
    if kind not in KINDS or not event or event.startswith(QUIET):
        return None
    # A health check's is "health_status: healthy".
    event = event.split(":", 1)[0].strip()
    actor = line.get("Actor") or {}
    attributes = actor.get("Attributes") or {}
    out = {
        "kind": kind,
        "event": event,
        "id": str(actor.get("ID") or line.get("id") or ""),
        "name": str(attributes.get("name") or ""),
    }
    if kind == "network" and attributes.get("container"):
        out["container"] = str(attributes["container"])
    return out


async def follow_events(api: Api, heard: Callable[[dict[str, str]], None]) -> None:
    """Each change Docker's event stream gives, until it ends (the daemon stopping)."""
    params = {"filters": json.dumps({"type": list(KINDS)})}
    async with api.lines("/events", params, Message(EVENTS_FAILED), method="GET") as lines:
        async for line in lines:
            if (change := change_of(line)) is not None:
                heard(change)


def usage_of(doc: dict[str, Any]) -> dict[str, Any] | None:
    """A stats document as the editor shows it: `cpu` as a percentage of one CPU (so up to
    `cpus` × 100, as `docker stats` says it), memory `used` without the page cache, and its
    `limit`. None for one without a reading (a stopped container's)."""
    if not doc.get("read") or str(doc["read"]).startswith("0001-"):
        return None
    cpu = doc.get("cpu_stats") or {}
    before = doc.get("precpu_stats") or {}
    usage = cpu.get("cpu_usage") or {}
    was = before.get("cpu_usage") or {}
    total = int(usage.get("total_usage") or 0) - int(was.get("total_usage") or 0)
    system = int(cpu.get("system_cpu_usage") or 0) - int(before.get("system_cpu_usage") or 0)
    cpus = int(cpu.get("online_cpus") or len(usage.get("percpu_usage") or []) or 1)
    percent = total / system * cpus * 100 if total > 0 and system > 0 else 0.0
    memory = doc.get("memory_stats") or {}
    stats = memory.get("stats") or {}
    # cgroup v2 names the page cache inactive_file, v1 cache.
    cache = int(stats.get("inactive_file") or stats.get("cache") or 0)
    used = max(0, int(memory.get("usage") or 0) - cache)
    limit = int(memory.get("limit") or 0)
    return {"cpu": round(percent, 1), "cpus": cpus, "used": used, "limit": limit}


async def follow_stats(api: Api, container: str, heard: Callable[[dict[str, Any]], None]) -> None:
    """A container's CPU and memory each time Docker reads them (about once a second), until the
    stream ends."""
    url = f"/containers/{checked(container, 'container')}/stats"
    failed = Message(STATS_FAILED, name=container)
    async with api.lines(url, {"stream": "true"}, failed, method="GET") as lines:
        async for doc in lines:
            if (usage := usage_of(doc)) is not None:
                heard(usage)
