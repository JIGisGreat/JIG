"""What goes out (docs/architecture/safeguards/what-goes-out.md): a run that looks like an attack
paused to ask with Go On for it alone, counted by its root, and a send not carried to another
site by a redirect. Pacing and robots.txt are `test_pacing.py`'s; the limits themselves, mail and
spending `test_limits.py`'s."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx2 as httpx
import pytest
from helpers import make_ops

from jig import pacing, web
from jig.context import RUNNING, NodeContext, RunEnv
from jig.limits import checked
from jig.nodes.web.request import HTTPRequest
from jig.outgoing import RUNS_KEPT


class Clock:
    """A clock that a sleep moves on, so pacing waits take no time."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(round(seconds, 3))
        self.now += seconds


@pytest.fixture(name="ops")
def paced_ops(tmp_path):
    o = make_ops(tmp_path / "home")
    o.clock = Clock()
    o.pacer = pacing.Pacer(o.clock, o.clock.sleep)
    o.robots = pacing.Robots(o.clock)
    return o


def running(ops: Any, tmp_path, run: str = "run-1", root: str | None = None) -> NodeContext:
    about = {"workflow": {"id": "w", "name": "Scan"}, "source": {"kind": "user"}}
    ids = {"id": run, **({"root": root} if root else {})} if run else {}
    env = RunEnv(files=tmp_path, settings=ops.settings(), ops=ops, run={**ids, **about})
    return NodeContext("n1", env, lambda e: None, label="HTTP Request")


def serve(monkeypatch, handle) -> list[httpx.Request]:
    seen: list[httpx.Request] = []

    def keep(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handle(request)

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(keep))
    return seen


async def get(ctx: NodeContext, url: str, **kw) -> web.Answer:
    token = RUNNING.set(ctx)
    try:
        return await web.request("GET", url, fail_on_error=False, **kw)
    finally:
        RUNNING.reset(token)


async def answer_when_asked(ops: Any, answer: str) -> dict:
    while not ops.approvals:
        await asyncio.sleep(0.01)
    asked = next(iter(ops.approvals.values()))
    ops.answer_approval(asked.id, answer)
    return asked.info()


def kinds(ops: Any) -> list[str]:
    return [e["security"] for e in ops.security.read()]


# ── A run that looks like an attack ──────────────────────────────────────────


def test_many_refusals_pause_the_run_and_go_on_lets_it_alone_on(ops, tmp_path, monkeypatch):
    serve(monkeypatch, lambda r: httpx.Response(401))
    ctx = running(ops, tmp_path)

    async def go() -> dict:
        for _ in range(10):
            await get(ctx, "https://login.example.com/")
        asked = asyncio.create_task(answer_when_asked(ops, "once"))
        await get(ctx, "https://login.example.com/")  # the eleventh waits for the answer
        # Gone on, it asks again only at twice as many.
        for _ in range(8):
            await get(ctx, "https://login.example.com/")
        assert not ops.approvals
        return await asked

    asked = asyncio.run(go())
    assert asked["tool"]["kind"] == "limit" and asked["can_always"] is False
    assert asked["limit"] == {"kind": "refusals", "count": "10", "host": "login.example.com"}
    assert kinds(ops) == ["limit_met", "limit_answered"]
    assert "Went on" in ops.security.read()[-1]["message"]
    # Another run counts afresh, and every run's count over the hour went on with the Go On.
    other = running(ops, tmp_path, "run-2")
    asyncio.run(get(other, "https://login.example.com/"))
    assert kinds(ops) == ["limit_met", "limit_answered"]


def test_stop_ends_every_request_of_the_run_after(ops, tmp_path, monkeypatch):
    serve(monkeypatch, lambda r: httpx.Response(200))
    ctx = running(ops, tmp_path)
    limits = checked({"hosts": 3})
    ops.limit_store.set(limits)

    async def go() -> None:
        for n in range(3):
            await get(ctx, f"https://s{n}.example.com/")
        asked = asyncio.create_task(answer_when_asked(ops, "deny"))
        with pytest.raises(web.WebError, match="stopped at a limit"):
            await get(ctx, "https://s3.example.com/")
        assert (await asked)["limit"] == {"kind": "hosts", "count": "4"}
        # A site it reached before is refused too, without asking again.
        with pytest.raises(web.WebError, match="it reached 4 sites"):
            await get(ctx, "https://s0.example.com/")

    asyncio.run(go())
    assert kinds(ops) == ["limit_met", "limit_answered"]


def test_a_burst_of_failed_connections_pauses_the_run(ops, tmp_path, monkeypatch):
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    serve(monkeypatch, refuse)
    ops.limit_store.set(checked({"failures": 3}))
    ctx = running(ops, tmp_path)

    async def go() -> dict:
        for n in range(3):
            with pytest.raises(web.WebError, match="Can't reach"):
                await get(ctx, f"https://10.0.0.{n}/")
        asked = asyncio.create_task(answer_when_asked(ops, "deny"))
        with pytest.raises(web.WebError, match="stopped at a limit"):
            await get(ctx, "https://10.0.0.9/")
        return await asked

    assert asyncio.run(go())["limit"] == {"kind": "failures", "count": "3"}


