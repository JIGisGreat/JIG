"""Mail over JMAP (RFC 8621, docs/communication/mail/servers-and-syncing.md#jmap), behind the same
model as IMAP's: `JmapMail` answers what operations ask of `session.Session` (folders listed, one
selected, flags stored, messages moved, deleted and appended, text searched, a body fetched, folders
made, renamed and deleted), and adds what JMAP syncs by: the account's Email state, its changes
since, and a mailbox's messages newest first. Mailboxes are folders, their id the folder's path, so
a rename keeps it; an Email's id is its record's `uid`, kept as it moves. An Email in two mailboxes
is a record in each, as a message Gmail labels twice is over IMAP."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from ..accounts.dav import Auth
from ..accounts.jmap import Client, MethodError
from ..messages import msg
from .folders import UNSYNCED, Folder
from .messages import addresses_of, search_text
from .session import Refused, Session

# What a record is made from.
PROPERTIES = [
    "id", "mailboxIds", "keywords", "size", "receivedAt", "messageId", "inReplyTo",
    "references", "from", "to", "cc", "replyTo", "subject", "sentAt", "attachments",
]  # fmt: skip
ROLES = {"inbox", "drafts", "sent", "archive", "junk", "trash", "all", "important"}
# JIG's flags as JMAP's keywords.
KEYWORDS = {"read": "$seen", "flagged": "$flagged", "answered": "$answered", "draft": "$draft"}
# IMAP's flags, as `append` is given them, as keywords.
FLAGGED = {"\\seen": "$seen", "\\draft": "$draft", "\\flagged": "$flagged"}
# Emails asked for at a time, and ids of a mailbox's at a time.
BATCH = 200
PAGE = 1000


def folders_of(mailboxes: list[dict[str, Any]]) -> list[Folder]:
    """Folders from Mailbox/get's mailboxes: each one's path its id, its name its names from the
    top joined by `/`, its role JMAP's; All Mail and Important aren't synced, as over IMAP."""
    by_id = {m["id"]: m for m in mailboxes}
    out = []
    for m in mailboxes:
        names, at, seen = [], m, set()
        while at is not None and at["id"] not in seen:
            seen.add(at["id"])
            names.insert(0, str(at.get("name") or ""))
            at = by_id.get(at.get("parentId") or "")
        role = str(m.get("role") or "").lower() or None
        role = role if role in ROLES else None
        full = "Inbox" if role == "inbox" else "/".join(names)
        out.append(
            Folder(
                path=m["id"],
                full=full,
                name=full.split("/")[-1],
                delimiter="/",
                role=role if role not in UNSYNCED else None,
                special=role,
                synced=role not in UNSYNCED,
            )
        )
    out.sort(key=lambda f: (f.role != "inbox", f.role is None, f.full.lower()))
    return out


def _ids(value: Any) -> list[str]:
    return [f"<{x}>" for x in value or [] if x]


def _people(value: Any) -> list[dict[str, str]]:
    return [{"name": p.get("name") or "", "address": p.get("email") or ""} for p in value or []]


def _when(value: Any) -> float | None:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def flags_of(keywords: dict[str, Any] | None) -> dict[str, Any]:
    """JMAP's keywords as JIG's flags: read, flagged, answered and draft, and the rest."""
    given = {k.lower() for k, on in (keywords or {}).items() if on}
    out: dict[str, Any] = {k: v in given for k, v in KEYWORDS.items()}
    out["keywords"] = sorted(given - set(KEYWORDS.values()) - {"$notjunk"})
    return out


def attachments(parts: Any) -> list[dict[str, Any]]:
    """The parts that are attachments, as a BODYSTRUCTURE's are read: marked as one, or named and
    neither text nor shown inline."""
    out = []
    for p in parts or []:
        how, kind = str(p.get("disposition") or "").lower(), str(p.get("type") or "").lower()
        name = p.get("name") or ""
        if how == "attachment" or (name and how != "inline" and not kind.startswith("text/")):
            out.append({"name": name or "attachment", "type": kind, "size": p.get("size") or 0})
    return out


def record(account: str, folder: str, e: dict[str, Any]) -> dict[str, Any]:
    """A message's record from an Email, in one of its mailboxes."""
    message_id = (_ids(e.get("messageId")) or [""])[0]
    references, reply_to = _ids(e.get("references")), _ids(e.get("inReplyTo"))
    sender, to, cc = _people(e.get("from")), _people(e.get("to")), _people(e.get("cc"))
    subject = str(e.get("subject") or "")
    arrived = _when(e.get("receivedAt"))
    files = attachments(e.get("attachments"))
    return {
        "ref": uuid.uuid4().hex,
        "account": account,
        "folder": folder,
        "uid": e["id"],
        "message_id": message_id,
        "thread": (references[:1] or reply_to[:1] or [message_id])[0],
        "from": sender,
        "to": to,
        "cc": cc,
        "reply_to": _people(e.get("replyTo")),
        "subject": subject,
        "date": _when(e.get("sentAt")) or arrived,
        "arrived": arrived,
        "size": e.get("size") or 0,
        **flags_of(e.get("keywords")),
        "attachments": files,
        "has_attachments": bool(files),
        "search": search_text(sender, to, cc, subject),
        "from_text": search_text(sender),
        "to_text": search_text(to, cc),
        "addresses": addresses_of(sender, to, cc),
        "text": "",
    }


