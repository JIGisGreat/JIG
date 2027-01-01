"""Accounts' address books over CardDAV (docs/communication/contacts.md#address-books): found on
the account's server and added, each synced every fifteen minutes (its Refresh), with Sync
Address Book, and a change made in JIG sent at once; by the calendars' loop (`caldav.py`), the
same way: JIG's changes sent with the ETag each was read at, then the server's taken, since the
sync token or by every ETag compared, the server's copy kept in a conflict. A contact changed in
JIG is `pending`, *Not Synced*, until it's sent; one deleted leaves `{href, etag, name, ref}` in
its address book's `deleted` until the server's is."""

from __future__ import annotations

import asyncio
import contextlib
import time
from typing import Any

from .. import accounts, change_history
from ..accounts.syncing import Adapter, Conflict, Unfinished, kept_too_big, too_big_fetched
from ..contacts import AddressBook, CardError, vcard
from ..contacts.records import HISTORY_KEPT, content_aside
from ..messages import Message, message_of
from .base import Cause, Invalid
from .caldav import FIND_EVERY
from .carddav_big import CardDavBigOps
from .looping import step
from .online import OnlineOps


def _key(book: str) -> str:
    return f"addressbook:{book}"


class CardDavOps(CardDavBigOps, OnlineOps):
    # ── Changes in JIG, marked to send ───────────────────────────────────────

    def _contact_outgoing(
        self, b: AddressBook, row: dict[str, Any], was: dict[str, Any] | None
    ) -> dict[str, Any]:
        """`row`, about to be written in `b`: where `was` is on the server kept when it stays in
        its address book, or deleted there when it leaves an account's; `pending` in an
        account's, to send."""
        if was is not None and was.get("href"):
            if was["book"] == row["book"]:
                row["href"], row["etag"] = was["href"], was.get("etag")
            else:
                self._delete_contact_on_server(was)
        if b.kind == "account":
            self._outlook_holds_contact(b, row)
            row["pending"] = True
        return row

    def _delete_contact_on_server(self, row: dict[str, Any]) -> None:
        self._delete_contacts_on_server([row])

    def _delete_contacts_on_server(self, rows: list[dict[str, Any]]) -> None:
        """The deletions of these still to send, each account's address book saved once."""
        gone: dict[str, list[dict[str, Any]]] = {}
        for row in rows:
            b = self.address_books.items.get(row["book"])
            if b is None or b.kind != "account" or not row.get("href"):
                continue
            gone.setdefault(b.id, []).append(
                {
                    "href": row["href"],
                    "etag": row.get("etag"),
                    "name": row["data"]["name"],
                    "ref": row["ref"],
                }
            )
        for book, deleted in gone.items():
            b = self.address_books.items[book]
            self.address_books.save(b.model_copy(update={"deleted": [*b.deleted, *deleted]}))
            self._send_book_soon(book)

    def _put_back_contact_on_server(self, b: AddressBook, row: dict[str, Any]) -> None:
        """A contact put back (undo) where it was deleted from: not deleted there after all,
        when the deletion hasn't gone yet."""
        gone = next((d for d in b.deleted if d.get("ref") == row["ref"]), None)
        if gone is not None:
            row["href"], row["etag"] = gone["href"], gone.get("etag")
            kept = [d for d in b.deleted if d is not gone]
            self.address_books.save(b.model_copy(update={"deleted": kept}))

    def _send_book_soon(self, book: str) -> None:
        b = self.address_books.items.get(book)
        if b is not None and b.kind == "account":
            self.syncing.soon.add(_key(book))
            self._wake_sync()

    # ── The loop's part ──────────────────────────────────────────────────────

    async def _sync_due_address_books(self, ids: set[str], now: float) -> None:
        """Address books whose account is gone removed; each account's server asked hourly for
        address books JIG hasn't; and each address book synced when due or changed."""
        s = self.syncing
        for b in list(self.address_books.items.values()):
            if b.kind == "account" and b.account not in ids:
                with step(self.log, f"Removing the address book “{b.name}”"):
                    await self._drop_address_book(b)
        for a in self.accounts.items:
            key = f"contacts:{a.id}"
            served = a.carddav or accounts.KINDS[a.kind].graph
            if "contacts" in a.uses and served and s.found.get(key, 0) + FIND_EVERY <= now:
                s.found[key] = now
                heard = (self.online, a.carddav or accounts.graph.BASE, f"find:{key}")
                with step(self.log, f"Finding the address books of “{a.name}”", a.id, heard):
                    await self._find_account_address_books(a.id)
        for b in list(self.address_books.items.values()):
            due = _key(b.id) in s.soon or (b.fetched or 0) + b.refresh * 60 <= now
            if b.kind == "account" and due:
                s.soon.discard(_key(b.id))
                with step(self.log, f"Syncing the address book “{b.name}”"):
                    await self._sync_address_book(b.id, None)

    async def _drop_address_book(self, b: AddressBook) -> None:
        with self._db():
            await self.contacts.delete_book(b.id)
        self.address_books.delete(b.id)
        self._book_changed(
            b, f"Removed the address book “{b.name}” with its account", None, "deleted"
        )
        self._contacts_changed(b.id, None, "synced")
        self._forget(b.key)

    async def _find_account_address_books(self, account: str) -> list[AddressBook]:
        """The address books on an account's server that JIG hasn't, added (all but those the
        user left out); whether each can be changed kept up to date."""
        a = self.accounts.get(account)
        auth = await self.account_auth(a.id, "contacts")
        if accounts.KINDS[a.kind].graph:
            found = await accounts.graph_contacts.address_books(auth)
        else:
            found = await accounts.collections(a.carddav, "carddav", auth)
        mine = {b.url: b for b in self.address_books.items.values() if b.account == a.id}
        left = {str(x.get("url")) for x in a.left_out if x.get("what") == "contacts"}
        made = []
        for col in found:
            here = mine.get(col.url)
            if here is not None:
                if here.writable != col.writable:
                    self.address_books.save(here.model_copy(update={"writable": col.writable}))
                    self._changed("address_books", id=here.id, action="updated")
                continue
            if col.url in left:
                continue
            b = AddressBook(
                name=col.name or a.name,
                colour=col.colour or self.address_books.next_colour(),
                kind="account",
                account=a.id,
                url=col.url,
                writable=col.writable,
            )
            self.address_books.save(b)
            self._book_changed(
                b, f"Added the address book “{b.name}” from “{a.name}”", None, "created"
            )
            made.append(b)
        if made:
            self._wake_sync()
        return made

    # ── Syncing one address book ─────────────────────────────────────────────

    async def _sync_address_book(self, book: str, cause: Cause | None) -> dict[str, Any]:
        """Send JIG's changes to an account's address book, then take the server's."""
        lock = self.syncing.locks.setdefault(_key(book), asyncio.Lock())
        async with lock:
            b = self._address_book(book)
            a = next((x for x in self.accounts.items if x.id == b.account), None)
            try:
                if a is None:
                    raise Invalid("Its account ({account}) is gone", account=b.account)
                if "contacts" not in a.uses:
                    raise Invalid("The account “{name}” isn't used for contacts", name=a.name)
                server = await self.account_adapter(a.id, "contacts")
                sent, conflicts = await self._send_contacts(b.id, server)
                counts = await self._take_contacts(b.id, server)
            except (Invalid, accounts.DavError) as e:
                why = str(e)
                now = self._address_book(b.id)
                self.address_books.save(
                    now.model_copy(
                        update={"error": why, "error_said": message_of(e), "fetched": time.time()}
                    )
                )
                said = f"Couldn't sync the address book “{b.name}”: {why}"
                self.online.failed(
                    str(b.url or ""), f"book:{b.id}", e, said if now.error != why else None
                )
                self._changed("address_books", id=b.id, action="updated")
                raise Invalid(why) from e
            self.online.reached(str(b.url or ""), f"book:{b.id}")
            now = self._address_book(b.id)
            self.address_books.save(
                now.model_copy(update={"error": None, "error_said": None, "fetched": time.time()})
            )
            self._changed("address_books", id=b.id, action="updated")
            counts["conflicts"] += conflicts
            return {**counts, "sent": sent}

    async def _send_contacts(self, book: str, server: Adapter) -> tuple[int, int]:
        """Deletions, then changed and new contacts, each sent with the ETag it was read at."""
        b = self._address_book(book)
        url = str(b.url)
        sent = conflicts = 0
        done: list[str] = []
        try:
            for gone in b.deleted:
                try:
                    await server.delete(url, gone["href"], gone.get("etag"))
                    sent += 1
                except Conflict:
                    conflicts += 1
                    name = gone.get("name") or ""
                    if await self._too_big_there(server, url, gone["href"]):
                        self._say_too_big_to_delete(b, name)
                    else:
                        self._contact_conflict(b, name, "deleted")
                done.append(gone["href"])
        finally:
            # Read again, as the calendars' are: what changed meanwhile stays.
            now = self.address_books.items.get(book)
            if done and now is not None:
                kept = [d for d in now.deleted if d["href"] not in done]
                self.address_books.save(now.model_copy(update={"deleted": kept}))
        with self._db():
            rows = await self.contacts.pending(b.id)
        for row in rows:
            href = row.get("href") or server.new_href(url, row["uid"])
            etag = row.get("etag") if row.get("href") else None
            unfinished = None
            # Left out for its size: a change can't be made over it, and waits, said once.
            if row.get("href") in b.too_big:
                self._say_too_big_to_change(b, row)
                continue
            try:
                href, etag = await server.put(url, href, row["vcf"], etag)
                sent += 1
                history = None
            except Conflict:
                conflicts += 1
                if await self._too_big_there(server, url, href):
                    self._say_too_big_to_change(b, row)  # still to send: Not Synced
                    continue
                etag = row.get("etag")
                history = self._contact_conflict(b, row, "changed")
            except Unfinished as e:  # kept where it was made, the rest sent next time
                href, etag, history, unfinished = e.href, e.etag, None, e
            with self._db():
                here = await self.contacts.sent(row, href, etag, history, unfinished is None)
            if not here:  # deleted or moved while it went, so it's deleted there too
                self._delete_contact_on_server({**row, "href": href, "etag": etag})
            if unfinished is not None:
                raise unfinished
        return sent, conflicts

    def _contact_conflict(self, b: AddressBook, row: dict[str, Any] | str, what: str) -> list:
        """Both changed: the server's copy is kept, and JIG's change is said in Info and, for a
        contact still here, its history (returned)."""
        name = row if isinstance(row, str) else row["data"]["name"]
        history = [] if isinstance(row, str) else list(row.get("history") or [])
        change = history[0]["text"] if history else ""
        said = f" ({change})" if change and what == "changed" else ""
        yours = "deletion" if what == "deleted" else "change"
        self.log.warning(
            f"“{name or 'A contact'}” changed in “{b.name}” on the server too, so the server's "
            f"copy was kept and your {yours}{said} wasn't sent",
            notify=True,
            address_book={"id": b.id, "name": b.name},
        )
        entry = change_history.entry(time.time(), None, change_history.not_sent(history, what))
        return [entry, *history][:HISTORY_KEPT]

    async def _take_contacts(self, book: str, server: Adapter) -> dict[str, int]:
        """The server's changes: since the sync token, else every contact's ETag compared."""
        b = self._address_book(book)
        url = str(b.url)
        got = await server.changes(url, b.sync_token)
        with self._db():
            if got.full:
                rows = await self.contacts.of_book(b.id)
            else:
                rows = await self.contacts.at_hrefs(b.id, [*got.etags, *got.removed])
        by_href = {r["href"]: r for r in rows if r.get("href")}
        if got.full:
            gone = [h for h, r in by_href.items() if h not in got.etags and not r.get("pending")]
        else:
            gone = [h for h in got.removed if h in by_href]
        # Those left out for their size before, while they're on the server as they were.
        big = kept_too_big(b.too_big, got)
        wanted = [
            h for h, e in got.etags.items() if by_href.get(h, {}).get("etag") != e and h not in big
        ]
        fetched = await server.fetch(url, wanted) if wanted else {}
        for href, size in too_big_fetched(server, wanted, fetched, vcard.MOST_CARD).items():
            self._contact_too_big(b, href, size)
            big[href] = got.etags[href]
        writes, counts = await self._contacts_taken(b, fetched, by_href)
        for h in gone:
            if by_href[h].get("pending"):
                counts["conflicts"] += 1
                self._contact_conflict(b, by_href[h], "changed")
        read = {r["ref"]: r.get("updated") for r in by_href.values()}
        with self._db():
            kept = await self.contacts.put_many(writes, read)
            stayed = await self.contacts.delete_many([by_href[h]["ref"] for h in gone], read)
        skipped = kept | stayed
        # One changed in JIG meanwhile waits for the next sync, as an event does (`caldav.py`).
        update: dict[str, Any] = {} if skipped else {"sync_token": got.token}
        update["too_big"] = big
        if writes and not b.fetched:
            # Its new contacts are written in the version its server's are.
            versions = [w["version"] for w in writes]
            update["version"] = max(set(versions), key=versions.count)
        self.address_books.save(self._address_book(b.id).model_copy(update=update))
        if writes or gone:
            self._contacts_changed(b.id, None, "synced")
        counts["changed"] -= len(kept)
        return {**counts, "removed": len(gone) - len(stayed)}

    async def _contacts_taken(
        self, b: AddressBook, fetched: dict[str, tuple[str | None, str]], by_href: dict[str, dict]
    ) -> tuple[list[dict[str, Any]], dict[str, int]]:
        """Records for the contacts fetched: a new one's id its UID where that's free, one
        changed keeping JIG's history, with what came from the server in it."""
        uids: dict[str, str] = {}
        for href, (_, text) in fetched.items():
            if href not in by_href:
                with contextlib.suppress(CardError):
                    found = vcard.one(text).first("UID")
                    uids[href] = found.text().strip() if found else ""
        with self._db():
            taken = await self.contacts.existing([u for u in uids.values() if u])
        writes: list[dict[str, Any]] = []
        added = changed = conflicts = 0
        now = time.time()
        for href, (etag, text) in fetched.items():
            row = by_href.get(href)
            history = list(row.get("history") or []) if row else []
            if row is not None and row.get("pending"):
                conflicts += 1
                history = self._contact_conflict(b, row, "changed")
            ref = row["ref"] if row else self._free_ref(uids.get(href) or href, taken)
            try:
                new = await content_aside(
                    text,
                    ref,
                    b.id,
                    history=history,
                    by=row.get("by") if row else None,
                    created=row.get("created") if row else None,
                )
            except CardError as e:
                self.log.warning(f"A contact in “{b.name}” can't be read: {e}", source="jig")
                continue
            if row is not None:
                entry = change_history.entry(now, None, Message("Changed on the server"))
                new["history"] = [entry, *new["history"]][:HISTORY_KEPT]
                changed += 1
            else:
                added += 1
            taken.add(ref)
            writes.append({**new, "href": href, "etag": etag, "pending": False})
        return writes, {"added": added, "changed": changed, "conflicts": conflicts}