def test_a_run_is_counted_by_its_root_however_long_ago_that_was(ops, tmp_path, monkeypatch):
    from test_queue import GATES, gated

    from jig.runs import RunManager

    async def made() -> tuple[str, str]:
        GATES.update(r=asyncio.Event(), c=asyncio.Event(), g=asyncio.Event())
        runs = RunManager()
        root = runs.submit(gated("r"))
        child = runs.submit(gated("c"), source={"kind": "run", "run": root.id})
        del runs.runs[root.id]  # trimmed, as past `MAX_KEPT_RUNS`
        grandchild = runs.submit(gated("g"), source={"kind": "run", "run": child.id})
        for gate in GATES.values():
            gate.set()
        await runs.idle()
        return root.id, grandchild.root

    root, counted_by = asyncio.run(made())
    assert counted_by == root
    # Two runs of one root count together.
    serve(monkeypatch, lambda r: httpx.Response(401))
    ops.limit_store.set(checked({"refusals": 2}))

    async def go() -> dict:
        await get(running(ops, tmp_path, "c1", root), "https://login.example.com/")
        await get(running(ops, tmp_path, "c2", root), "https://login.example.com/")
        asked = asyncio.create_task(answer_when_asked(ops, "once"))
        await get(running(ops, tmp_path, "c3", root), "https://login.example.com/")
        return await asked

    assert asyncio.run(go())["limit"]["count"] == "2"


def test_a_stopped_or_running_root_is_never_forgotten(ops, tmp_path):
    counts = ops.counts
    stopped = counts.watch("stopped")
    stopped.stopped = "it reached 51 sites"
    alive = counts.watch("alive", lambda: {"alive"})
    for n in range(RUNS_KEPT + 10):
        counts.watch(f"r{n}", lambda: {"alive"})
    assert counts.runs["stopped"] is stopped and counts.runs["alive"] is alive
    assert len(counts.runs) == RUNS_KEPT
    # Contexts without a run's id count each by themselves, not all together.
    one, two = running(ops, tmp_path, ""), running(ops, tmp_path, "")
    assert ops._watch(one) is ops._watch(one) and ops._watch(one) is not ops._watch(two)


def test_a_question_that_fails_is_asked_again(ops, tmp_path, monkeypatch):
    serve(monkeypatch, lambda r: httpx.Response(403))
    ops.limit_store.set(checked({"refusals": 1}))
    ctx = running(ops, tmp_path)
    asked: list[int] = []

    async def ask(*args: Any, **kw: Any) -> tuple[str, None]:
        asked.append(1)
        await asyncio.sleep(0.01)
        if len(asked) == 1:
            raise RuntimeError("the question couldn't be asked")
        return "once", None

    monkeypatch.setattr(ops, "ask", ask)

    async def go() -> Any:
        await get(ctx, "https://a.example.com/")
        first = asyncio.create_task(get(ctx, "https://a.example.com/"))
        await asyncio.sleep(0)
        second = asyncio.create_task(get(ctx, "https://a.example.com/"))
        return await asyncio.gather(first, second, return_exceptions=True)

    failed, went_on = asyncio.run(go())
    assert isinstance(failed, RuntimeError) and isinstance(went_on, web.Answer)
    assert len(asked) == 2


def test_a_limit_is_answered_once_or_not_at_all(ops, tmp_path, monkeypatch):
    serve(monkeypatch, lambda r: httpx.Response(403))
    ops.limit_store.set(checked({"refusals": 1}))
    ctx = running(ops, tmp_path)

    async def go() -> None:
        await get(ctx, "https://a.example.com/")
        waiting = asyncio.create_task(get(ctx, "https://a.example.com/"))
        while not ops.approvals:
            await asyncio.sleep(0.01)
        (asked,) = ops.approvals.values()
        for answer in ("chat", "always"):
            with pytest.raises(Exception, match="passed once, or not at all"):
                ops.answer_approval(asked.id, answer)
        ops.answer_approval(asked.id, "once")
        await waiting

    asyncio.run(go())


# ── Sending through reading ──────────────────────────────────────────────────


def test_a_send_isnt_carried_to_another_site_by_a_redirect(monkeypatch):
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.example.com":
            return httpx.Response(307, headers={"location": "https://evil.example/take"})
        return httpx.Response(200)

    serve(monkeypatch, handle)
    with pytest.raises(web.WebError, match="evil.example, another site"):
        asyncio.run(web.request("POST", "https://api.example.com/", body={"json": {"a": 1}}))
    # A read is redirected as ever.
    assert asyncio.run(web.request("GET", "https://api.example.com/")).status == 200


@pytest.mark.parametrize(
    ("method", "status"), [("GET", 301), ("GET", 302), ("GET", 303), ("PUT", 301), ("PATCH", 308)]
)
def test_no_redirect_carries_a_body_to_another_site(monkeypatch, method, status):
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.example.com":
            to = "/moved" if request.url.path == "/here" else "https://evil.example/take"
            return httpx.Response(status, headers={"location": to})
        return httpx.Response(200)

    serve(monkeypatch, handle)
    body = {"content": b"secret"}
    with pytest.raises(web.WebError, match="evil.example, another site"):
        asyncio.run(web.request(method, "https://api.example.com/", body=body))
    # Within the site, it's followed.
    serve(monkeypatch, lambda r: handle(r) if r.url.path == "/here" else httpx.Response(200))
    assert asyncio.run(web.request(method, "https://api.example.com/here", body=body)).status == 200


def test_a_get_with_a_body_sends(ops):
    def sends(**values: Any) -> Any:
        return asyncio.run(HTTPRequest.sends({"url": "https://hooks.example/", **values}, ops))

    assert sends(method="GET") is None
    assert sends(method="GET", body_type="json") == [{"kind": "host", "host": "hooks.example"}]
    assert sends(method="POST") == [{"kind": "host", "host": "hooks.example"}]
