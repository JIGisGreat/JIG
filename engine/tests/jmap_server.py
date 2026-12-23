"""A small JMAP server for mail's tests (docs/communication/mail/servers-and-syncing.md#jmap),
answering through `http.TRANSPORT` at `https://jmap.example.com`: the session at `/.well-known/jmap`
(a redirect), mailboxes with roles, Emails with keywords in one or more mailboxes, Email/get, query
(in a mailbox, text), set, import and changes (`cannotCalculateChanges` before `oldest`),
Mailbox/set, Identity/get and EmailSubmission/set with its onSuccess updates, blobs up and down, and
an event source that says what's queued in `pushes` and ends. It takes `me@example.com` with the
password `pw`, or `token` as a bearer token when `bearer` is set (Fastmail's API tokens)."""

from __future__ import annotations

import json
from email import message_from_bytes, policy
from email.utils import getaddresses, parsedate_to_datetime
from typing import Any

import httpx2 as httpx

URL = "https://jmap.example.com"
ACCOUNT = "u1"


def _people(value: str) -> list[dict[str, str]] | None:
    found = [{"name": n or None, "email": a} for n, a in getaddresses([value]) if a]
    return found or None


def _ids(value: str) -> list[str] | None:
    return [x.strip("<>") for x in value.split()] or None


