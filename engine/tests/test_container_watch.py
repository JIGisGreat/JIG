"""The Containers editor kept live and listed a page at a time (docs/editors/containers/README.md):
Docker's event stream followed while a window shows the editor and announced as changes, opened
again when the daemon comes back; stats read only for the containers shown; and a listing
searched, narrowed, sorted and grouped before its page is cut, hundreds at once. Every request
reaches the stand-in (`docker_api.py`)."""

from __future__ import annotations

import asyncio
import contextlib
import time
from typing import Any

from docker_api import DB, STATS_BUSY, STATS_IDLE, WEB, container, event, ok
from docker_api import stand_in as stand_in
from helpers import make_ops
from test_operations import client

from jig.api import watching as window_messages
from jig.containers import watching
from jig.operations import container_watch


async def until(seen: list[dict[str, Any]], test, seconds: float = 2.0) -> dict[str, Any]:
    """The first of `seen` that passes `test`, waiting for it."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        found = next((e for e in seen if test(e)), None)
        if found is not None:
            return found
        await asyncio.sleep(0.01)
    raise AssertionError(f"never seen: {seen}")


async def soon(check, seconds: float = 2.0) -> None:
    """Wait for `check()` to hold."""
    end = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < end, "never held"
        await asyncio.sleep(0.01)


def changes(seen: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {k: v for k, v in e.items() if k not in ("type", "what")}
        for e in seen
        if e.get("what") == "containers"
    ]


def test_events_are_read_as_what_they_change():
    assert watching.change_of(event("container", "start", WEB, "web")) == {
        "kind": "container",
        "event": "start",
        "id": WEB,
        "name": "web",
    }
    health = watching.change_of(event("container", "health_status: healthy", WEB, "web"))
    assert health and health["event"] == "health_status"
    joined = watching.change_of(event("network", "connect", "n" * 64, "site", container=WEB))
    assert joined and joined["container"] == WEB
    # What changes nothing listed, and what isn't listed at all.
    assert watching.change_of(event("container", "exec_start: sh", WEB)) is None
    assert watching.change_of(event("container", "resize", WEB)) is None
    assert watching.change_of(event("daemon", "reload", "x")) is None


def test_stats_are_read_as_docker_stats_says_them():
    assert watching.usage_of(STATS_IDLE) is None
    # A quarter of one CPU's time, and memory without its page cache.
    assert watching.usage_of(STATS_BUSY) == {
        "cpu": 25.0,
        "cpus": 4,
        "used": 200_000_000,
        "limit": 1_000_000_000,
    }


def test_the_event_stream_is_followed_while_a_window_shows_the_editor(
    tmp_path, docker, monkeypatch
):
    monkeypatch.setattr(container_watch, "BACKOFF", (0.0,))
    ops = make_ops(tmp_path)
    seen: list[dict[str, Any]] = []
    ops.listeners.add(seen.append)

    async def go():
        ops.containers_shown("w1", True, [])
        ops.containers_shown("w2", True, [])
        await soon(lambda: docker.streams == 1)
        docker.events.put_nowait(event("container", "exec_create: sh", WEB, "web"))
        docker.events.put_nowait(event("container", "die", WEB, "web"))
        await until(seen, lambda e: e.get("event") == "die")
        assert changes(seen) == [{"kind": "container", "event": "die", "id": WEB, "name": "web"}]
        # One stream for every window.
        assert docker.streams == 1

        # The daemon restarts: said, and followed again once it's back.
        docker.events.put_nowait(None)
        await until(seen, lambda e: e.get("event") == "back")
        assert [c["event"] for c in changes(seen)] == ["die", "lost", "back"]
        assert docker.streams == 2

        # Followed until the last window lets it go.
        ops.containers_shown("w1", False, [])
        assert ops._container_watch.events is not None
        ops.containers_shown("w2", False, [])
        assert ops._container_watch.events is None
        await asyncio.sleep(0.05)
        docker.events.put_nowait(event("container", "start", WEB, "web"))
        await asyncio.sleep(0.05)
        assert changes(seen)[-1]["event"] == "back"
        await ops.stop_containers()

    asyncio.run(go())
    # Only the kinds the editor lists.
    asked = next(s for s in docker.seen if s.startswith("GET /events"))
    assert "container" in asked and "volume" in asked and "daemon" not in asked


def test_with_no_socket_it_waits_longer_each_time(tmp_path, monkeypatch):
    # The conftest's `no_docker`: there's no socket anywhere.
    slept: list[float] = []

    async def sleep(seconds: float) -> None:
        slept.append(seconds)
        if len(slept) >= 6:
            raise asyncio.CancelledError

    monkeypatch.setattr(container_watch.asyncio, "sleep", sleep)
    ops = make_ops(tmp_path)
    seen: list[dict[str, Any]] = []
    ops.listeners.add(seen.append)

    async def go():
        ops.containers_shown("w", True, [])
        task = ops._container_watch.events
        assert task is not None
        with contextlib.suppress(asyncio.CancelledError):
            await task

    asyncio.run(go())
    assert slept == [1.0, 2.0, 5.0, 10.0, 30.0, 30.0]
    # Lost once, not each time.
    assert [c["event"] for c in changes(seen)] == ["lost"]


def test_stats_are_read_only_for_the_containers_shown(tmp_path, docker):
    ops = make_ops(tmp_path)
    seen: list[dict[str, Any]] = []
    ops.listeners.add(seen.append)

    async def go():
        ops.containers_shown("w1", True, [WEB])
        ops.containers_shown("w2", True, [WEB, DB])
        got = await until(seen, lambda e: e.get("stats", {}).get("id") == WEB)
        usage = {"cpu": 25.0, "cpus": 4, "used": 200_000_000, "limit": 1_000_000_000}
        assert got == {"type": "changed", "what": "containers", "stats": {"id": WEB, **usage}}
        await until(seen, lambda e: e.get("stats", {}).get("id") == DB)
        # One stream per container, however many windows show it.
        assert docker.stats_open == {WEB, DB}
        assert len([s for s in docker.seen if s.startswith(f"GET /containers/{WEB}/stats")]) == 1

        ops.containers_shown("w2", True, [])
        await soon(lambda: docker.stats_open == {WEB})
        ops.containers_shown("w1", False, [])
        await soon(lambda: docker.stats_open == set())
        # A container that's gone isn't asked for again.
        ops.containers_shown("w1", True, ["nothere"])
        await soon(lambda: ops._container_watch.stats["nothere"].done())
        await ops.stop_containers()

    asyncio.run(go())


def test_a_window_says_what_it_shows_on_its_events_socket(tmp_path, docker):
    ops = make_ops(tmp_path)
    ws: Any = object()
    handle = window_messages.received(ops, ws)

    async def go():
        handle('{"type": "containers", "open": true, "stats": ["' + WEB + '", 3]}')
        assert ops._container_watch.windows == {window_messages.window(ws): [WEB]}
        handle('{"type": "containers", "open": false}')
        assert ops._container_watch.windows == {}
        await ops.stop_containers()

    asyncio.run(go())


def test_a_listing_is_searched_narrowed_sorted_and_grouped(tmp_path, docker):
    c = client(tmp_path)
    page = ok(c.get("/api/containers/containers", params={"show": "running"}))
    assert [x["name"] for x in page["items"]] == ["jig", "web"]
    assert page["counts"] == {"all": 3, "running": 2, "paused": 0, "stopped": 1}
    found = ok(c.get("/api/containers/containers", params={"q": "postgres"}))
    assert [x["name"] for x in found["items"]] == ["db"] and found["total"] == 1
    by_state = ok(c.get("/api/containers/containers", params={"sort": "state", "desc": True}))
    assert [x["name"] for x in by_state["items"]] == ["jig", "web", "db"]
    grouped = ok(c.get("/api/containers/containers", params={"group": True}))
    assert grouped["stacks"] == {"site": {"containers": 3, "running": 2}}
    images = ok(c.get("/api/containers/images", params={"show": "dangling"}))
    assert images["total"] == 1 and images["items"][0]["tags"] == []
    assert images["counts"] == {"all": 3, "used": 2, "unused": 1, "dangling": 1}


def test_hundreds_are_listed_a_page_at_a_time_and_stay_quick(tmp_path, docker):
    for i in range(600):
        cid = f"{i:064x}"
        project = f"stack{i % 20}" if i % 3 else ""
        state = "running" if i % 2 else "exited"
        docker.containers[cid] = container(cid, f"svc-{i:03}", "nginx:latest", "x", state, project)
    c = client(tmp_path)
    started = time.perf_counter()
    first = ok(
        c.get("/api/containers/containers", params={"limit": 100, "group": True, "sort": "name"})
    )
    took = time.perf_counter() - started
    assert first["total"] == 603 and len(first["items"]) == 100
    # Grouped: the projects in order, those in none last.
    assert first["items"][0]["project"] == "site"
    later = ok(
        c.get("/api/containers/containers", params={"offset": 500, "limit": 200, "group": True})
    )
    assert len(later["items"]) == 103 and all(not x["project"] for x in later["items"])
    searched = ok(c.get("/api/containers/containers", params={"q": "svc-12", "limit": 500}))
    names = {x["name"] for x in searched["items"]}
    assert {"svc-012", "svc-120", "svc-129"} <= names and searched["total"] < 50
    assert took < 1.0, took
