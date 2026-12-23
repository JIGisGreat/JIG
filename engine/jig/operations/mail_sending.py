"""Sending mail and saving drafts (docs/communication/mail/changing-and-sending.md#sending). The
message is made by `mail/compose.py`, sent through the account's SMTP server, and a copy appended to
its Sent folder unless the server keeps one itself; a draft is appended to Drafts, replacing the one
it was made from. Recipients are addresses or contacts' names, each the closest match."""

from __future__ import annotations

from email import policy
from email.message import EmailMessage
from email.parser import BytesHeaderParser
from typing import Any

from ..accounts import Account, MailError
from ..accounts import mail as smtp
from ..contacts.records import rank
from ..mail import compose
from ..mail.bodies import read
from ..mail.compose import Draft, Original
from ..mail.jmap import Connection, JmapMail
from .base import Cause, Invalid, NotFound, OperationsBase, by_run_or_agent

# Servers that keep a copy of what's sent through them in Sent themselves.
KEEPS_SENT = ("gmail.com", "googlemail.com", "office365.com", "outlook.com")
FORWARD_AS = ("attachment", "inline")


def _keeps_sent(a: Account) -> bool:
    host = smtp.server(a.smtp, "smtp").host.lower() if a.smtp else ""
    return a.kind in ("google", "microsoft") or host.endswith(KEEPS_SENT)


def _paths(value: Any) -> list[str]:
    items = value.split("\n") if isinstance(value, str) else list(value or [])
    return [str(x).strip() for x in items if str(x).strip()]


def _same(a: str, b: str) -> bool:
    return a.strip().lower() == b.strip().lower()


