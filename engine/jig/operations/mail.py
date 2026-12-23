"""Mail: accounts' folders, finding messages and reading one (docs/communication/mail/README.md).
The index is kept by `mail_sync.py`'s loop; a body is fetched from the server when it's first read,
then kept in the cache."""

from __future__ import annotations

from datetime import UTC, date, datetime
from email.utils import getaddresses
from functools import cached_property
from typing import Any

from .. import agents, files
from ..accounts import Account, MailError
from ..mail import Bodies, Folder, MailState, MailStates, MailStore, message_json
from ..mail.bodies import SEARCHED, attached, read
from ..mail.jmap import Connection, JmapMail
from ..mail.messages import address_list
from ..mail.page import page, web_pictures
from ..mail.session import Session
from .base import Cause, Invalid, NotFound, OperationsBase, describe, user

# The most messages Find Messages gives unless told.
FOUND = 50


def _moment(value: str, name: str) -> float | None:
    """A date (its midnight in UTC) or a date and time, as seconds; None when empty."""
    value = value.strip()
    if not value:
        return None
    try:
        when = datetime.fromisoformat(value) if "T" in value else None
        if when is None:
            when = datetime.combine(date.fromisoformat(value), datetime.min.time())
    except ValueError as e:
        raise Invalid("{name} is a date, YYYY-MM-DD, or a date and time", name=name) from e
    return (when if when.tzinfo else when.replace(tzinfo=UTC)).timestamp()


def _folder_json(s: MailState, f: Folder, counts: dict[str, dict[str, int]]) -> dict[str, Any]:
    return {
        "id": f.path,
        "account": s.account,
        "name": f.name,
        "path": f.full,
        "role": f.role,
        "synced": f.synced,
        "selectable": f.selectable,
        **counts.get(f.path, {"messages": 0, "unread": 0}),
        "delimiter": f.delimiter,
        "fetched": f.fetched,
        "error": f.error or s.error,
        "error_said": f.error_said if f.error else s.error_said,
    }


