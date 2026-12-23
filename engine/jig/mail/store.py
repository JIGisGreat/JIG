"""Messages as records in `system`'s `mail` table
(docs/communication/mail/servers-and-syncing.md#messages), indexed by account, folder and date: an
index of what's on the server, made again by syncing, never backed up. Its id is JIG's own (`ref`);
`(account, folder, uid)` is where it is on the server, its uid IMAP's UID, 0 when it's been moved
and the server hasn't said its new one yet, or JMAP's Email id. Each folder's messages and unread
are counted in `mail_count` by an event on `mail`, so listing folders doesn't count them. Everyone a
message is from, to or copied to is in `addresses`, indexed, for a contact's mail; messages indexed
before it was are given theirs once."""

from __future__ import annotations

import time
from typing import Any

from ..database import Database, plain

DEFINE = """
DEFINE TABLE IF NOT EXISTS mail SCHEMALESS;
DEFINE INDEX IF NOT EXISTS mail_ref ON mail FIELDS ref;
DEFINE INDEX IF NOT EXISTS mail_place ON mail FIELDS account, folder, uid;
DEFINE INDEX IF NOT EXISTS mail_date ON mail FIELDS account, folder, date;
DEFINE INDEX IF NOT EXISTS mail_message_id ON mail FIELDS message_id;
DEFINE INDEX IF NOT EXISTS mail_thread ON mail FIELDS account, thread;
DEFINE INDEX IF NOT EXISTS mail_addresses ON mail FIELDS addresses;
DEFINE TABLE IF NOT EXISTS mail_count SCHEMALESS;
DEFINE INDEX IF NOT EXISTS mail_count_account ON mail_count FIELDS account;
DEFINE EVENT IF NOT EXISTS mail_counted ON TABLE mail
WHEN $event != 'UPDATE' OR $before.account != $after.account OR $before.folder != $after.folder
    OR ($before.read = false) != ($after.read = false)
THEN {
    IF $before.account {
        UPSERT type::record('mail_count', [$before.account, $before.folder])
            SET account = $before.account, folder = $before.folder,
                messages = (messages ?? 0) - 1,
                unread = (unread ?? 0) - (IF $before.read = false THEN 1 ELSE 0 END);
    };
    IF $after.account {
        UPSERT type::record('mail_count', [$after.account, $after.folder])
            SET account = $after.account, folder = $after.folder,
                messages = (messages ?? 0) + 1,
                unread = (unread ?? 0) + (IF $after.read = false THEN 1 ELSE 0 END);
    };
};
IF !record::exists(mail_count:counted) {
    DELETE mail_count;
    FOR $c IN (
        SELECT account, folder, count() AS messages, count(read = false) AS unread FROM mail
        GROUP BY account, folder
    ) {
        CREATE type::record('mail_count', [$c.account, $c.folder]) CONTENT $c;
    };
    CREATE mail_count:counted;
};
IF !record::exists(mail_count:addressed) {
    UPDATE mail SET addresses = array::distinct(array::filter(array::map(
        array::concat(from ?? [], to ?? [], cc ?? []),
        |$a| string::lowercase(string::trim($a.address ?? ''))), |$a| $a != ''))
    WHERE addresses = NONE;
    CREATE mail_count:addressed;
};
"""
# Records written in one call.
BATCH = 250
# The spans of time a folder's newest messages are looked for in, widening (`_recent`): a week,
# eight weeks, about a year and ten years.
SPANS = (7 * 86400, 56 * 86400, 448 * 86400, 3650 * 86400)
# What a listing leaves out: what only search needs.
LISTED = "OMIT search, from_text, to_text, text, addresses"