class JmapMail:
    """An account's mail over JMAP, answering as `Session` does over IMAP."""

    def __init__(self, c: Client):
        self.c = c
        self.url = c.url
        self.selected: Folder | None = None

    @classmethod
    async def open(cls, url: str, auth: Auth) -> JmapMail:
        return cls(await Client.open(url, auth))

    async def close(self) -> None:
        await self.c.close()

    @property
    def capabilities(self) -> set[str]:
        return set(self.c.capabilities) | ({"PUSH"} if self.c.pushes else set())

    def _here(self) -> str:
        assert self.selected is not None, "select a folder first"
        return self.selected.path

    async def _set(self, args: dict[str, Any], what: str, **values: str) -> dict[str, Any]:
        """Email/set or Mailbox/set, refused when any of it is: `what`, a message with `{url}`
        and `{said}`, the server's words, and `values`."""
        name = args.pop("name", "Email/set")
        try:
            got = await self.c.call(name, args, what, **values)
        except MethodError as e:
            raise Refused(str(e)) from e
        for key in ("notCreated", "notUpdated", "notDestroyed"):
            for err in (got.get(key) or {}).values():
                said = err.get("description") or err.get("type") or "no"
                raise Refused(what, url=self.url, said=said, **values)
        return got

    # ── Folders ─────────────────────────────────────────────────────────────

    async def folders(self) -> list[Folder]:
        got = await self.c.call(
            "Mailbox/get",
            {"ids": None, "properties": ["id", "name", "parentId", "role"]},
            msg("{url} wouldn't list its folders: {said}"),
        )
        return folders_of(got.get("list") or [])

    async def select(self, f: Folder, uidvalidity: Any = None, modseq: Any = None) -> None:
        self.selected = f

    async def make(self, name: str, parent: Folder | None) -> str:
        """A mailbox made; its id."""
        got = await self._set(
            {
                "name": "Mailbox/set",
                "create": {"new": {"name": name, "parentId": parent.path if parent else None}},
            },
            msg("{url} wouldn't make the folder: {said}"),
        )
        return str(got["created"]["new"]["id"])

    async def rename_to(self, f: Folder, name: str) -> None:
        await self._set(
            {"name": "Mailbox/set", "update": {f.path: {"name": name}}},
            msg("{url} wouldn't rename the folder: {said}"),
        )

    async def delete(self, path: str) -> None:
        await self._set(
            {"name": "Mailbox/set", "destroy": [path], "onDestroyRemoveEmails": True},
            msg("{url} wouldn't delete the folder: {said}"),
        )

    # ── Messages ────────────────────────────────────────────────────────────

    async def state(self) -> str:
        """The account's Email state now, which changes are asked since."""
        got = await self.c.call("Email/get", {"ids": [], "properties": ["id"]})
        return str(got.get("state") or "")

    async def query(self, filter: dict[str, Any]) -> list[str]:
        """The ids of the Emails that match, newest first."""
        out: list[str] = []
        while True:
            got = await self.c.call(
                "Email/query",
                {
                    "filter": filter,
                    "sort": [{"property": "receivedAt", "isAscending": False}],
                    "position": len(out),
                    "limit": PAGE,
                },
                msg("{url} wouldn't search the folder: {said}"),
            )
            ids = [str(x) for x in got.get("ids") or []]
            out += ids
            if len(ids) < PAGE:
                return out

    async def emails(self, ids: list[str], properties: list[str] | None = None) -> list[dict]:
        """Emails by id, with what a record needs; those gone aren't given."""
        out = []
        for i in range(0, len(ids), BATCH):
            got = await self.c.call(
                "Email/get",
                {"ids": ids[i : i + BATCH], "properties": properties or PROPERTIES},
                msg("{url} wouldn't send the messages: {said}"),
            )
            out += got.get("list") or []
        return out

    async def changes(self, since: str) -> tuple[list[str], list[str], str]:
        """What changed since `since`: the ids made or changed, those destroyed, and the state
        now. MethodError `cannotCalculateChanges` when it's too long ago."""
        changed: list[str] = []
        gone: list[str] = []
        while True:
            got = await self.c.call("Email/changes", {"sinceState": since, "maxChanges": PAGE})
            changed += [*(got.get("created") or []), *(got.get("updated") or [])]
            gone += got.get("destroyed") or []
            since = str(got.get("newState") or since)
            if not got.get("hasMoreChanges"):
                return list(dict.fromkeys(changed)), gone, since

    async def search_text(self, words: str) -> list[str]:
        return await self.query({"inMailbox": self._here(), "text": words})

    async def body(self, uid: Any) -> bytes | None:
        got = await self.emails([str(uid)], ["id", "blobId"])
        if not got:
            return None
        return await self.c.download(str(got[0]["blobId"]))

    # ── Changes ─────────────────────────────────────────────────────────────

    async def store(self, uids: list[Any], field: str, on: bool) -> None:
        patch = {f"keywords/{KEYWORDS[field]}": True if on else None}
        await self._set(
            {"update": {str(u): patch for u in uids}},
            msg("{url} wouldn't change the messages' flags: {said}"),
        )

    async def move(self, uids: list[Any], to: Folder) -> dict[Any, Any]:
        """Moved from the folder selected; each keeps its id."""
        patch = {f"mailboxIds/{self._here()}": None, f"mailboxIds/{to.path}": True}
        await self._set(
            {"update": {str(u): patch for u in uids}},
            msg("{url} wouldn't move them to “{folder}”: {said}"),
            folder=to.full,
        )
        return {u: u for u in uids}

    async def expunge(self, uids: list[Any]) -> None:
        """Gone from the folder selected: destroyed when it's their only one."""
        here = self._here()
        found = await self.emails([str(u) for u in uids], ["id", "mailboxIds"])
        only = [e["id"] for e in found if set(e.get("mailboxIds") or {}) <= {here}]
        rest = {e["id"]: {f"mailboxIds/{here}": None} for e in found if e["id"] not in only}
        await self._set(
            {"destroy": only, "update": rest}, msg("{url} wouldn't delete the messages: {said}")
        )

    async def append(self, f: Folder, raw: bytes, flags: str) -> str:
        """A message put in a folder with its flags, as IMAP's `(\\Seen)`; its id."""
        keywords = {
            FLAGGED[x.lower()]: True for x in flags.strip("()").split() if x.lower() in FLAGGED
        }
        blob = await self.c.upload(raw)
        got = await self._set(
            {
                "name": "Email/import",
                "emails": {
                    "m": {"blobId": blob, "mailboxIds": {f.path: True}, "keywords": keywords}
                },
            },
            msg("{url} wouldn't keep it in “{folder}”: {said}"),
            folder=f.full,
        )
        return str(got["created"]["m"]["id"])

    # ── Sending ─────────────────────────────────────────────────────────────

    async def send(
        self, raw: bytes, sender: str, to: list[str], kept: Folder, sent: Folder | None
    ) -> list[str]:
        """Sent with EmailSubmission from the identity with the sender's address (else the
        first): kept in `kept` (Drafts) until it's gone, then moved to Sent, or destroyed with
        none; the server takes Bcc out of what it sends. Returns the recipients it refused while
        taking the others; Refused when it took none."""
        got = await self.c.call(
            "Identity/get", {"ids": None}, msg("{url} wouldn't say who you send as: {said}")
        )
        identities = got.get("list") or []
        if not identities:
            raise Refused("{url} has no identity to send as", url=self.url)
        identity = next(
            (i for i in identities if str(i.get("email", "")).lower() == sender.lower()),
            identities[0],
        )
        made = await self.append(kept, raw, "(\\Seen \\Draft)")
        then: dict[str, Any] = (
            {"onSuccessUpdateEmail": {"#s": {
                f"mailboxIds/{kept.path}": None, f"mailboxIds/{sent.path}": True,
                "keywords/$draft": None,
            }}}
            if sent is not None and sent.path != kept.path
            else {"onSuccessUpdateEmail": {"#s": {"keywords/$draft": None}}}
            if sent is not None
            else {"onSuccessDestroyEmail": ["#s"]}
        )  # fmt: skip
        refused: list[str] = []
        while True:
            rest = [x for x in to if x not in refused]
            if not rest:
                await self._set(
                    {"destroy": [made]}, msg("{url} wouldn't drop what it couldn't send: {said}")
                )
                raise Refused(
                    "{url} refused the recipients: {refused}",
                    url=self.url,
                    refused=", ".join(refused),
                )
            submission = {
                "identityId": identity["id"],
                "emailId": made,
                "envelope": {
                    "mailFrom": {"email": sender},
                    "rcptTo": [{"email": x} for x in rest],
                },
            }
            got = await self.c.call(
                "EmailSubmission/set",
                {"create": {"s": submission}, **then},
                msg("{url} wouldn't send it: {said}"),
            )
            err = (got.get("notCreated") or {}).get("s")
            if err is None:
                return refused
            bad = [x for x in err.get("invalidRecipients") or [] if x in rest]
            if err.get("type") == "invalidRecipients" and bad:
                refused += bad
                continue
            await self._set(
                {"destroy": [made]}, msg("{url} wouldn't drop what it couldn't send: {said}")
            )
            said = err.get("description") or err.get("type") or "no"
            raise Refused("{url} wouldn't send it: {said}", url=self.url, said=said)


# A connection to an account's mail, either way.
Connection = Session | JmapMail
