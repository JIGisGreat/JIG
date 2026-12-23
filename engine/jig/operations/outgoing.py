"""Limits on what goes out (docs/architecture/safeguards/what-goes-out.md): a node's web requests
paced per site and checked against robots.txt (`going_out`, which `web.py` asks for), a run that
looks like an attack paused to ask (`_limit_met`), mail counted per account per hour, and paid
services' use counted per day (`Budget`).

The limits are read here and never changed here: only Preferences changes them
(`api/limits.py`), so no node, agent or automation can."""

from __future__ import annotations

import asyncio
import math
import urllib.robotparser
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING, Any
from urllib.parse import urljoin, urlsplit, urlunsplit

from .. import agents, pacing, web
from .. import limits as limits_module
from ..context import HELD
from ..limits import Limits, LimitStore
from ..outgoing import Budget, Counts
from ..trips import REFUSALS, Met, Watch
from .base import Failed, OperationsBase, by_run_or_agent

if TYPE_CHECKING:
    from ..context import NodeContext

# What a limit met says, for the security log and the run's log: by one run, or by every run
# together over the last hour.
SAID = {
    "refusals": "{host} refused {count} requests",
    "hosts": "it reached {count} sites",
    "failures": "{count} connections failed within a minute",
}
SAID_HOUR = {
    "refusals": "{host} refused {count} requests in the last hour",
    "hosts": "runs reached {count} sites in the last hour",
    "failures": "{count} connections failed within a minute",
}


@dataclass
class Going:
    """A request on its way: told how it was answered, or that it failed to connect. Counted in
    flight by its run's and the hour's counts until it's told, or ends without an answer."""

    ops: OutgoingOps | None = None
    watches: tuple[Watch, ...] = ()
    host: str = ""
    site: pacing.Site | None = None
    flying: bool = False

    def answered(self, status: int, retry: str | None = None) -> None:
        if self.ops is None:
            return
        if self.site is not None:
            self.ops.pacer.answered(self.site, status, retry)
        if status in REFUSALS:
            now = self.ops.counts.clock()
            for w in self.watches:
                w.refuse(self.host, now)
        self.land()

    def failed(self) -> None:
        if self.ops is None:
            return
        now = self.ops.counts.clock()
        for w in self.watches:
            w.fail(now)
        self.land()

    def land(self) -> None:
        if self.flying:
            self.flying = False
            for w in self.watches:
                w.landed(self.host)


