"""The Mail received trigger (docs/communication/mail/changing-and-sending.md#the-new-mail-trigger):
automations run for new mail as the sync finds it.

A folder's sync hands its new messages here (`_mail_arrived`): not on its first sync, when
everything is already there, nor ones that arrived over an hour before its last sync (moved in,
not new). Once the sync lets go of the account, each is matched against the enabled automations'
Mail received triggers (`_mail_arrivals`): one that arrived before the trigger was made, or that
the trigger fired for already (by account and Message-ID), doesn't fire. One that arrived before
the engine started was missed, and follows the trigger's `missed`: skipped, recorded in the
automation's runs, or a run for each, oldest first, a hundred at most. Each trigger's start and
what it fired for are kept in `mail-triggers.json`."""

from __future__ import annotations

import asyncio
import contextlib
import time
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from .. import automations
from ..mail import arrivals
from ..storage import read_json, write_json
from .base import Invalid, NotFound, OperationsBase

# How long before a folder's last sync a message may have arrived and still be new, for clocks
# that differ and mail that arrived as the sync ran.
LEEWAY = 3600.0
# How long before a trigger was made, or the engine started, a message may have arrived and still
# be new, for INTERNALDATE's whole seconds and a server's clock a little behind.
CLOCK_LEEWAY = 60.0
# The most missed messages a trigger runs for, the latest.
MOST_MISSED = 100
# How many messages each trigger remembers firing for.
REMEMBERED = 2000


@dataclass
class MailTriggers:
    """When the engine started, the new messages waiting to be matched, and each trigger's
    state: `since`, when it was made, and `fired`, the keys of messages it fired for."""

    started: float = field(default_factory=time.time)
    queue: list[dict[str, Any]] = field(default_factory=list)
    state: dict[str, dict[str, Any]] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class MailTriggerOps(OperationsBase):
    @cached_property
    def mail_triggers(self) -> MailTriggers:
        """Made as the engine starts (`app.py`), so a trigger made after is noticed as it's made."""
        m = MailTriggers(state=read_json(self.paths.mail_triggers).get("triggers") or {})
        self._note_mail_triggers(m)

        def heard(event: dict[str, Any]) -> None:
            if event.get("what") in ("automations", "reset", "*") and event.get("action") != "ran":
                self._note_mail_triggers(m)

        self.listeners.add(heard)
        return m

    def _mail_received(self) -> list[tuple[automations.Automation, automations.Trigger]]:
        return [
            (a, t)
            for a in self.automations.items.values()
            if a.enabled
            for t in a.triggers
            if t.kind == "mail_received"
        ]

    def _note_mail_triggers(self, m: MailTriggers) -> None:
        """A start for each new trigger, and none kept for one that's gone."""
        ids = {
            t.id
            for a in self.automations.items.values()
            for t in a.triggers
            if t.kind == "mail_received"
        }
        now = time.time()
        state = {i: m.state.get(i) or {"since": now, "fired": []} for i in ids}
        if state != m.state:
            m.state = state
            self._save_mail_triggers(m)

    def _save_mail_triggers(self, m: MailTriggers) -> None:
        # A full disk costs telling fired messages apart after a restart, not the runs.
        with contextlib.suppress(OSError):
            write_json(self.paths.mail_triggers, {"triggers": m.state})

    def _mail_arrived(self, rows: list[dict[str, Any]], synced: float | None) -> None:
        """A folder's new messages, from its sync; `synced` is when it was last synced before,
        None for its first."""
        if synced is None or not rows or not self._mail_received():
            return
        for row in rows:
            at = row.get("arrived") or row.get("date") or 0.0
            if at >= synced - LEEWAY:
                self.mail_triggers.queue.append(row)

    async def _mail_arrivals(self) -> None:
        """Fire the triggers the new messages match, once each."""
        m = self.mail_triggers
        async with m.lock:
            rows, m.queue = m.queue, []
            if rows:
                await self._match_mail(m, rows)

    async def _match_mail(self, m: MailTriggers, rows: list[dict[str, Any]]) -> None:
        triggers = self._mail_received()
        accounts = {a.id: a for a in self._mail_accounts()}
        when = lambda r: r.get("arrived") or r.get("date") or 0.0  # noqa: E731
        missed: dict[str, list[dict[str, Any]]] = {}
        seen = {t.id: set(m.state.get(t.id, {}).get("fired") or []) for _, t in triggers}
        paths: dict[tuple[str, str], str | None] = {}  # each account's folder for each trigger
        for row in sorted(rows, key=when):
            a = accounts.get(row["account"])
            if a is None:
                continue
            for auto, t in triggers:
                kept = m.state.setdefault(t.id, {"since": time.time(), "fired": []})
                done = seen[t.id]
                if (a.id, t.id) not in paths:
                    f = self.mail_states.get(a.id).folder(t.folder)
                    paths[(a.id, t.id)] = f.path if f else None
                if when(row) < kept["since"] - CLOCK_LEEWAY or arrivals.key(row) in done:
                    continue
                if not arrivals.matches(t, row, (a.id, a.name), paths[(a.id, t.id)]):
                    continue
                if arrivals.own(row, a.email):
                    continue  # JIG's own mail from this account: answering it would loop
                done.add(arrivals.key(row))
                kept["fired"].append(arrivals.key(row))
                del kept["fired"][:-REMEMBERED]
                if when(row) < m.started - CLOCK_LEEWAY:
                    missed.setdefault(t.id, []).append(row)
                else:
                    await self._fire_mail(auto, t, row)
        for auto, t in triggers:
            late = missed.get(t.id) or []
            if late and t.missed == "run_each":
                for row in late[-MOST_MISSED:]:
                    await self._fire_mail(auto, t, row)
            if late and (t.missed == "skip" or len(late) > MOST_MISSED):
                self._mail_missed(
                    auto, t, len(late) if t.missed == "skip" else len(late) - MOST_MISSED
                )
        self._save_mail_triggers(m)

    async def _fire_mail(
        self, a: automations.Automation, t: automations.Trigger, row: dict[str, Any]
    ) -> None:
        try:
            body = await self.get_message(row["ref"])
            text = body["text"]
            # Mail from a machine (an auto-reply, a list) doesn't start a run (RFC 3834).
            why = arrivals.automatic(body.get("headers") or [])
            if why:
                self.log.info(
                    f"“{a.name}” didn't run for a message: {why}",
                    automation={"id": a.id, "name": a.name},
                )
                return
        except (Invalid, NotFound, OSError):
            text = ""  # its body couldn't be fetched: it runs with what the index has
        self.automations.fire_safely(a, t, arrivals.event_data(row, text))

    def _mail_missed(self, a: automations.Automation, t: automations.Trigger, n: int) -> None:
        what = "a message" if n == 1 else f"{n} messages"
        self.log.info(
            f"Skipped “{a.name}” for {what} that came while JIG wasn't running",
            automation={"id": a.id, "name": a.name},
        )
        self.automations.record(a.id, {"at": time.time(), "status": "missed", "trigger": t.kind})
        self._changed("automations", id=a.id, action="ran")
