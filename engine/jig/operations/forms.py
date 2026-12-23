"""What visitors send through sites' Forms (docs/library/sites/forms.md#forms), taken from the inbox
the public server leaves it in (`sites/forms.py`), each a record in its site's submissions table,
then the Form submitted triggers that match it fired. Taken as the engine starts, what came
while it was stopped first, then every couple of seconds while it runs.

A site's table keeps `forms.MOST_KEPT` at most: one that's full is marked so in its inbox, which
the public server reads to take no more, and the owner is told in the log and the tray; what's
waiting stays until there's room, looked for every `FULL_LOOK` seconds
(docs/architecture/safeguards/automated-attacks.md#forms)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import time
from pathlib import Path
from typing import Any

from .. import automations, database, sites
from ..sites import forms
from .base import Cause, Invalid, NotFound, OperationsBase, Unavailable

# How often the inbox is looked in, in seconds.
FORM_TICK = 2.0
# How often a site marked full is looked at again for room.
FULL_LOOK = 30.0


def _visitor(s: sites.Site) -> Cause:
    """Who made a submission's record: a visitor to the site."""
    return {"kind": "visitor", "site": {"key": s.key, "name": s.name}}


class FormOps(OperationsBase):
    # When a site marked full was last looked at for room (`look_for_room`).
    _room_looked = -FULL_LOOK

    async def watch_forms(self) -> None:
        """Take what visitors sent for as long as the engine runs: while the database can't be
        reached, what's waiting stays for next time; anything else is logged, and next time
        too."""
        while True:
            try:
                await self.take_submissions()
            except (database.DatabaseError, Unavailable, NotFound):  # gone a moment
                pass
            except Exception as e:
                self.log.error(f"Couldn't take what visitors sent: {e}", source="jig")
            with contextlib.suppress(database.DatabaseError, Unavailable, NotFound, OSError):
                await self.look_for_room()
            await asyncio.sleep(FORM_TICK)

    async def _submissions_kept(self, s: sites.Site) -> int:
        """How many records the site's submissions table has."""
        if not s.submissions:
            return 0
        _, count = await self.database.list(s.submissions, limit=1)
        return count

    async def _submissions_full(self, s: sites.Site, full: bool) -> None:
        """Mark the site's submissions full or not, telling the owner as it changes."""
        if not await asyncio.to_thread(forms.mark_full, self.paths.forms, s.id, full):
            return
        if not full:
            self.log.info(f"“{s.name}” takes visitors' forms again", source="jig")
            return
        said = (
            f"“{s.name}” keeps {forms.MOST_KEPT:,} submissions, as many as it can: its forms take "
            "no more until some are deleted from its submissions table"
        )
        self.log.warning(said, source="jig", site={"key": s.key, "name": s.name})
        with contextlib.suppress(Exception):  # the log has it, whatever the tray does
            await self.notify(f"“{s.name}”'s forms are full", said, icon="lucide:inbox")

    async def look_for_room(self) -> None:
        """Every site marked full whose table has room again, unmarked, now and then."""
        now = time.monotonic()
        if now - self._room_looked < FULL_LOOK:
            return
        self._room_looked = now
        for sid in await asyncio.to_thread(forms.marked_full, self.paths.forms):
            s = self.sites.get(sid)
            if s is None:
                await asyncio.to_thread(forms.mark_full, self.paths.forms, sid, False)
            elif await self._submissions_kept(s) < forms.MOST_KEPT - forms.ROOM:
                # Room for what could be waiting, not one deletion's: else the notice and the
                # tray's would come again with each one.
                await self._submissions_full(s, False)

    async def take_submissions(self) -> list[str]:
        """Every submission waiting made a record and its triggers fired, then removed from the
        inbox; the records made. One for a site that's gone is removed; one that can't be read
        is logged and removed."""
        made: list[str] = []
        waiting = await asyncio.to_thread(forms.waiting, self.paths.forms)
        kept: dict[str, int] = {}
        full: set[str] = set()  # the sites found full in this pass, told of once
        for sid, path in waiting:
            s = self.sites.get(sid)
            if sid in full:
                continue  # waits in the inbox for room
            if s is not None:
                if sid not in kept:
                    kept[sid] = await self._submissions_kept(s)
                if kept[sid] >= forms.MOST_KEPT:
                    full.add(sid)
                    await self._submissions_full(s, True)
                    continue
            got = await asyncio.to_thread(_read, path)
            if s is not None and got is None:
                self.log.error(
                    f"Couldn't read a submission to “{s.name}”: {path.name}", source="jig"
                )
            elif s is not None and got is not None:
                try:
                    made.append(await self._take(s, got))
                    kept[sid] += 1
                    if kept[sid] >= forms.MOST_KEPT:
                        full.add(sid)
                        await self._submissions_full(s, True)
                except ValueError as e:
                    self.log.error(f"Couldn't take a submission to “{s.name}”: {e}", source="jig")
            await asyncio.to_thread(path.unlink, True)
        return made

    async def _take(self, s: sites.Site, got: dict[str, Any]) -> str:
        if not s.submissions:  # a site made before forms were
            changed = await self.update_site(s.key, {"submissions": _free(self, "submissions")})
            s = self._site(changed["key"])
        sent = got.get("fields")
        fields: dict[str, Any] = sent if isinstance(sent, dict) else {}
        data = {
            **fields,
            "form": str(got.get("form") or ""),
            "page": str(got.get("page") or ""),
            "received": str(got.get("received") or ""),
        }
        sub = str(got.get("id") or "")
        if not re.fullmatch(r"v[0-9a-f]{1,40}", sub):
            raise ValueError(f"a submission named {sub!r}")
        rid = f"{s.submissions}:{sub}"
        cause = _visitor(s)
        try:
            rid = (await self.create_record(s.submissions, data, cause=cause, rid=rid))["id"]
        except (database.DatabaseError, Invalid):
            if await self.database.get(rid) is not None:  # taken before JIG stopped
                return rid
            raise
        self.log.info(
            f"A visitor sent “{data['form']}” on {data['page']} in “{s.name}”",
            source="jig",
            site={"key": s.key, "name": s.name},
        )
        event = {
            "record": rid,
            "fields": fields,
            "form": data["form"],
            "page": data["page"],
            "site": s.key,
            "time": data["received"],
        }
        for a, t in self._form_triggers():
            if (not t.sites or s.id in t.sites) and t.match.lower() in data["form"].lower():
                self.automations.fire_safely(a, t, event)
        return rid

    def _form_triggers(self) -> list[tuple[automations.Automation, automations.Trigger]]:
        return [
            (a, t)
            for a in self.automations.items.values()
            if a.enabled
            for t in a.triggers
            if t.kind == "form_submitted"
        ]


def _free(ops: FormOps, base: str) -> str:
    return sites.free_table(base, {s.submissions for s in ops.sites.list()})


def _read(path: Path) -> dict[str, Any] | None:
    try:
        got = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) else None
