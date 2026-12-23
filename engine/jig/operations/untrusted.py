"""Untrusted content asks first (docs/architecture/safeguards/untrusted-content.md): what a run
reads from outside JIG noted for its chat, its root run or its MCP client (`scope_for`), so an
agent's side effects there ask (`ApprovalOps.approve`); files fetched from outside remembered; and
what a chat holds carried into the chats and runs it reaches. Places sent to are
`untrusted_places.py`'s."""

from __future__ import annotations

import inspect
import re
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import agents
from ..context import CALLING, RUNNING
from .base import OperationsBase
from .untrusted_places import PlaceRefused

if TYPE_CHECKING:
    from ..node import NodeSpec

# More events or contacts than this from one node are said as how many.
LISTED = 3


def mcp_client(source: dict[str, Any]) -> str:
    """An MCP client of JIG's own server, as its reads and places are kept: its token's id, or
    the name it gave without one."""
    return str(source.get("token") or source.get("client") or "")


class UntrustedOps(OperationsBase):
    async def run_noted(self, node: Any, spec: NodeSpec, kwargs: dict[str, Any]) -> Any:
        """A node run, from the executor: inside a model's tool call, what it would read outside
        the files folder, or a secret, asked about first
        (docs/ai/tools/asking-before-reading.md); then, in any run, what it read from outside
        noted, whether it succeeded or failed, unless the user refused a place it would send to."""
        if CALLING.get() is not None:
            await self.ask_to_reach(node, spec, kwargs, node.ctx)
        running = RUNNING.set(node.ctx)
        try:
            result = node.run(**kwargs)
            if inspect.isawaitable(result):
                result = await result
        except PlaceRefused:
            raise
        except Exception:
            self.note_outside(spec, kwargs, None, node.ctx)
            raise
        finally:
            RUNNING.reset(running)
        self.note_outside(spec, kwargs, result if isinstance(result, dict) else None, node.ctx)
        return result

    # ── Where reads are kept (#how-long-it-counts) ───────────────────────────

    def scope_for(self, run_id: str | None) -> str:
        """Where a run's reads are kept and its Allow for This Chat holds: the chat it's a turn
        of (or a run it started is in), else the MCP client whose call it is, else its root
        run, so a run another starts shares what that one read."""
        chat, root_id, root = None, run_id, {}
        for r in self.runs.ancestry(run_id) if self.runs else []:
            src = r.source or {}
            if chat is None and src.get("kind") == "chat":
                chat = src.get("id")
            root_id, root = r.id, src
        if chat:
            return f"chat:{chat}"
        if root.get("kind") == "mcp":
            return f"mcp:{mcp_client(root)}"
        return f"run:{root_id}"

    def carry_reads(self, source: str, target: str) -> None:
        """What one scope has read, now read in another too: a run's in the chat it writes to,
        a chat's in the run that reads it."""
        if source != target:
            self.untrusted.add_read(target, self.untrusted.read(source)[0])

    # ── What was read (#what-counts-as-outside) ──────────────────────────────

    def note_outside(
        self, spec: NodeSpec, kwargs: dict[str, Any], outputs: dict[str, Any] | None, ctx: Any
    ) -> None:
        """After a node runs (`outputs` None when it failed): what it read from outside, as the
        node says (`Node.outside`: a web page, a search, mail, or what's checked here) and, for a
        node without side effects, the files it was given outside the files folder or fetched
        from outside into it."""
        said: Callable[..., list[dict[str, str]]] | None = getattr(spec.cls, "outside", None)
        found = list(said(kwargs, outputs)) if callable(said) else []
        if not spec.side_effects:
            base = ctx.path("")
            named = agents.paths_named(spec, kwargs, base)
            outside = set(agents.outside_files(spec, kwargs, base)) if named else set()
            for p in named:
                if str(p) in outside:
                    found.append({"kind": "file", "path": str(p)})
                elif got := self.untrusted.fetched(p):
                    found.append({"kind": "file", "path": str(p), **got})
        if found:
            self.note_read(found, ctx)

    def note_read(self, found: list[dict[str, str]], ctx: Any) -> None:
        """Note what a node read from outside for its chat, root run or MCP client."""
        if found := self._checked(found):
            self.untrusted.add_read(self.scope_for(ctx.run.get("id")), found)

    def note_run_read(self, run_id: str, found: list[dict[str, str]]) -> None:
        """A run that starts with something from outside in it (a trigger's), noted where its
        reads are kept."""
        self.untrusted.add_read(self.scope_for(run_id), found)

    def written(self, key: str, cause: dict[str, Any] | None) -> None:
        """A thing whose runs act on what it holds (`automation:<id>`) made or changed: by a run
        that had read from outside, its runs start with those reads; by the user, it's theirs
        again (untrusted-content.md#how-long-it-counts)."""
        if cause is not None and cause.get("kind") == "run":
            if read := self.untrusted.read(self.scope_for(cause.get("run")))[0]:
                self.untrusted.make(key, read)
        else:
            self.untrusted.make(key, [])

    def came_from_outside(self, path: str | Path, origin: dict[str, str]) -> None:
        """A file JIG fetched from outside into the files folder (Download File's, an attachment
        saved), so reading it later counts as reading from outside: `{"url"}` or `{"from",
        "subject"}`."""
        self.untrusted.fetch(path, origin)

    # ── What a node said is checked (#what-counts-as-outside) ────────────────

    def _checked(self, found: list[dict[str, str]]) -> list[dict[str, str]]:
        """What a node said it read, with what it asked to be checked (`"check"`) worked out: a
        chat's own reads carried; a table's records counted when visitors fill it; an event, a
        contact or a task when it came from a server. Many events or contacts are said as how
        many."""
        out: list[dict[str, str]] = []
        events: list[dict[str, str]] = []
        contacts: list[dict[str, str]] = []
        for f in found:
            check = f.get("check")
            if not check:
                out.append(f)
            elif check == "chat":
                out += self.untrusted.read(f"chat:{f.get('chat', '')}")[0]
            elif check == "activity":
                out += self._activity_read(f)
            elif check == "made":
                for key in filter(None, f.get("keys", "").split(",")):
                    out += self.untrusted.made(key)
            elif check in ("table", "query"):
                out += self._submissions_read(f)
            elif check == "event" and self._event_outside(f):
                events.append({"kind": "event", "title": f.get("title", "")})
            elif check == "contact" and self._book_synced(f.get("book", "")):
                contacts.append({"kind": "contact", "name": f.get("name", "")})
            elif check == "task" and self._list_synced(f.get("list", "")):
                out.append({"kind": "task", "title": f.get("title", "")})
        for some, kind in ((events, "events"), (contacts, "contacts")):
            out += some if len(some) <= LISTED else [{"kind": kind, "count": str(len(some))}]
        return out

    def _activity_read(self, f: dict[str, str]) -> list[dict[str, str]]:
        """What the runs and chats activity records name had read: a chat's kept reads, a kept
        run's chat's or root run's; a run no longer kept, or a record of a run naming none,
        counts as activity read from outside, since its inputs and outputs may be anyone's."""
        out: list[dict[str, str]] = []
        for chat in filter(None, f.get("chats", "").split(",")):
            out += self.untrusted.read(f"chat:{chat}")[0]
        kept = self.runs.runs if self.runs else {}
        forgotten = bool(f.get("loose"))
        for run in filter(None, f.get("runs", "").split(",")):
            if run in kept:
                out += self.untrusted.read(self.scope_for(run))[0]
            else:
                forgotten = True
        if forgotten:
            out.append({"kind": "activity"})
        return out

    def _submissions_read(self, f: dict[str, str]) -> list[dict[str, str]]:
        """A table, or the tables a query names, that a site's forms fill: their records are
        visitors' words."""
        out = []
        for s in self.sites.list():
            table = s.submissions
            if not table:
                continue
            named = (
                f.get("table") == table
                if f.get("check") == "table"
                else bool(re.search(rf"(?<![\w`]){re.escape(table)}(?![\w`])", f.get("query", "")))
            )
            if named:
                out.append({"kind": "submissions", "site": s.name})
        return out

    def _event_outside(self, f: dict[str, str]) -> bool:
        """An event from a subscribed calendar, or an invitation: an account's calendar's event
        whose organizer isn't one of the user's accounts ("?" when it isn't known, as Find
        Anything's results don't say)."""
        c = self.calendars.items.get(f.get("calendar", ""))
        if c is None:
            return False
        if c.kind == "subscribed":
            return True
        if c.kind != "account":
            return False
        organizer = f.get("organizer", "").strip().lower()
        if organizer == "?":
            return True
        mine = {a.email.strip().lower() for a in self.accounts.items if a.email}
        return bool(organizer) and organizer not in mine

    def _book_synced(self, book: str) -> bool:
        b = self.address_books.items.get(book)
        return b is not None and b.kind == "account"

    def _list_synced(self, list_id: str) -> bool:
        lst = self.tasks.lists.get(list_id)
        return lst is not None and lst.sync is not None