class MailOps(OperationsBase):
    # ── The stores ───────────────────────────────────────────────────────────

    @cached_property
    def mail_states(self) -> MailStates:
        return MailStates(self.paths.mail)

    @cached_property
    def mail(self) -> MailStore:
        return MailStore(self.database)

    @cached_property
    def mail_bodies(self) -> Bodies:
        return Bodies(self.paths.mail_bodies)

    # ── Accounts and folders ─────────────────────────────────────────────────

    def _mail_accounts(self) -> list[Account]:
        return [a for a in self.accounts.items if "mail" in a.uses and (a.imap or a.jmap)]

    def _mail_account(self, ref: str) -> Account:
        """An account used for mail, by id, name or email address."""
        ref = str(ref or "").strip()
        a = next(
            (
                x
                for x in self.accounts.items
                if ref in (x.id, x.name) or ref.lower() == x.email.lower()
            ),
            None,
        )
        if a is None:
            raise NotFound("no account {ref}", ref=repr(ref))
        if "mail" not in a.uses:
            raise Invalid("The account “{name}” isn't used for mail", name=a.name)
        if not a.imap and not a.jmap:
            raise Invalid("The account “{name}” has no IMAP or JMAP address", name=a.name)
        return a

    async def _mail_open(self, a: Account) -> Connection:
        """A connection to the account's mail: over JMAP when it has a JMAP address, else
        IMAP. Each answers the same calls (`mail/jmap.py`)."""
        auth = await self.account_auth(a.id)
        return await JmapMail.open(a.jmap, auth) if a.jmap else await Session.open(a.imap, auth)

    def _mail_chosen(self, accounts: Any) -> list[Account]:
        if isinstance(accounts, str):
            accounts = [x for x in accounts.split(",") if x.strip()]
        if not accounts:
            return self._mail_accounts()
        return [self._mail_account(str(x)) for x in accounts]

    def _mail_changed(self, account: str, folder: str | None, action: str, cause: Cause | None):
        self._changed(
            "mail", account=account, folder=folder, action=action, by=describe(cause or user())
        )

    def _folders_changed(self, account: str) -> None:
        self._changed("mail_folders", account=account, action="updated")

    async def list_folders(self, account: str = "") -> list[dict[str, Any]]:
        """Each account's folders (one account's when it's named): its role, whether it's
        synced, how many messages and unread the index has, and what went wrong syncing it."""
        out = []
        for a in self._mail_chosen([account] if account.strip() else None):
            s = self.mail_states.get(a.id)
            with self._db():
                counts = await self.mail.counts(a.id)
            out += [_folder_json(s, f, counts) for f in s.folders]
        return out

    async def _listed_folder(self, account: str, path: str) -> dict[str, Any]:
        """One folder, as List Mail Folders gives it."""
        s = self.mail_states.get(account)
        f = s.folder(path)
        if f is None:
            raise NotFound("no folder {path}", path=repr(path))
        with self._db():
            counts = await self.mail.counts(account)
        return _folder_json(s, f, counts)

    def _folder_of(self, s: MailState, ref: str) -> str:
        f = s.folder(ref)
        if f is None:
            raise NotFound("no folder {ref}", ref=repr(ref))
        return f.path

    # ── Finding and reading messages ─────────────────────────────────────────

    async def find_messages(
        self,
        accounts: Any = None,
        folder: str = "",
        sender: str = "",
        to: str = "",
        subject: str = "",
        text: str = "",
        unread: bool = False,
        flagged: bool = False,
        attachments: bool = False,
        since: str = "",
        before: str = "",
        limit: int = FOUND,
        thread: str = "",
        address: Any = "",
    ) -> list[dict[str, Any]]:
        """Messages that match, newest first: in a folder (by its path, name or role) or every
        folder; from, to and subject containing what's given; text in their names, subjects
        and the bodies already fetched, and asked of the server too; unread, flagged, with
        attachments; dated since and before (a list drawn as it scrolls asks for the next page
        before its last message); in a thread; from, to or copied to one of `address`'s
        addresses, exactly (a contact's Activity). At most `limit` (0 for all)."""
        places, found = [], []
        lo, hi = _moment(since, "Since"), _moment(before, "Before")
        for a in self._mail_chosen(accounts):
            s = self.mail_states.get(a.id)
            folders = [self._folder_of(s, folder)] if folder.strip() else None
            places.append({"account": a.id, "folders": folders})
            if text.strip():
                found += await self._searched(a, s, folders, text.strip())
        if not places:
            return []
        with self._db():
            rows = await self.mail.find(
                places,
                sender=sender,
                to=to,
                subject=subject,
                text=text,
                found=found,
                unread=unread,
                flagged=flagged,
                attachments=attachments,
                since=lo,
                before=hi,
                thread=thread,
                people=address_list(address),
                limit=limit,
            )
        return [message_json(r) for r in rows]

    async def _searched(
        self, a: Account, s: MailState, folders: list[str] | None, words: str
    ) -> list[str]:
        """The ids of messages in the index the server finds `words` in, in the folders given
        or each synced one. A server that can't be reached is passed over: the index's matches
        are still given."""
        paths = folders or [f.path for f in s.folders if f.synced and f.selectable]
        try:
            session = await self._mail_open(a)
        except (MailError, Invalid) as e:
            self.log.warning(f"Couldn't search “{a.name}”'s server: {e}", source="jig")
            return []
        refs: list[str] = []
        try:
            for path in paths:
                f = s.folder(path)
                if f is None:
                    continue
                await session.select(f, None, None)
                uids = await session.search_text(words)
                if uids:
                    with self._db():
                        refs += [r["ref"] for r in await self.mail.at_uids(a.id, path, uids)]
        except MailError as e:
            self.log.warning(f"Couldn't search “{a.name}”'s server: {e}", source="jig")
        finally:
            await session.close()
        return refs

    async def _message_row(self, ref: str) -> dict[str, Any]:
        with self._db():
            row = await self.mail.get(str(ref or "").strip())
        if row is None:
            raise NotFound("no message {ref}", ref=repr(ref))
        return row

    async def get_message(self, ref: str, html: bool = False) -> dict[str, Any]:
        """A message with its text (its plain text, else text made from its HTML) and its
        attachments; its HTML too when asked. The body is fetched from the server the first
        time, without marking it read, then kept in the cache."""
        row = await self._message_row(ref)
        body = read(await self._raw_body(row))
        if not row.get("text"):
            with self._db():
                await self.mail.merge_many(
                    [{"ref": row["ref"], "fields": {"text": body["text"][:SEARCHED].lower()}}]
                )
        out = {
            **message_json(row),
            "text": body["text"],
            "attachments": body["attachments"],
            "has_html": bool(body["html"].strip()),
            "web_pictures": web_pictures(body["html"]),
            "headers": body["headers"],
            # Only what the sender keeps has Bcc: a draft, or a copy in Sent.
            "bcc": [
                {"name": n, "address": a}
                for n, a in getaddresses(
                    [h["value"] for h in body["headers"] if h["name"].lower() == "bcc"]
                )
                if a
            ],
        }
        if html:
            out["html"] = body["html"]
        return out

    async def message_page(self, ref: str) -> str:
        """A message's HTML as a page of its own, its pictures in it, for the Mail editor's frame
        (`mail/page.py`); `api/mail.py` sends it with the policy that keeps anything in it from
        running."""
        got = page(await self._raw_body(await self._message_row(ref)))
        if not got:
            raise NotFound("the message has no HTML")
        return got

    async def _raw_body(self, row: dict[str, Any]) -> bytes:
        """A message's source, from the cache, else fetched and kept."""
        raw = self.mail_bodies.get(row["ref"])
        if raw is None:
            raw = await self._fetch_body(row)
            self.mail_bodies.put(row["ref"], raw)
        return raw

    async def _fetch_body(self, row: dict[str, Any]) -> bytes:
        if not row["uid"]:
            raise Invalid(
                "The message was just moved and isn't synced yet: try after the next sync"
            )
        a = self._mail_account(row["account"])
        s = self.mail_states.get(a.id)
        f = s.folder(row["folder"])
        if f is None:
            raise NotFound("its folder, {folder}, is gone", folder=repr(row["folder"]))
        try:
            session = await self._mail_open(a)
            try:
                await session.select(f, None, None)
                raw = await session.body(row["uid"])
            finally:
                await session.close()
        except MailError as e:
            raise Invalid("Couldn't fetch the message: {error}", error=e) from e
        if raw is None:
            raise NotFound("the message is no longer on the server")
        return raw

    async def save_attachments(
        self,
        ref: str,
        folder: str,
        names: Any = None,
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
        cause: Cause | None = None,
    ) -> list[str]:
        """Write a message's attachments, or those named, into a folder, each under its own
        name made safe (`files.safe_file_name`), a second of the same name numbered; If Exists
        as the save nodes have it. One that can't be written doesn't stop the rest: what failed
        is said once they're done. Returns the files written."""
        if if_exists not in files.REPLACE:
            raise Invalid(
                "If Exists is one of {list}, not {if_exists}",
                list=", ".join(files.REPLACE),
                if_exists=repr(if_exists),
            )
        wanted = [str(n).strip() for n in ([names] if isinstance(names, str) else names or [])]
        wanted = [n for n in wanted if n]
        row = await self._message_row(ref)
        found = attached(await self._raw_body(row))
        if missing := set(wanted) - {name for name, _ in found}:
            raise NotFound("no attachment {name}", name=repr(sorted(missing)[0]))
        where = self._folder(folder) or self.paths.files
        written: list[str] = []
        used: set[str] = set()
        failed: list[tuple[str, str]] = []
        for name, data in found:
            if wanted and name not in wanted:
                continue
            target = where / files.safe_file_name(name, "attachment")
            again = target.name.casefold() in used
            try:
                saved = self.write_file(
                    target,
                    data,
                    cause=cause,
                    # A second of one name is numbered, never written over the first.
                    if_exists="number" if again else if_exists,
                    padding=padding,
                    delimiter=delimiter,
                )
            except (OSError, ValueError) as e:  # Invalid among them
                failed.append((name, str(e)))
                continue
            used |= {target.name.casefold(), saved.name.casefold()}
            written.append(str(saved))
            # Read later, it counts as mail read (docs/architecture/safeguards/untrusted-
            # content.md#what-counts-as-outside).
            read = agents.mail_read(row)
            self.came_from_outside(saved, {"from": read["from"], "subject": read["subject"]})
        if failed:
            raise Invalid(
                "Saved {saved} of {count} attachments; {name} wasn't: {error}",
                saved=len(written),
                count=len(written) + len(failed),
                name=repr(failed[0][0]),
                error=failed[0][1],
            )
        return written

    # ── An account's mail gone ───────────────────────────────────────────────

    async def _drop_mail(self, account: str) -> None:
        """An account removed, or its mail turned off: its index, bodies and state go."""
        with self._db():
            refs = await self.mail.delete_account(account)
        self.mail_bodies.drop(refs)
        self.mail_states.delete(account)
        self._folders_changed(account)
        self._mail_changed(account, None, "deleted", None)
