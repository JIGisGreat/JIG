"""A run that looks like an attack, counted across runs and with requests in flight
(docs/architecture/safeguards/what-goes-out.md#a-run-that-looks-like-an-attack): guessing split
over many runs pauses as one run's does, Go On and Stop at the hour's count, and requests sent at
once can't pass a limit together (the checks' findings 2 and 3). One run's own counts are
`test_what_goes_out.py`'s."""

from __future__ import annotations

import asyncio

import httpx2 as httpx
import pytest
from test_what_goes_out import (  # noqa: F401 (the `ops` fixture)
    answer_when_asked,
    get,
    kinds,
    paced_ops,
    running,
    serve,
)

from jig import web
from jig.limits import checked
from jig.outgoing import HOUR

LOGIN = "https://login.example.com/"


def test_guessing_split_over_runs_pauses(ops, tmp_path, monkeypatch):
    serve(monkeypatch, lambda r: httpx.Response(401))
    ops.limit_store.set(checked({"refusals": 3}))
    ops.counts.clock = ops.clock

    async def go() -> dict:
        for run in ("r1", "r2"):
            await get(running(ops, tmp_path, run), LOGIN)
        await get(running(ops, tmp_path, "r3"), LOGIN)
        asked = asyncio.create_task(answer_when_asked(ops, "deny"))
        with pytest.raises(web.WebError, match="in the last hour"):
            await get(running(ops, tmp_path, "r4"), LOGIN)
        # Stopped: a later run's request that meets it fails without asking again.
        with pytest.raises(web.WebError, match="in the last hour"):
            await get(running(ops, tmp_path, "r5"), LOGIN)
        return await asked

    asked = asyncio.run(go())
    assert asked["limit"] == {
        "kind": "refusals",
        "count": "3",
        "host": "login.example.com",
        "within": "hour",
    }
    assert kinds(ops) == ["limit_met", "limit_answered"]
    # Another site, and the same once the hour has gone by, go on.
    assert asyncio.run(get(running(ops, tmp_path, "r6"), "https://other.example.com/")).status
    ops.clock.now += HOUR + 1
    assert asyncio.run(get(running(ops, tmp_path, "r7"), LOGIN)).status == 401
    assert not ops.approvals


class Aside:
    """The queue as far as stepping aside: what waited aside, by run."""

    def __init__(self) -> None:
        self.runs: dict = {}
        self.aside: list[str] = []

    def ancestry(self, run_id) -> list:
        return []

    async def step_aside(self, run_id, waiting, what):
        self.aside.append(run_id)
        return await waiting


def test_a_run_waiting_on_another_runs_question_steps_aside(ops, tmp_path, monkeypatch):
    """Runs queued together: one asks at the hour's count, and the next to meet it waits for
    that answer aside, or the run asking couldn't take its slot back to go on."""
    serve(monkeypatch, lambda r: httpx.Response(401))
    ops.limit_store.set(checked({"refusals": 2}))
    ops.counts.clock = ops.clock
    ops.runs = Aside()

    async def go() -> tuple:
        await get(running(ops, tmp_path, "r1"), LOGIN)
        await get(running(ops, tmp_path, "r2"), LOGIN)
        first = asyncio.create_task(get(running(ops, tmp_path, "r3"), LOGIN))
        while not ops.approvals:
            await asyncio.sleep(0.01)
        second = asyncio.create_task(get(running(ops, tmp_path, "r4"), LOGIN))
        await asyncio.sleep(0.01)
        await answer_when_asked(ops, "deny")
        return await asyncio.gather(first, second, return_exceptions=True)

    got = asyncio.run(asyncio.wait_for(go(), 10))
    assert all(isinstance(g, web.WebError) for g in got)
    assert ops.runs.aside == ["r3", "r4"]


def test_go_on_at_the_hours_count_lets_runs_on_to_twice_as_many(ops, tmp_path, monkeypatch):
    serve(monkeypatch, lambda r: httpx.Response(403))
    ops.limit_store.set(checked({"refusals": 2}))
    ops.counts.clock = ops.clock

    async def go() -> None:
        await get(running(ops, tmp_path, "r1"), LOGIN)
        await get(running(ops, tmp_path, "r2"), LOGIN)
        asked = asyncio.create_task(answer_when_asked(ops, "once"))
        await get(running(ops, tmp_path, "r3"), LOGIN)
        await asked
        await get(running(ops, tmp_path, "r4"), LOGIN)  # the fourth: under twice as many
        assert not ops.approvals
        asked = asyncio.create_task(answer_when_asked(ops, "deny"))
        with pytest.raises(web.WebError, match="refused 4 requests in the last hour"):
            await get(running(ops, tmp_path, "r5"), LOGIN)
        await asked

    asyncio.run(go())


def test_sites_reached_count_across_runs(ops, tmp_path, monkeypatch):
    serve(monkeypatch, lambda r: httpx.Response(200))
    ops.limit_store.set(checked({"hosts": 3}))
    ops.counts.clock = ops.clock

    async def go() -> dict:
        for n in range(3):
            await get(running(ops, tmp_path, f"r{n}"), f"https://s{n}.example.com/")
        # A site reached before isn't another.
        await get(running(ops, tmp_path, "again"), "https://s0.example.com/")
        asked = asyncio.create_task(answer_when_asked(ops, "deny"))
        with pytest.raises(web.WebError, match="runs reached 4 sites in the last hour"):
            await get(running(ops, tmp_path, "r9"), "https://s9.example.com/")
        return await asked

    assert asyncio.run(go())["limit"] == {"kind": "hosts", "count": "4", "within": "hour"}


def test_requests_at_once_cant_pass_the_refusals_limit(ops, tmp_path, monkeypatch):
    """Fifteen guesses at a login on this machine sent at once: only as many as the limit
    reach it before the run asks."""
    seen = 0

    async def slow(request: httpx.Request) -> httpx.Response:
        nonlocal seen
        seen += 1
        await asyncio.sleep(0.01)
        return httpx.Response(401)

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(slow))
    ops.limit_store.set(checked({"refusals": 10, "connections": 16}))
    ctx = running(ops, tmp_path)

    async def go() -> list:
        asked = asyncio.create_task(answer_when_asked(ops, "deny"))
        got = await asyncio.gather(
            *(get(ctx, "http://127.0.0.1:9/login") for _ in range(15)), return_exceptions=True
        )
        await asked
        return got

    got = asyncio.run(go())
    assert seen == 10
    assert sum(isinstance(g, web.WebError) for g in got) == 5


def test_this_machine_is_held_to_the_connections_open_at_once(ops, tmp_path, monkeypatch):
    open_now = most = 0

    async def counting(request: httpx.Request) -> httpx.Response:
        nonlocal open_now, most
        open_now += 1
        most = max(most, open_now)
        await asyncio.sleep(0.01)
        open_now -= 1
        return httpx.Response(200)

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(counting))
    ops.limit_store.set(checked({"connections": 3}))
    ctx = running(ops, tmp_path)

    async def go() -> None:
        await asyncio.gather(*(get(ctx, "http://192.168.1.1/") for _ in range(9)))

    asyncio.run(go())
    assert most == 3
    assert ops.clock.slept == []  # held, never paced
