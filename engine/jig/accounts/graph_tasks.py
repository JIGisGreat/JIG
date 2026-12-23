"""Microsoft To Do's lists through Microsoft Graph (docs/communication/accounts.md#microsoft-graph):
found as an account's calendars of tasks (`task_lists`), and synced through `GraphTasks`, the
adapter the task lists' loop asks as it asks CalDAV (`syncing.py`).

A task is named by its Graph id and versioned by its etag. What changed is found by a delta
query (`graph_delta.py`), each list keeping its delta link as a CalDAV one keeps its sync token;
To Do takes no query beside a delta, so each task changed is then read with JIG's extension
expanded on it, twenty to a request. A change is sent as a PATCH of the fields that
differ from the server's copy, read first, then JIG's extension written when what it keeps
changed; one whose etag moved since JIG read it is a `Conflict`, and the PATCH carries the etag
in `If-Match` besides. To Do's own steps (checklist items) are left as they are: a subtask in
JIG is a task of its own in To Do, its parent kept in the extension."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx2 as httpx

from ..calendar.ical import EventError
from . import graph, graph_delta, graph_todo
from .caldav import Changes
from .dav import Auth, Collection

LISTS = graph.TODO_LISTS
# The list Outlook's flagged messages show in, which takes no task made elsewhere.
FLAGGED = "flaggedEmails"
WHERE = "To Do"
READ_ONLY = "To Do allows this list only to be read"


def list_url(id: str) -> str:
    return f"{graph.BASE}/me/todo/lists/{quote(id, safe='')}"


def _tasks(url: str) -> str:
    """Where a list's tasks are on Graph, from its address in JIG."""
    if not url.startswith(f"{graph.BASE}/me/todo/lists/"):
        raise graph.GraphError("{url} isn't a To Do list's address", url=url)
    return url.removeprefix(graph.BASE) + "/tasks"


def _task(url: str, id: str) -> str:
    return f"{_tasks(url)}/{quote(id, safe='')}"


def _etag(x: dict[str, Any]) -> str:
    return str(x.get("@odata.etag") or "")


async def task_lists(auth: Auth) -> list[Collection]:
    """The account's To Do lists, as calendars of tasks; flagged email's can only be read."""
    async with graph.client(auth) as c:
        found = await graph.pages(c, LISTS)
    return [
        Collection(
            url=list_url(str(x["id"])),
            name=str(x.get("displayName") or ""),
            writable=x.get("wellknownListName") != FLAGGED,
            components=("VTODO",),
        )
        for x in found
        if x.get("id")
    ]


@dataclass(frozen=True)
class GraphTasks:
    """An account's To Do lists, answering the sync loop as CalDAV does."""

    auth: Auth

    def new_href(self, url: str, uid: str) -> str:
        return ""  # Graph names a task once it's made

    async def changes(self, url: str, token: str | None) -> Changes:
        start = f"{_tasks(url)}/delta"
        return await graph_delta.changes(self.auth, start, token, {}, _etag)

    async def fetch(self, url: str, hrefs: list[str]) -> dict[str, tuple[str | None, str]]:
        async with graph.client(self.auth) as c:
            got = await graph.batch(c, {h: f"{_task(url, h)}?{graph_todo.READ}" for h in hrefs})
        found = {h: b for h, (s, b) in got.items() if s == 200 and isinstance(b, dict)}
        out: dict[str, tuple[str | None, str]] = {}
        for h, x in found.items():
            try:
                out[h] = (_etag(x), graph_todo.to_ical(x))
            except (ValueError, KeyError, TypeError):
                continue  # one JIG can't read stays out, as a CalDAV server's would be
        return out

    async def put(self, url: str, href: str, text: str, etag: str | None) -> tuple[str, str | None]:
        try:
            out = graph_todo.from_ical(text)
        except (EventError, ValueError) as e:
            raise graph.GraphError("This task can't be sent to To Do: {error}", error=e) from e
        async with graph.client(self.auth) as c:
            if not href:
                return await self._make(c, url, out)
            task = _task(url, href)
            now = await graph.current(c, f"{task}?{graph_todo.READ}", _etag, etag, WHERE)
            was = graph_todo.from_ical(graph_todo.to_ical(now))
            diff = {k: v for k, v in out.fields.items() if was.fields.get(k) != v}
            if diff:
                await graph.write(c, "PATCH", task, diff, _etag(now), WHERE, READ_ONLY)
            has = graph_todo.extension_of(now) is not None
            if out.kept != was.kept or not has:
                await self._keep(c, task, out.kept, has)
            after = await graph.get(c, f"{task}?$select=id")
        return href, _etag(after) or None

    async def _make(
        self, c: httpx.AsyncClient, url: str, out: graph_todo.Outgoing
    ) -> tuple[str, str | None]:
        """A new task posted, then JIG's extension put on it."""
        made = await graph.write(c, "POST", _tasks(url), out.fields, "", WHERE, READ_ONLY)
        href = str(made.get("id") or "")
        if not href:
            raise graph.GraphError("Microsoft Graph made the task without an id")
        with graph.finishing(href, _etag(made) or None):
            await self._keep(c, _task(url, href), out.kept, False)
            after = await graph.get(c, f"{_task(url, href)}?$select=id")
        return href, _etag(after) or None

    async def _keep(self, c: httpx.AsyncClient, path: str, kept: dict[str, str], has: bool) -> None:
        """JIG's extension on a task, made or changed."""
        body: dict[str, Any] = {"@odata.type": graph_todo.OPEN_TYPE, **kept}
        if has:
            res = await graph.request(c, "PATCH", f"{path}/extensions/{graph_todo.EXTENSION}", body)
        else:
            body["extensionName"] = graph_todo.EXTENSION
            res = await graph.request(c, "POST", f"{path}/extensions", body)
        if not res.is_success:
            raise graph.failed(res, "keep JIG's status and priority")

    async def delete(self, url: str, href: str, etag: str | None) -> None:
        async with graph.client(self.auth) as c:
            await graph.delete(c, _task(url, href), _etag, etag, WHERE, "id")
