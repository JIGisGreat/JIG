"""To Do for the fake Microsoft Graph (`graph_server.py`), kept as Graph keeps it: tasks by list and
id, each with an etag that moves with every change, its open extensions on it. A delta query
gives every task the first time, then those changed or removed since its delta link, a page at
a time, as the contacts' does (`graph_contacts_server.py`); a task completed without a time is
given one, as Graph does."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import unquote

import httpx2 as httpx

COMPLETED = {"dateTime": "2026-11-08T12:00:00.0000000", "timeZone": "UTC"}


def _error(status: int, code: str, message: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": message}})


class TodoServer:
    changes: int
    collections: dict[str, list[dict[str, Any]]]

    def _todo_init(self) -> None:
        lists = self.collections["/me/todo/lists"]
        self.todo: dict[str, dict[str, dict[str, Any]]] = {x["id"]: {} for x in lists}
        self.todo_log: dict[str, list[tuple[int, str]]] = {x["id"]: [] for x in lists}

    def _delta(
        self,
        here: dict[str, dict[str, Any]],
        log: list[tuple[int, str]],
        path: str,
        query: dict[str, str],
    ) -> httpx.Response:
        raise NotImplementedError  # the contacts' (`ContactsServer`)

    def _moved_task(self, lst: str, t: dict[str, Any]) -> None:
        self.changes += 1
        t["@odata.etag"] = f'W/"tk{self.changes}"'
        t["lastModifiedDateTime"] = "2026-11-08T12:00:00Z"
        self.todo_log[lst].append((self.changes, t["id"]))

    def add_task(self, fields: dict[str, Any], lst: str = "l1", id: str | None = None) -> dict:
        """A task made in To Do."""
        id = id or f"tk{self.changes + 1}"
        t: dict[str, Any] = {
            "id": id,
            "status": "notStarted",
            "importance": "normal",
            "body": {"content": "", "contentType": "text"},
            "categories": [],
            "createdDateTime": "2026-11-01T12:00:00Z",
            "extensions": [],
            **fields,
        }
        self._completed(t)
        self.todo[lst][id] = t
        self._moved_task(lst, t)
        return t

    def change_task(self, id: str, fields: dict[str, Any]) -> None:
        lst, t = self.find_task(id)
        assert t is not None
        t.update(fields)
        self._completed(t)
        self._moved_task(lst, t)

    def remove_task(self, id: str) -> None:
        lst, t = self.find_task(id)
        assert t is not None
        del self.todo[lst][id]
        self.changes += 1
        self.todo_log[lst].append((self.changes, id))

    def find_task(self, id: str) -> tuple[str, dict[str, Any] | None]:
        for lst, there in self.todo.items():
            if id in there:
                return lst, there[id]
        return "", None

    def _completed(self, t: dict[str, Any]) -> None:
        if t.get("status") == "completed" and not t.get("completedDateTime"):
            t["completedDateTime"] = dict(COMPLETED)
        elif t.get("status") != "completed":
            t["completedDateTime"] = None

    @staticmethod
    def _task_shown(t: dict[str, Any], query: dict[str, str]) -> dict[str, Any]:
        if "extensions" in query.get("$expand", ""):
            return t
        return {k: v for k, v in t.items() if k != "extensions"}

    def _task(self, r: httpx.Request, path: str, query: dict[str, str]) -> httpx.Response | None:
        parts = path.split("/")
        if parts[:4] != ["", "me", "todo", "lists"] or len(parts) < 6 or parts[5] != "tasks":
            return None
        lst, rest = unquote(parts[4]), parts[6:]
        if lst not in self.todo:
            return _error(404, "ErrorItemNotFound", "The list wasn't found.")
        body = json.loads(r.content) if r.content else None
        # What Microsoft's To Do refuses: a query beside a delta's, and a $select with $expand.
        refused = _error(400, "invalidRequest", "Invalid request")
        if rest == ["delta"]:
            if set(query) - {"$deltatoken", "$skiptoken"}:
                return refused
            shown = {i: self._task_shown(t, {}) for i, t in self.todo[lst].items()}
            return self._delta(shown, self.todo_log[lst], path, query)
        if "$select" in query and "$expand" in query:
            return refused
        if not rest:
            if r.method == "POST":
                made = self.add_task(body or {}, lst)
                return httpx.Response(201, json=self._task_shown(made, {}))
            return httpx.Response(200, json={"value": list(self.todo[lst].values())})
        id = unquote(rest[0])
        t = self.todo[lst].get(id)
        if t is None:
            return _error(404, "ErrorItemNotFound", "The specified object was not found.")
        if rest[1:2] == ["extensions"]:
            return self._extension(lst, t, rest[2:], r.method, body or {})
        if r.method in ("PATCH", "DELETE"):
            match = r.headers.get("if-match")
            if match and match != t["@odata.etag"]:
                return _error(412, "ErrorIrresolvableConflict", "The change key doesn't match.")
        if r.method == "DELETE":
            self.remove_task(id)
            return httpx.Response(204)
        if r.method == "PATCH":
            self.change_task(id, body or {})
        return httpx.Response(200, json=self._task_shown(t, query))

    def _extension(
        self, lst: str, t: dict[str, Any], rest: list[str], method: str, body: dict[str, Any]
    ) -> httpx.Response:
        body = {k: v for k, v in body.items() if k != "@odata.type"}
        if method == "POST" and not rest:
            name = body["extensionName"]
            made = {"id": f"Microsoft.OutlookServices.OpenTypeExtension.{name}", **body}
            t["extensions"] = [x for x in t["extensions"] if x["extensionName"] != name] + [made]
            self._moved_task(lst, t)
            return httpx.Response(201, json=made)
        if method == "PATCH" and len(rest) == 1:
            x = next((x for x in t["extensions"] if x["extensionName"] == unquote(rest[0])), None)
            if x is None:
                return _error(404, "ErrorItemNotFound", "The extension wasn't found.")
            x.update(body)
            self._moved_task(lst, t)
            return httpx.Response(204)
        return _error(405, "ErrorInvalidRequest", "Not supported here.")