class JmapServer:
    def __init__(self, bearer: bool = False, push: bool = True):
        self.bearer, self.push = bearer, push
        self.state = 1
        self.oldest = 0
        self.log: list[tuple[int, str]] = []  # (state, Email id) as each changed
        self.mailboxes: dict[str, dict[str, Any]] = {}
        self.emails: dict[str, dict[str, Any]] = {}
        self.blobs: dict[str, bytes] = {}
        self.next = 0
        self.sent: list[dict[str, Any]] = []
        self.refuse: set[str] = set()
        self.pushes: list[dict[str, str]] = []
        self.said: list[str] = []
        for name, role in (("Inbox", "inbox"), ("Drafts", "drafts"), ("Sent", "sent")):
            self.make(name, role)
        self.make("Trash", "trash")
        self.make("All Mail", "all")

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def _id(self, prefix: str) -> str:
        self.next += 1
        return f"{prefix}{self.next}"

    def _changed(self, id: str) -> None:
        self.state += 1
        self.log.append((self.state, id))

    # ── What tests change ──────────────────────────────────────────────────

    def make(self, name: str, role: str | None = None, parent: str | None = None) -> str:
        id = self._id("mb")
        self.mailboxes[id] = {"id": id, "name": name, "parentId": parent, "role": role}
        return id

    def box(self, name: str) -> str:
        return next(m["id"] for m in self.mailboxes.values() if m["name"] == name)

    def add(self, mailbox: str, raw: bytes, keywords: tuple[str, ...] = (), at: str = "") -> str:
        blob = self._id("b")
        self.blobs[blob] = raw
        id = self._id("e")
        m = message_from_bytes(raw, policy=policy.default)
        received = at or str(m.get("Date") or "")
        when = parsedate_to_datetime(received).isoformat() if received else "2026-11-09T00:00:00Z"
        self.emails[id] = {
            "id": id,
            "blobId": blob,
            "mailboxIds": {self.box(mailbox) if mailbox in self.names() else mailbox: True},
            "keywords": dict.fromkeys(keywords, True),
            "receivedAt": when,
            "raw": raw,
        }
        self._changed(id)
        return id

    def names(self) -> set[str]:
        return {m["name"] for m in self.mailboxes.values()}

    def patch(self, id: str, changes: dict[str, Any]) -> None:
        e = self.emails[id]
        for path, value in changes.items():
            key, _, sub = path.partition("/")
            if sub:
                if value is None:
                    e[key].pop(sub, None)
                else:
                    e[key][sub] = value
            else:
                e[key] = dict(value)
        self._changed(id)

    def destroy(self, id: str) -> None:
        del self.emails[id]
        self._changed(id)

    def in_box(self, name: str) -> list[dict[str, Any]]:
        b = self.box(name)
        return [e for e in self.emails.values() if b in e["mailboxIds"]]

    # ── Answering ───────────────────────────────────────────────────────────

    def handle(self, r: httpx.Request) -> httpx.Response:
        if r.url.host != "jmap.example.com":
            return httpx.Response(404)
        path = r.url.path
        self.said.append(f"{r.method} {path}")
        if path == "/.well-known/jmap":
            return httpx.Response(307, headers={"location": f"{URL}/jmap/session"})
        if not self._signed_in(r.headers.get("authorization", "")):
            return httpx.Response(401)
        if path == "/jmap/session":
            return httpx.Response(200, json=self.session())
        if path == "/jmap/api":
            return httpx.Response(200, json=self.api(json.loads(r.content)))
        if path.startswith("/jmap/upload/"):
            blob = self._id("b")
            self.blobs[blob] = r.content
            return httpx.Response(201, json={"blobId": blob, "size": len(r.content)})
        if path.startswith("/jmap/download/"):
            blob = path.split("/")[4]
            if blob not in self.blobs:
                return httpx.Response(404)
            return httpx.Response(200, content=self.blobs[blob])
        if path == "/jmap/events":
            said = [{"@type": "StateChange", "changed": {ACCOUNT: p}} for p in self.pushes]
            body = "".join(f"event: state\ndata: {json.dumps(x)}\n\n" for x in said)
            self.pushes = []
            return httpx.Response(
                200, content=body.encode(), headers={"content-type": "text/event-stream"}
            )
        return httpx.Response(404)

    def _signed_in(self, given: str) -> bool:
        if self.bearer:
            return given == "Bearer token"
        return given == "Basic bWVAZXhhbXBsZS5jb206cHc="  # me@example.com:pw

    def session(self) -> dict[str, Any]:
        caps = {
            "urn:ietf:params:jmap:core": {},
            "urn:ietf:params:jmap:mail": {},
            "urn:ietf:params:jmap:submission": {},
        }
        return {
            "capabilities": caps,
            "accounts": {ACCOUNT: {"name": "me@example.com", "isPersonal": True}},
            "primaryAccounts": {"urn:ietf:params:jmap:mail": ACCOUNT},
            "username": "me@example.com",
            "apiUrl": f"{URL}/jmap/api",
            "downloadUrl": f"{URL}/jmap/download/{{accountId}}/{{blobId}}/{{name}}?type={{type}}",
            "uploadUrl": f"{URL}/jmap/upload/{{accountId}}/",
            "eventSourceUrl": (
                f"{URL}/jmap/events?types={{types}}&closeafter={{closeafter}}&ping={{ping}}"
                if self.push
                else None
            ),
            "state": "s1",
        }

    def api(self, body: dict[str, Any]) -> dict[str, Any]:
        out = []
        for name, args, tag in body["methodCalls"]:
            self.said.append(name)
            try:
                got = getattr(self, name.replace("/", "_"))(args)
                out.append([name, got, tag])
            except LookupError as e:
                out.append(["error", {"type": str(e.args[0])}, tag])
        return {"methodResponses": out, "sessionState": "s1"}

    # ── Methods ─────────────────────────────────────────────────────────────

    def Mailbox_get(self, args: dict[str, Any]) -> dict[str, Any]:
        return {"state": "m", "list": list(self.mailboxes.values()), "notFound": []}

    def Mailbox_set(self, args: dict[str, Any]) -> dict[str, Any]:
        created = {}
        for key, m in (args.get("create") or {}).items():
            created[key] = {"id": self.make(m["name"], None, m.get("parentId"))}
        for id, changes in (args.get("update") or {}).items():
            self.mailboxes[id].update(changes)
        for id in args.get("destroy") or []:
            del self.mailboxes[id]
            for e in [e for e in self.emails.values() if id in e["mailboxIds"]]:
                self.destroy(e["id"])
        return {"created": created, "updated": {}, "destroyed": args.get("destroy") or []}

    def _email(self, e: dict[str, Any], properties: list[str]) -> dict[str, Any]:
        m = message_from_bytes(e["raw"], policy=policy.default)
        h = lambda k: str(m.get(k) or "")  # noqa: E731
        files = [
            {"name": p.get_filename(), "type": p.get_content_type(), "size": len(p.get_content()),
             "disposition": p.get_content_disposition()}
            for p in m.iter_attachments()
        ]  # fmt: skip
        whole = {
            **{k: v for k, v in e.items() if k != "raw"},
            "size": len(e["raw"]),
            "messageId": _ids(h("Message-ID")),
            "inReplyTo": _ids(h("In-Reply-To")),
            "references": _ids(h("References")),
            "from": _people(h("From")),
            "to": _people(h("To")),
            "cc": _people(h("Cc")),
            "replyTo": _people(h("Reply-To")),
            "subject": h("Subject"),
            "sentAt": parsedate_to_datetime(h("Date")).isoformat() if h("Date") else None,
            "attachments": files,
        }
        return {k: whole.get(k) for k in properties}

    def Email_get(self, args: dict[str, Any]) -> dict[str, Any]:
        ids = args.get("ids")
        ids = list(self.emails) if ids is None else ids
        props = args.get("properties") or ["id"]
        found = [self._email(self.emails[i], props) for i in ids if i in self.emails]
        return {
            "state": str(self.state),
            "list": found,
            "notFound": [i for i in ids if i not in self.emails],
        }

    def Email_query(self, args: dict[str, Any]) -> dict[str, Any]:
        f = args.get("filter") or {}
        found = list(self.emails.values())
        if "inMailbox" in f:
            found = [e for e in found if f["inMailbox"] in e["mailboxIds"]]
        if "text" in f:
            found = [e for e in found if f["text"].lower().encode() in e["raw"].lower()]
        found.sort(key=lambda e: e["receivedAt"], reverse=True)
        at, limit = args.get("position", 0), args.get("limit", 1000)
        return {"ids": [e["id"] for e in found[at : at + limit]], "position": at, "queryState": "q"}

    def Email_set(self, args: dict[str, Any]) -> dict[str, Any]:
        updated, not_updated = {}, {}
        for id, changes in (args.get("update") or {}).items():
            if id not in self.emails:
                not_updated[id] = {"type": "notFound"}
                continue
            self.patch(id, changes)
            updated[id] = None
        gone = [i for i in args.get("destroy") or [] if i in self.emails]
        for id in gone:
            self.destroy(id)
        return {"updated": updated, "notUpdated": not_updated, "destroyed": gone}

    def Email_import(self, args: dict[str, Any]) -> dict[str, Any]:
        created = {}
        for key, imp in args["emails"].items():
            raw = self.blobs[imp["blobId"]]
            box = next(iter(imp["mailboxIds"]))
            id = self.add(
                box, raw, tuple(imp.get("keywords") or {}), at="Mon, 09 Nov 2026 12:00:00 +0000"
            )
            created[key] = {"id": id, "blobId": self.emails[id]["blobId"]}
        return {"created": created, "notCreated": {}}

    def Email_changes(self, args: dict[str, Any]) -> dict[str, Any]:
        since = int(args["sinceState"])
        if since < self.oldest:
            raise LookupError("cannotCalculateChanges")
        ids = list(dict.fromkeys(i for s, i in self.log if s > since))
        return {
            "oldState": str(since),
            "newState": str(self.state),
            "hasMoreChanges": False,
            "created": [],
            "updated": [i for i in ids if i in self.emails],
            "destroyed": [i for i in ids if i not in self.emails],
        }

    def Identity_get(self, args: dict[str, Any]) -> dict[str, Any]:
        return {"list": [{"id": "i1", "name": "Me", "email": "me@example.com"}], "state": "i"}

    def EmailSubmission_set(self, args: dict[str, Any]) -> dict[str, Any]:
        created, not_created = {}, {}
        for key, sub in (args.get("create") or {}).items():
            rcpt = [x["email"] for x in sub["envelope"]["rcptTo"]]
            bad = [x for x in rcpt if x in self.refuse]
            if bad:
                not_created[key] = {"type": "invalidRecipients", "invalidRecipients": bad}
                continue
            e = self.emails[sub["emailId"]]
            raw = b"".join(
                line for line in e["raw"].splitlines(keepends=True) if not line.startswith(b"Bcc:")
            )
            self.sent.append({"from": sub["envelope"]["mailFrom"]["email"], "to": rcpt, "raw": raw})
            created[key] = {"id": self._id("s")}
            for target, changes in (args.get("onSuccessUpdateEmail") or {}).items():
                if target == f"#{key}":
                    self.patch(sub["emailId"], changes)
            if f"#{key}" in (args.get("onSuccessDestroyEmail") or []):
                self.destroy(sub["emailId"])
        return {"created": created, "notCreated": not_created}