class MailStore:
    def __init__(self, db: Database):
        self.db = db
        self._defined = -1

    def forget_tables(self) -> None:
        """Its table was removed (Delete Everything): define it again on the next call."""
        self._defined = -1

    async def _run(self, text: str, variables: dict[str, Any] | None = None) -> Any:
        if self._defined != self.db.generation or self.db.generation == 0:
            await self.db.one("root", DEFINE)
            self._defined = self.db.generation
        return plain(await self.db.one("root", text, variables))

    async def get(self, ref: str) -> dict[str, Any] | None:
        rows = await self._run("SELECT * FROM type::record('mail', $key)", {"key": ref})
        return rows[0] if rows else None

    async def known(self, account: str, folder: str) -> dict[Any, dict[str, Any]]:
        """A folder's messages in the index by UID: each one's id and flags."""
        rows = await self._run(
            "SELECT ref, uid, read, flagged, answered, draft, keywords FROM mail "
            "WHERE account = $account AND folder = $folder",
            {"account": account, "folder": folder},
        )
        return {r["uid"]: r for r in rows or [] if r["uid"]}

    async def unplaced(self, account: str, folder: str) -> dict[str, str]:
        """A folder's messages moved in whose UIDs aren't known yet: their ids by Message-ID."""
        rows = await self._run(
            "SELECT ref, message_id FROM mail "
            "WHERE account = $account AND folder = $folder AND uid = 0",
            {"account": account, "folder": folder},
        )
        return {r["message_id"]: r["ref"] for r in rows or [] if r.get("message_id")}

    async def with_message_id(self, account: str, folder: str, message_id: str) -> str | None:
        """The id of a folder's message with this Message-ID (one just sent or saved)."""
        rows = await self._run(
            "SELECT ref FROM mail WHERE account = $account AND folder = $folder "
            "AND message_id = $message_id LIMIT 1",
            {"account": account, "folder": folder, "message_id": message_id},
        )
        return rows[0]["ref"] if rows else None

    async def by_message_id(self, account: str, message_id: str) -> dict[str, Any] | None:
        """An account's message with this Message-ID, in any folder but as a draft (the one a
        draft replies to)."""
        rows = await self._run(
            "SELECT * FROM mail WHERE message_id = $message_id AND account = $account "
            "AND !draft LIMIT 1",
            {"account": account, "message_id": message_id},
        )
        return rows[0] if rows else None

    async def of_refs(self, refs: list[str]) -> list[dict[str, Any]]:
        """The messages with these ids, read by their record ids (`ref IN` scans the table)."""
        return await self._run(
            f"SELECT * {LISTED} FROM array::map($refs, |$k| type::record('mail', $k))",
            {"refs": refs},
        )

    async def under(self, account: str, folder: str, delimiter: str) -> list[dict[str, Any]]:
        """The ids and folders of a folder's messages and those of the folders inside it."""
        return await self._run(
            "SELECT ref, folder FROM mail WHERE account = $account "
            "AND (folder = $folder OR string::starts_with(folder, $inside))",
            {"account": account, "folder": folder, "inside": folder + delimiter},
        )

    async def at_ids(self, account: str, ids: list[str]) -> list[dict[str, Any]]:
        """Over JMAP, the records of these Emails in any folder: each one's id, folder and
        flags."""
        return await self._run(
            "SELECT ref, folder, uid, read, flagged, answered, draft, keywords FROM mail "
            "WHERE account = $account AND uid IN $ids",
            {"account": account, "ids": ids},
        )

    async def at_uids(self, account: str, folder: str, uids: list[Any]) -> list[dict[str, Any]]:
        return await self._run(
            f"SELECT * {LISTED} FROM mail "
            "WHERE account = $account AND folder = $folder AND uid IN $uids",
            {"account": account, "folder": folder, "uids": uids},
        )

    async def put_many(self, rows: list[dict[str, Any]]) -> None:
        for i in range(0, len(rows), BATCH):
            await self._run(
                "FOR $r IN $rows { UPSERT type::record('mail', $r.ref) CONTENT $r; }",
                {"rows": rows[i : i + BATCH]},
            )

    async def merge_many(self, changes: list[dict[str, Any]]) -> None:
        """Each `{ref, fields}`: those fields changed on its record."""
        for i in range(0, len(changes), BATCH):
            await self._run(
                "FOR $c IN $changes { UPDATE type::record('mail', $c.ref) MERGE $c.fields; }",
                {"changes": changes[i : i + BATCH]},
            )

    async def delete_many(self, refs: list[str]) -> None:
        for i in range(0, len(refs), BATCH):
            await self._run(
                "FOR $k IN $keys { DELETE type::record('mail', $k); }",
                {"keys": refs[i : i + BATCH]},
            )

    async def delete_folder(self, account: str, folder: str, unsynced: bool = True) -> list[str]:
        """A folder's messages gone from the index, those Not Synced too unless `unsynced` is
        False (their changes, sent, say where they are); their ids."""
        gone = await self._run(
            "DELETE mail WHERE account = $account AND folder = $folder"
            + ("" if unsynced else " AND !unsynced")
            + " RETURN BEFORE",
            {"account": account, "folder": folder},
        )
        return [r["ref"] for r in gone or []]

    async def delete_account(self, account: str) -> list[str]:
        gone = await self._run(
            "DELETE mail WHERE account = $account RETURN BEFORE", {"account": account}
        )
        await self._run("DELETE mail_count WHERE account = $account", {"account": account})
        return [r["ref"] for r in gone or []]

    async def accounts(self) -> set[str]:
        rows = await self._run("SELECT account FROM mail GROUP BY account")
        return {r["account"] for r in rows or []}

    async def counts(self, account: str) -> dict[str, dict[str, int]]:
        """Each folder's messages and those unread, as `mail_count` keeps them."""
        rows = await self._run(
            "SELECT folder, messages, unread FROM mail_count "
            "WHERE account = $account AND messages > 0",
            {"account": account},
        )
        return {r["folder"]: {"messages": r["messages"], "unread": r["unread"]} for r in rows or []}

    async def find(
        self,
        places: list[dict[str, Any]],
        *,
        sender: str = "",
        to: str = "",
        subject: str = "",
        text: str = "",
        found: list[str] | None = None,
        unread: bool = False,
        flagged: bool = False,
        attachments: bool = False,
        since: float | None = None,
        before: float | None = None,
        thread: str = "",
        people: list[str] | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Messages in `places` (each `{account, folders}`, every folder when it's None) that
        match, newest first. `text` matches the index and the bodies fetched; `found`, ids the
        server's search gave, match it too. `people`, lowercase addresses: from, to or copied
        to one of them, the whole address."""
        where: list[str] = []
        args: dict[str, Any] = {}
        for field, value in (("from_text", sender), ("to_text", to), ("subject", subject)):
            if value.strip():
                key = field.replace("_text", "")
                lower = "string::lowercase(subject)" if field == "subject" else field
                where.append(f"string::contains({lower}, ${key})")
                args[key] = value.strip().lower()
        if text.strip():
            where.append(
                "(string::contains(search, $text) OR string::contains(string::lowercase("
                "subject), $text) OR string::contains(text, $text) OR ref IN $found)"
            )
            args["text"], args["found"] = text.strip().lower(), found or []
        for on, clause in (
            (unread, "read = false"),
            (flagged, "flagged = true"),
            (attachments, "has_attachments = true"),
        ):
            if on:
                where.append(clause)
        if since is not None:
            where.append("date >= $since")
            args["since"] = float(since)
        if before is not None:
            where.append("date < $before")
            args["before"] = float(before)
        if thread.strip():
            where.append("thread = $thread")
            args["thread"] = thread.strip()
        # Someone's messages are read through `mail_addresses`, the rest matched among them:
        # SurrealDB uses the index only when it's the whole of the condition.
        source = "mail"
        if people:
            source = "(SELECT VALUE id FROM mail WHERE addresses CONTAINSANY $people)"
            args["people"] = people
        # Words to match need a function, and a function in the query keeps SurrealDB from
        # using an index at all: it reads the whole table, so once, not once a span. A thread
        # is read through its own index.
        whole = thread.strip() or people or any(v.strip() for v in (sender, to, subject, text))
        one_each = all(len(p.get("folders") or []) == 1 for p in places)
        if limit > 0 and places and one_each and not whole:
            rows = []
            for p in places:
                rows += await self._recent(
                    p["account"], p["folders"][0], where, args, limit, before
                )
            rows.sort(key=lambda r: r.get("date") or 0, reverse=True)
            return rows[:limit]
        for i, p in enumerate(places):
            args[f"a{i}"], args[f"f{i}"] = p["account"], p.get("folders") or []
        where.insert(0, "(" + " OR ".join(_place(i, p) for i, p in enumerate(places)) + ")")
        cap = f" LIMIT {int(limit)}" if limit > 0 else ""
        hint = " WITH INDEX mail_thread" if thread.strip() and not people else ""
        return await self._run(
            f"SELECT * {LISTED} FROM {source}{hint} WHERE {' AND '.join(where)} "
            f"ORDER BY date DESC{cap}",
            args,
        )

    async def _recent(
        self,
        account: str,
        folder: str,
        where: list[str],
        args: dict[str, Any],
        need: int,
        before: float | None,
    ) -> list[dict[str, Any]]:
        """A folder's newest `need` messages that match (dated before `before`), looked for in
        widening spans of time back from it: SurrealDB orders by reading every message it
        finds, so a span reads only its own through the index (the bound a float, as dates
        are, or the index isn't used). Each span starts where the last ended, so a filter that
        matches almost nothing reads the folder once, through the index. A list paged by
        `before` reads a span a page."""
        clauses = ["account = $account", "folder = $folder", *where]
        given = {**args, "account": account, "folder": folder}
        query = f"SELECT * {LISTED} FROM mail WHERE {{}} ORDER BY date DESC LIMIT {{}}"
        now = time.time() if before is None else before
        got: list[dict[str, Any]] = []
        hi: float | None = None
        for span in [*SPANS, None]:
            bounds = [] if hi is None else ["date < $hi"]
            bounds += [] if span is None else ["date >= $lo"]
            lo = None if span is None else float(now - span)
            got += (
                await self._run(
                    query.format(" AND ".join([*clauses, *bounds]), int(need - len(got))),
                    {**given, "lo": lo, "hi": hi},
                )
                or []
            )
            if len(got) >= need or lo is None:
                break
            hi = lo
        return got


def _place(i: int, p: dict[str, Any]) -> str:
    return f"(account = $a{i}" + (f" AND folder IN $f{i})" if p.get("folders") else ")")