class OutgoingOps(OperationsBase):
    # What the limits keep, made when first used: Preferences' limits, every site's pace and
    # robots.txt, and what runs, mail and paid services used. Tests set their own pacer.
    @cached_property
    def limit_store(self) -> LimitStore:
        return LimitStore(self.paths.limits)

    @cached_property
    def pacer(self) -> pacing.Pacer:
        return pacing.Pacer()

    @cached_property
    def robots(self) -> pacing.Robots:
        return pacing.Robots()

    @cached_property
    def counts(self) -> Counts:
        return Counts(self.paths.outgoing)

    def limits(self) -> Limits:
        """The limits as Preferences last set them (`limits.json`), never past their ceilings."""
        return self.limit_store.get()

    # ── Web requests (#pacing, #a-run-that-looks-like-an-attack) ─────────────

    @asynccontextmanager
    async def going_out(
        self, url: str, ctx: NodeContext, robots: bool = False
    ) -> AsyncIterator[Going]:
        """A node's request to `url`: refused once its run was stopped at a limit; asked about
        first when its run, or every run together over the last hour, would meet one; held while
        the requests in flight could take a count to its limit; checked against the site's
        robots.txt with `robots` (Read Page, Download File, an agent's reads); then given its turn
        at the site. This machine and the local network are held only to the connections open at
        once: they aren't paced, nor their robots.txt read."""
        host = pacing.site_of(urlsplit(url).hostname or "")
        limits = self.limits()
        watch, hour = self._watch(ctx), self.counts.hour
        while True:
            if watch.stopped:
                raise web.WebError(
                    "The run was stopped at a limit on what goes out: {why}", why=watch.stopped
                )
            now = self.counts.clock()
            met = watch.met(host, limits, now)
            if met is not None:
                await self._limit_met(met, watch, watch, host, ctx)
                continue
            met = hour.met(host, limits, now)
            if met is not None:
                await self._limit_met(met, hour, watch, host, ctx)
                continue
            waiting = next((w for w in (watch, hour) if w.full(host, limits, now)), None)
            if waiting is None:
                break
            await waiting.one_lands()
        going = Going(self, (watch, hour), host, flying=True)
        now = self.counts.clock()
        for w in going.watches:
            w.reach(host, now)
            w.sent(host)
        try:
            if pacing.local(host):
                site = await self.pacer.turn(host, math.inf, limits.connections)
            else:
                delay = await self._robots(url, host, limits) if robots and limits.robots else 0.0
                try:
                    site = await self.pacer.turn(host, limits.rate, limits.connections, delay)
                except pacing.TooLong as e:
                    raise web.WebError(
                        "{host} asked JIG to wait {seconds} s before more requests",
                        host=host,
                        seconds=f"{e.wait:.0f}",
                    ) from e
                going.site = site
            try:
                yield going
            finally:
                self.pacer.done(site)
        finally:
            going.land()  # ended without an answer: no longer in flight

    def _watch(self, ctx: NodeContext) -> Watch:
        """The counts of the run a request is from, by the run that started it all (its `root`,
        fixed when each run is made, so it holds however long ago that run was). A context
        without a run (a node run on its own) counts by itself."""
        run = ctx.run
        root = run.get("root") or run.get("id")
        if root:
            return self.counts.watch(root, self._running_roots)
        env = ctx._env
        if env.watch is None:
            env.watch = Watch()
        return env.watch

    def _running_roots(self) -> set[str]:
        """The roots of the runs not finished yet, whose counts are never forgotten."""
        if self.runs is None:
            return set()
        return {r.root for r in self.runs.runs.values() if not r.finished}

    async def _robots(self, url: str, host: str, limits: Limits) -> float:
        """Refuse an address the site's robots.txt asks robots not to read, and give its
        Crawl-delay. Read once an hour per site, paced as any request, one read at a time
        however many requests wait for it; one that can't be reached says nothing, for a few
        minutes."""
        parts = urlsplit(url)
        origin = urlunsplit((parts.scheme, parts.netloc.rpartition("@")[2].lower(), "", "", ""))
        parser = self.robots.get(origin)
        if parser is None:
            reading = self.robots.reading.get(origin)
            if reading is None:
                reading = asyncio.ensure_future(self._read_robots(origin, host, limits))
                self.robots.reading[origin] = reading
                reading.add_done_callback(lambda _: self.robots.reading.pop(origin, None))
            # Shielded: one request stopped doesn't stop the read the others wait for.
            parser = await asyncio.shield(reading)
        if parser is None:
            return 0.0
        if not pacing.allows(parser, url):
            raise web.WebError(
                "{shown} asks robots not to read this address (its robots.txt)",
                shown=web.shown(url),
            )
        return pacing.crawl_delay(parser)

    async def _read_robots(
        self, origin: str, host: str, limits: Limits
    ) -> urllib.robotparser.RobotFileParser | None:
        try:
            site = await self.pacer.turn(host, limits.rate, limits.connections)
        except pacing.TooLong:
            return None  # the request itself says how long the site asked for
        try:
            got = await self._robots_file(origin)
        except web.WebError:
            return self.robots.failed(origin)
        finally:
            self.pacer.done(site)
        return self.robots.keep(origin, got.status, got.text[: 500 * 1024])

    async def _robots_file(self, origin: str) -> web.Answer:
        """A site's robots.txt, requested as the request it precedes is, each hop and connection
        checked (`guarded`). A redirect is followed only within the site, so a robots.txt can't
        lead JIG to another address."""
        url = origin + "/robots.txt"
        host = pacing.site_of(urlsplit(origin).hostname or "")
        for _ in range(5):
            got = await web.request(
                "GET", url, timeout=15.0, follow_redirects=False, fail_on_error=False,
                paced=False, guarded=True,
            )  # fmt: skip
            to = got.headers.get("location")
            if got.status not in (301, 302, 303, 307, 308) or not to:
                return got
            url = urljoin(url, to)
            if pacing.site_of(urlsplit(url).hostname or "") != host:
                raise web.WebError("{shown} redirects to another site", shown=web.shown(origin))
        raise web.WebError("{shown} redirects too many times", shown=web.shown(origin))

    async def _limit_met(
        self, met: Met, over: Watch, watch: Watch, host: str, ctx: NodeContext
    ) -> None:
        """A run that would meet a limit, its own (`over` is its `watch`) or the hour's, is
        paused and the user asked, once for all the requests waiting on that count: Go On lets
        them past it until twice as many, Stop, or nobody answering, stops this run's every
        request after, and for the hour's, every request that meets it until its count is back
        under the limit. Both are in the security log."""
        if held := over.held.get(met.key):
            watch.stopped = held
            raise web.WebError("The run was stopped at a limit on what goes out: {why}", why=held)
        if over.asking is not None:
            # Aside, as the run asking is: it may be another run, which needs a slot back.
            asked = asyncio.shield(over.asking)
            run_id = ctx.run.get("id")
            answer = await (self.runs.step_aside(run_id, asked, "approval") if self.runs else asked)
            if isinstance(answer, str):
                raise web.WebError(
                    "The run was stopped at a limit on what goes out: {why}", why=answer
                )
            return  # gone on, or the question failed: the request looks again, and asks
        said = (SAID_HOUR if met.within else SAID)[met.kind].format(count=met.count, host=met.host)
        where = self._run_name(ctx)
        self.security.note(
            "limit_met", f"A run of {where} was paused: {said}", "warning", run=ctx.run.get("id")
        )
        asking: asyncio.Future[bool | str | None] = asyncio.get_running_loop().create_future()
        over.asking = asking
        try:
            label = ctx.label or "a web request"
            tool = agents.Tool(key="limit:web", kind="limit", ref="", label=label)
            answer, _ = await self.ask(tool, {}, ctx, ctx.nested_id(), limit=met.info())
            gone_on = answer == "once"
            if gone_on:
                # One question answers both counts: the other goes on from where it is.
                over.go_on(met)
                other = self.counts.hour if over is watch else watch
                other.go_on_with(host, met.kind, self.counts.clock())
            else:
                watch.stopped = said
                if over is not watch:
                    over.held[met.key] = said
            verb = "Went on" if gone_on else "Stopped"
            nobody = " (nobody answered)" if answer == "timeout" else ""
            self.security.note(
                "limit_answered",
                f"{verb} at a limit on what goes out: a run of {where}, {said}{nobody}",
                run=ctx.run.get("id"),
            )
            asking.set_result(True if gone_on else said)
        except BaseException:
            # Not answered (this request was stopped, or asking failed): the others waiting
            # look again, and one of them asks.
            if not asking.done():
                asking.set_result(None)
            raise
        finally:
            over.asking = None
        if not gone_on:
            raise web.WebError("The run was stopped at a limit on what goes out: {why}", why=said)

    def _run_name(self, ctx: NodeContext) -> str:
        workflow = ctx.run.get("workflow") or {}
        return f"“{workflow.get('name') or workflow.get('id') or 'a workflow'}”"

    # ── Mail per account per hour (#mail) ────────────────────────────────────

    def mail_going_out(self, account: Any, recipients: int, cause: dict[str, Any] | None) -> None:
        """Before a run's or a token's message goes: refused when the account's mail from them
        would reach more recipients in the last hour than the limit, and counted otherwise,
        sent or not, so failing sends can't flood either. Only a signed-in browser's sends, the
        user's own, aren't counted."""
        if not (by_run_or_agent(cause) or HELD.get() is not None):
            return
        most = self.limits().mail
        sent = self.counts.mailed(account.id)
        if sent + recipients > most:
            raise Failed(
                "“{name}” has sent to {sent} recipients from runs in the last hour, and this "
                "would pass its limit of {most}: try again later, or raise it in Preferences › "
                "Account › Limits",
                name=account.name,
                sent=str(sent),
                most=str(most),
            )
        self.counts.mail(account.id, recipients)

    # ── Paid services' use per day (#spending) ────────────────────────────────

    def budget(self, what: str) -> Budget:
        """What a paid service counts its use against: a service's tokens, by its kind and
        host (`tokens:<kind>:<host>`), or paid searches (`searches`)."""
        limit = (lambda: self.limits().searches) if what == "searches" else self._tokens
        return Budget(what, self.counts, limit)

    def _tokens(self) -> int:
        return self.limits().tokens

    def used_today(self) -> dict[str, Any]:
        """For Preferences: today's use and each account's mail in the last hour, with `names`
        for what's counted: a service's connections by name (its host when none is now), and a
        mail account's name."""
        today = self.counts.today()
        settings = self.settings()
        names: dict[str, str] = {}
        for c in self.connections.items:
            if c.kind == "jig":
                continue
            host = pacing.site_of(urlsplit(c.address(settings)).hostname or "")
            key = f"tokens:{c.kind}:{host}"
            names[key] = f"{names[key]}, {c.name}" if key in names else c.name
        for key in today["used"]:
            if key.startswith("tokens:") and key not in names:
                names[key] = key.rpartition(":")[2]
        for id in today["mail"]:
            found = next((a for a in self.accounts.items if a.id == id), None)
            names[id] = found.name if found is not None else id
        return {
            **today,
            "names": {k: v for k, v in names.items() if k in today["used"] or k in today["mail"]},
        }


def set_limits(ops: OutgoingOps, limits: Limits) -> dict[str, Any]:
    """Save the limits Preferences set, in the security log with what changed. Deliberately not
    a method of `Operations`: only Preferences calls this, through its endpoint, from a
    signed-in browser after the password and a code when it raises any, so no node, agent,
    automation or token can (docs/architecture/operations/how-it-works.md#the-exceptions). The
    values are checked against their ceilings before they come here (`limits.checked`)."""
    old = ops.limits()
    changes = limits_module.changed(old, limits)
    if not changes:
        return limits_module.described(old)
    ops.limit_store.set(limits)
    up = limits_module.raised(old, limits)
    words = ", ".join(f"{n} {_shown(a)} → {_shown(b)}" for n, (a, b) in changes.items())
    said = f"{'Raised' if up else 'Lowered'} the limits on what goes out: {words}"
    ops._done(said, None)
    ops.security.note("limits_changed", said, "warning" if up else "info")
    ops._changed("limits")
    return limits_module.described(limits)


def _shown(value: Any) -> str:
    if isinstance(value, bool):
        return "on" if value else "off"
    return f"{value:g}" if isinstance(value, float) else str(value)
