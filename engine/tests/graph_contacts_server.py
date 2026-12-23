"""Contacts for the fake Microsoft Graph (`graph_server.py`), kept as Graph keeps them: by folder
(`""` the default contacts, else a folder's id) and id, each with a changeKey that moves with
every change, photos apart. A delta query gives every contact the first time, then those changed
or removed since its delta link (`$deltatoken`, the change counted when it was given), a page at
a time; `forget_delta` makes the next delta link with a token answer 410, as an expired one is."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import unquote

import httpx2 as httpx

BASE = "https://graph.microsoft.com/v1.0"


def _error(status: int, code: str, message: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": message}})


class ContactsServer:
    page: int
    changes: int

    def _contacts_init(self) -> None:
        self.contacts: dict[str, dict[str, dict[str, Any]]] = {"": {}, "f1": {}}
        self.photos: dict[str, tuple[bytes, str]] = {}
        # Each folder's changes, in order: (the change's number, the contact's id).
        self.contact_log: dict[str, list[tuple[int, str]]] = {"": [], "f1": []}
        self.forget_delta = False

    def _moved_contact(self, folder: str, c: dict[str, Any]) -> None:
        self.changes += 1
        c["changeKey"] = f"ck{self.changes}"
        c["@odata.etag"] = f'W/"ck{self.changes}"'
        self.contact_log[folder].append((self.changes, c["id"]))

    def add_contact(self, fields: dict[str, Any], folder: str = "", id: str | None = None) -> dict:
        """A contact made in Outlook."""
        id = id or f"ct{self.changes + 1}"
        c: dict[str, Any] = {"id": id, "parentFolderId": folder or "contacts", **fields}
        self.contacts[folder][id] = c
        self._moved_contact(folder, c)
        return c

    def change_contact(self, id: str, fields: dict[str, Any]) -> None:
        folder, c = self._find_contact(id)
        assert c is not None
        c.update(fields)
        self._moved_contact(folder, c)

    def remove_contact(self, id: str) -> None:
        folder, c = self._find_contact(id)
        assert c is not None
        del self.contacts[folder][id]
        self.photos.pop(id, None)
        self.changes += 1
        self.contact_log[folder].append((self.changes, id))

    def _find_contact(self, id: str) -> tuple[str, dict[str, Any] | None]:
        for folder, there in self.contacts.items():
            if id in there:
                return folder, there[id]
        return "", None

    def _delta(
        self,
        here: dict[str, dict[str, Any]],
        log: list[tuple[int, str]],
        path: str,
        query: dict[str, str],
    ) -> httpx.Response:
        """A delta query over `here`, whose changes are in `log`: To Do's lists' too."""
        if "$deltatoken" in query and self.forget_delta:
            self.forget_delta = False
            return _error(410, "SyncStateNotFound", "The sync state was not found.")
        since, skip = int(query.get("$deltatoken", "0")), 0
        if "$skiptoken" in query:
            since, skip = (int(x) for x in query["$skiptoken"].split("."))
        if since == 0:
            items: list[dict[str, Any]] = list(here.values())
        else:
            ids = list(dict.fromkeys(i for n, i in log if n > since))
            items = [here.get(i) or {"id": i, "@removed": {"reason": "deleted"}} for i in ids]
        body: dict[str, Any] = {"value": items[skip : skip + self.page]}
        if skip + self.page < len(items):
            body["@odata.nextLink"] = f"{BASE}{path}?$skiptoken={since}.{skip + self.page}"
        else:
            body["@odata.deltaLink"] = f"{BASE}{path}?$deltatoken={self.changes}"
        return httpx.Response(200, json=body)

    def _contact(self, r: httpx.Request, path: str, query: dict[str, str]) -> httpx.Response | None:
        parts = path.split("/")
        body = (
            json.loads(r.content)
            if r.content and "json" in r.headers.get("content-type", "")
            else None
        )
        folder: str | None = None
        rest: list[str] = []
        if parts[:3] == ["", "me", "contacts"]:
            folder, rest = "", parts[3:]
        elif parts[:3] == ["", "me", "contactFolders"] and len(parts) >= 5:
            folder, rest = unquote(parts[3]), parts[4:]
            if rest[:1] != ["contacts"] or folder not in self.contacts:
                return None
            rest = rest[1:]
        if folder is None:
            return None
        if rest == ["delta"]:
            return self._delta(self.contacts[folder], self.contact_log[folder], path, query)
        if not rest:
            if r.method == "POST":
                return httpx.Response(201, json=self.add_contact(body or {}, folder))
            return httpx.Response(200, json={"value": list(self.contacts[folder].values())})
        if folder:
            return None  # one contact is asked for at /me/contacts/{id}
        id = unquote(rest[0])
        where, c = self._find_contact(id)
        if c is None:
            return _error(404, "ErrorItemNotFound", "The specified object was not found.")
        if rest[1:] == ["photo"]:
            if id not in self.photos:
                return _error(404, "ErrorItemNotFound", "The photo wasn't found.")
            return httpx.Response(200, json={"id": "240X240", "height": 240, "width": 240})
        if rest[1:] == ["photo", "$value"]:
            if r.method == "PUT":
                self.photos[id] = (r.content, r.headers.get("content-type", ""))
                self._moved_contact(where, c)
                return httpx.Response(200)
            if r.method == "DELETE":
                self.photos.pop(id, None)
                self._moved_contact(where, c)
                return httpx.Response(204)
            if id not in self.photos:
                return _error(404, "ErrorItemNotFound", "The photo wasn't found.")
            data, kind = self.photos[id]
            return httpx.Response(200, content=data, headers={"content-type": kind})
        if r.method in ("PATCH", "DELETE"):
            match = r.headers.get("if-match")
            if match and match != c["@odata.etag"]:
                return _error(412, "ErrorIrresolvableConflict", "The change key doesn't match.")
        if r.method == "DELETE":
            self.remove_contact(id)
            return httpx.Response(204)
        if r.method == "PATCH":
            self.change_contact(id, body or {})
        return httpx.Response(200, json=c)