class MailSendOps(OperationsBase):
    async def send_mail(
        self,
        account: str = "",
        to: Any = None,
        cc: Any = None,
        bcc: Any = None,
        subject: str = "",
        text: str = "",
        html: str = "",
        attachments: Any = None,
        reply_to: str = "",
        reply_all: bool = False,
        quote: bool = True,
        forward: str = "",
        forward_as: str = "attachment",
        draft: str = "",
        drop_attachments: Any = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Send a message from an account (the message replied to's, forwarded's or draft's
        when empty, or the only one). To, Cc and Bcc are addresses or contacts' names. With
        `draft` and nothing else, the draft is sent as it is; either way it's deleted from
        Drafts. Returns its id in Sent (once synced), Message-ID, recipients, and those the
        server refused."""
        a, m, replied, drafted = await self._mail_outgoing(
            account, to, cc, bcc, subject, text, html, attachments, reply_to, reply_all, quote,
            forward, forward_as, draft, drop_attachments, cause,
        )  # fmt: skip
        everyone = compose.recipients(m)
        if not everyone:
            raise Invalid("give To, Cc or Bcc: who it's for")
        await self.ask_new_addresses([p["address"] for p in everyone])
        self._mark_automatic(m, replied, cause)
        if not a.smtp and not a.jmap:
            raise Invalid("The account “{name}” has no SMTP address for sending", name=a.name)
        self.mail_going_out(a, len(everyone), cause)
        try:
            refused = (
                await self._jmap_submit(a, m, [p["address"] for p in everyone])
                if a.jmap
                else await smtp.send(a.smtp, await self.account_auth(a.id), m, a.email)
            )
        except MailError as e:
            raise Invalid("Couldn't send it: {error}", error=e) from e
        title = str(m["Subject"] or "") or "(no subject)"
        self._done(f"Sent “{title}” to {len(everyone)} from “{a.name}”", cause)
        ref, kept = None, ""
        try:
            ref, kept = await self._after_sending(a, m, replied, drafted, cause)
            await self._drop_elsewhere(a, drafted, cause)
        except (MailError, Invalid) as e:  # it's sent: only the copy and the flags are missed
            self.log.warning(f"Sent, but couldn't keep a copy in Sent: {e}", source="jig")
        return {
            "id": ref or "",
            "message_id": str(m["Message-ID"]),
            "recipients": everyone,
            "refused": refused,
            "folder": kept,
        }

    def _mark_automatic(
        self, m: EmailMessage, replied: dict[str, Any] | None, cause: Cause | None
    ) -> None:
        """Mail a run, an automation or an agent sends carries `Auto-Submitted` (RFC 3834), so a
        responder on the other side doesn't answer it: `auto-replied` for an answer to a message
        sent by an automation, else `auto-generated`. A message the user sends has none."""
        if not by_run_or_agent(cause) or "Auto-Submitted" in m:
            return
        m["Auto-Submitted"] = "auto-replied" if replied is not None else "auto-generated"

    async def save_draft(
        self,
        account: str = "",
        to: Any = None,
        cc: Any = None,
        bcc: Any = None,
        subject: str = "",
        text: str = "",
        html: str = "",
        attachments: Any = None,
        reply_to: str = "",
        reply_all: bool = False,
        quote: bool = True,
        forward: str = "",
        forward_as: str = "attachment",
        draft: str = "",
        drop_attachments: Any = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Put a message in the account's Drafts folder, replacing `draft` (the draft it was
        made from) when given. Returns its id and Message-ID, and the folder."""
        a, m, _, drafted = await self._mail_outgoing(
            account, to, cc, bcc, subject, text, html, attachments, reply_to, reply_all, quote,
            forward, forward_as, draft, drop_attachments, cause, saving=True,
        )  # fmt: skip
        async with self._mail_lock(a.id), self._mail_session(a) as session:
            s = self.mail_states.get(a.id)
            if not s.folders:
                s = await self._list_mail_folders(a.id, session)
            d = s.folder("drafts")
            if d is None:
                raise Invalid("The account “{name}” has no Drafts folder", name=a.name)
            await session.append(d, m.as_bytes(policy=policy.SMTP), "(\\Draft \\Seen)")
            if drafted is not None and drafted["account"] == a.id:
                await self._drop_draft(session, s, drafted)
            ref = await self._index_kept(a.id, session, d.path, str(m["Message-ID"]), cause)
        await self._drop_elsewhere(a, drafted, cause)
        title = str(m["Subject"] or "") or "(no subject)"
        self._done(f"Saved the draft “{title}” in “{a.name}”", cause)
        return {"id": ref or "", "message_id": str(m["Message-ID"]), "folder": d.path}

    # ── Making the message ───────────────────────────────────────────────────

    async def _mail_outgoing(
        self,
        account: str,
        to: Any,
        cc: Any,
        bcc: Any,
        subject: str,
        text: str,
        html: str,
        attachments: Any,
        reply_to: str,
        reply_all: bool,
        quote: bool,
        forward: str,
        forward_as: str,
        draft: str,
        drop_attachments: Any,
        cause: Cause | None,
        saving: bool = False,
    ) -> tuple[Account, EmailMessage, dict[str, Any] | None, dict[str, Any] | None]:
        """The account and the message, with the message replied to and the draft replaced."""
        if forward_as not in FORWARD_AS:
            raise Invalid(
                "Forward As is attachment or inline, not {forward_as}", forward_as=repr(forward_as)
            )
        replied = await self._message_row(reply_to) if reply_to.strip() else None
        forwarded = await self._message_row(forward) if forward.strip() else None
        drafted = await self._message_row(draft) if draft.strip() else None
        if replied is not None and forwarded is not None:
            raise Invalid("a message is a reply or a forward, not both")
        if drafted is not None and not drafted.get("draft"):
            d = self.mail_states.get(drafted["account"]).folder("drafts")
            if d is None or d.path != drafted["folder"]:
                raise Invalid("Draft isn't a draft: give one from the Drafts folder")
        a = self._sending_account(account, drafted or replied or forwarded)
        files, dropped = _paths(attachments), _paths(drop_attachments)
        given = any(str(x or "").strip() for x in (to, cc, bcc, subject, text, html))
        if drafted is not None and not (given or files or dropped) and not (replied or forwarded):
            if saving:
                raise Invalid("nothing to save: give the draft's To, Subject or Text")
            if drafted["account"] != a.id:
                raise Invalid("Draft is in another account's Drafts: send it from that account")
            return a, compose.resent(await self._raw_body(drafted)), None, drafted
        d = Draft(
            sender=compose.sender_of(a.email),
            to=await self._recipients(to),
            cc=await self._recipients(cc),
            bcc=await self._recipients(bcc),
            subject=subject.strip(),
            text=text,
            html=html,
            files=[self._attachment(p, cause) for p in files],
        )
        if drafted is not None and replied is None and forwarded is None:
            # Replacing a draft keeps its attachments, and its place in a thread.
            d.kept, d.in_reply_to, d.references = compose.carried(
                await self._raw_body(drafted), dropped
            )
            if d.in_reply_to and not saving:  # marked answered once it's sent
                with self._db():
                    replied = await self.mail.by_message_id(a.id, d.in_reply_to)
            return a, compose.build(d, compose.domain_of(a.email)), replied, drafted
        reply = await self._original(replied) if replied is not None else None
        if reply is not None:
            self._reply_to(d, reply, a.email, reply_all)
            d.subject = d.subject or compose.subject_for(reply.subject, "Re")
        fwd = await self._original(forwarded) if forwarded is not None else None
        if fwd is not None:
            d.subject = d.subject or compose.subject_for(fwd.subject, "Fwd")
        m = compose.build(
            d,
            compose.domain_of(a.email),
            reply=reply,
            forward=fwd,
            as_attachment=forward_as == "attachment",
            quote=quote,
        )
        return a, m, replied, drafted

    def _sending_account(self, ref: str, row: dict[str, Any] | None) -> Account:
        if ref.strip():
            return self._mail_account(ref)
        if row is not None:
            return self._mail_account(row["account"])
        found = self._mail_accounts()
        if len(found) != 1:
            raise Invalid("give the account to send from" if found else "no account has mail")
        return found[0]

    def _reply_to(self, d: Draft, o: Original, me: str, everyone: bool) -> None:
        """To, when it's empty, is who the message came from (its Reply-To where it has one; a
        message of the user's own goes to whom it went to); with Reply All, its other
        recipients join Cc."""
        if not d.to:
            mine = _same(o.sender.get("address", ""), me)
            d.to = o.to if mine else (o.reply_to or ([o.sender] if o.sender.get("address") else []))
        if everyone:
            taken = {p["address"].lower() for p in [*d.to, *d.cc]} | {me.lower()}
            for p in [*o.to, *o.cc]:
                if p.get("address") and p["address"].lower() not in taken:
                    d.cc.append(p)
                    taken.add(p["address"].lower())

    async def _original(self, row: dict[str, Any]) -> Original:
        raw = await self._raw_body(row)
        h = BytesHeaderParser(policy=policy.default).parsebytes(raw)
        return Original(
            message_id=row.get("message_id", ""),
            references=str(h.get("References", "") or "").split(),
            sender=row["from"][0] if row.get("from") else {"name": "", "address": ""},
            reply_to=row.get("reply_to") or [],
            to=row.get("to") or [],
            cc=row.get("cc") or [],
            subject=row.get("subject", ""),
            date=str(h.get("Date", "") or ""),
            text=read(raw)["text"],
            raw=raw,
        )

    def _attachment(self, given: str, cause: Cause | None) -> tuple[str, bytes]:
        p = self.path(given)
        self._keep_out(cause, p, reading=True)
        if not p.is_file():
            raise NotFound("no file {given} to attach", given=repr(given))
        return p.name, p.read_bytes()

    async def _recipients(self, value: Any) -> list[dict[str, str]]:
        """Addresses as they are; a contact's name as its first email address, the closest
        match, refused when two match as well."""
        out: dict[str, dict[str, str]] = {}
        for item in compose.people(value):
            if isinstance(item, dict):
                person = self._person(item)
            elif compose.valid(item.strip()):
                person = {"name": "", "address": item.strip()}
            else:
                person = await self._contact_address(item.strip())
            out.setdefault(person["address"].lower(), person)
        return list(out.values())

    def _person(self, item: dict[str, Any]) -> dict[str, str]:
        """`{name, address}`, as a message gives them, or a contact, as Find Contacts does."""
        address = str(item.get("address") or "").strip()
        if not address and item.get("emails"):
            address = str(item["emails"][0].get("value", "")).strip()
        if not compose.valid(address):
            raise Invalid("{address} isn't an email address", address=repr(address or item))
        return {"name": str(item.get("name") or ""), "address": address}

    async def _contact_address(self, name: str) -> dict[str, str]:
        text = name.lower()
        with self._db():
            rows = await self.contacts.matching(self._book_ids(None), text)
        rows = [r for r in rows if r["data"].get("emails")]
        if not rows:
            raise NotFound("no contact with an email address matches {name}", name=repr(name))
        best = rank(rows[0], text)
        tied = [r for r in rows if rank(r, text) == best]
        if len({r["data"]["emails"][0]["value"].lower() for r in tied}) > 1:
            names = " and ".join(r["data"]["name"] for r in tied[:2])
            raise Invalid("“{name}” matches {names}: give the address", name=name, names=names)
        r = rows[0]
        return {"name": r["data"]["name"], "address": r["data"]["emails"][0]["value"]}

    # ── After sending ────────────────────────────────────────────────────────

    async def _after_sending(
        self,
        a: Account,
        m: EmailMessage,
        replied: dict[str, Any] | None,
        drafted: dict[str, Any] | None,
        cause: Cause | None,
    ) -> tuple[str | None, str]:
        """The copy in Sent, the message replied to marked answered, and the draft deleted.
        Returns the copy's id (once synced) and its folder."""
        async with self._mail_lock(a.id), self._mail_session(a) as session:
            s = self.mail_states.get(a.id)
            if not s.folders:
                s = await self._list_mail_folders(a.id, session)
            sent = s.folder("sent")
            if sent is not None and not _keeps_sent(a) and not a.jmap:  # JMAP's moved it there
                await session.append(sent, m.as_bytes(policy=policy.SMTP), "(\\Seen)")
            if replied is not None and replied["uid"] and not replied.get("answered"):
                f = s.folder(replied["folder"])
                if f is not None:
                    await session.select(f, None, None)
                    await session.store([replied["uid"]], "answered", True)
                    with self._db():
                        await self.mail.merge_many(
                            [{"ref": replied["ref"], "fields": {"answered": True}}]
                        )
                    self._mail_changed(a.id, f.path, "updated", cause)
            if drafted is not None and drafted["account"] == a.id:
                await self._drop_draft(session, s, drafted)
                if (d := s.folder("drafts")) is not None:
                    await self._sync_folder(a.id, session, d, cause)
            if sent is None:
                return None, ""
            ref = await self._index_kept(a.id, session, sent.path, str(m["Message-ID"]), cause)
            return ref, sent.path

    async def _jmap_submit(self, a: Account, m: EmailMessage, to: list[str]) -> list[str]:
        """Sent over JMAP: kept in Drafts while it goes, then moved to Sent."""
        async with self._mail_lock(a.id), self._mail_session(a) as session:
            assert isinstance(session, JmapMail)
            s = self.mail_states.get(a.id)
            if not s.folders:
                s = await self._list_mail_folders(a.id, session)
            sent = s.folder("sent")
            kept = s.folder("drafts") or sent
            if kept is None:
                raise Invalid("The account “{name}” has no Drafts or Sent folder", name=a.name)
            raw = m.as_bytes(policy=policy.SMTP)
            return await session.send(raw, a.email, to, kept, sent)

    async def _drop_elsewhere(
        self, a: Account, drafted: dict[str, Any] | None, cause: Cause | None
    ) -> None:
        """A draft replaced from another account (its From changed) deleted from its own."""
        if drafted is None or drafted["account"] == a.id:
            return
        other = self._mail_account(drafted["account"])
        async with self._mail_lock(other.id), self._mail_session(other) as session:
            s = self.mail_states.get(other.id)
            await self._drop_draft(session, s, drafted)
            if (d := s.folder("drafts")) is not None:
                await self._sync_folder(other.id, session, d, cause)

    async def _drop_draft(self, session: Connection, s: Any, row: dict[str, Any]) -> None:
        f = s.folder(row["folder"])
        if f is None or not row["uid"]:
            return
        await session.select(f, None, None)
        await session.expunge([row["uid"]])

    async def _index_kept(
        self, account: str, session: Connection, path: str, message_id: str, cause: Cause | None
    ) -> str | None:
        """A folder synced so a message just put there is in the index; its id."""
        f = self.mail_states.get(account).folder(path)
        if f is None:
            return None
        await self._sync_folder(account, session, f, cause)
        with self._db():
            return await self.mail.with_message_id(account, path, message_id)
