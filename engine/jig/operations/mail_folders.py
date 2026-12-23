"""Mail folders made, renamed and deleted on the account's server
(docs/communication/mail/changing-and-sending.md#changing-mail), then listed again. A rename carries
what's in the folder and the folders inside it, in the index too, keeping each one's sync state; the
Inbox can't be renamed or deleted."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from ..accounts import Account, MailError
from ..mail import Folder, MailState, utf7
from ..mail.jmap import Connection, JmapMail
from .base import Cause, Invalid, NotFound, OperationsBase


def _renamed(path: str, old: str, new: str, delimiter: str) -> str:
    """A path under a folder renamed, the folder's part changed."""
    if path == old:
        return new
    if delimiter and path.startswith(old + delimiter):
        return new + path[len(old) :]
    return path


class MailFolderOps(OperationsBase):
    @asynccontextmanager
    async def _mail_session(self, a: Account) -> AsyncIterator[Connection]:
        """A connection to the account's server, for a change; what goes wrong is Invalid."""
        try:
            session = await self._mail_open(a)
        except MailError as e:
            raise Invalid(str(e)) from e
        try:
            yield session
        except MailError as e:
            raise Invalid(str(e)) from e
        finally:
            await session.close()

    def _changeable(self, s: MailState, ref: str) -> Folder:
        f = s.folder(ref)
        if f is None:
            raise NotFound("no folder {ref}", ref=repr(ref))
        if f.role == "inbox":
            raise Invalid("The Inbox can't be renamed or deleted")
        return f

    def _folder_name(self, name: str, delimiter: str) -> str:
        name = name.strip()
        if not name:
            raise Invalid("give the folder a name")
        if delimiter and delimiter in name:
            raise Invalid(
                "a folder's name can't have {delimiter} in it: give its Parent", delimiter=delimiter
            )
        return utf7.encode(name)

    async def create_folder(
        self, account: str, name: str, parent: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Make a folder in an account's mail, inside `parent` (by its path, name or role) or
        at the top. Returns the folder, as List Mail Folders gives it."""
        a = self._mail_account(account)
        async with self._mail_lock(a.id), self._mail_session(a) as session:
            s = self.mail_states.get(a.id)
            if not s.folders:
                s = await self._list_mail_folders(a.id, session)
            inside = s.folder(parent) if parent.strip() else None
            if parent.strip() and inside is None:
                raise NotFound("no folder {parent}", parent=repr(parent))
            if isinstance(session, JmapMail):
                path = await self._jmap_make(session, s, inside, name)
                s = await self._list_mail_folders(a.id, session)
                made = s.folder(path)
                if made is None:
                    raise NotFound(
                        "the server didn't list {name} once it was made", name=repr(name)
                    )
                self._done(f"Made the mail folder “{made.full}” in “{a.name}”", cause)
                return await self._listed_folder(a.id, made.path)
            delimiter = (
                inside.delimiter if inside else (s.folders[0].delimiter if s.folders else "/")
            )
            path = (inside.path + delimiter if inside else "") + self._folder_name(name, delimiter)
            if s.folder(path) is not None:
                raise Invalid("There's a folder “{folder}” already", folder=utf7.decode(path))
            await session.create(path)
            s = await self._list_mail_folders(a.id, session)
        made = s.folder(path)
        if made is None:  # the server took it, but lists it otherwise
            raise NotFound("the server didn't list {path} once it was made", path=repr(path))
        self._done(f"Made the mail folder “{made.full}” in “{a.name}”", cause)
        return await self._listed_folder(a.id, made.path)

    async def rename_folder(
        self, account: str, folder: str, name: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Rename a folder (by its path, name or role), keeping it where it is, with what's in
        it and the folders inside it. Returns the folder, as List Mail Folders gives it."""
        a = self._mail_account(account)
        async with self._mail_lock(a.id), self._mail_session(a) as session:
            s = self.mail_states.get(a.id)
            f = self._changeable(s, folder)
            if isinstance(session, JmapMail):  # its id, the path, stays
                full = await self._jmap_rename(session, s, f, name)
                await self._list_mail_folders(a.id, session)
                self._done(f"Renamed the mail folder “{f.full}” to “{full}”", cause)
                self._mail_changed(a.id, f.path, "updated", cause)
                return await self._listed_folder(a.id, f.path)
            d = f.delimiter
            above = f.path.rsplit(d, 1)[0] + d if d and d in f.path else ""
            new = above + self._folder_name(name, d)
            if new == f.path:
                return await self._listed_folder(a.id, f.path)
            if s.folder(new) is not None:
                raise Invalid("There's a folder “{folder}” already", folder=utf7.decode(new))
            await session.rename(f.path, new)
            with self._db():
                rows = await self.mail.under(a.id, f.path, d)
                await self.mail.merge_many(
                    [
                        {
                            "ref": r["ref"],
                            "fields": {"folder": _renamed(r["folder"], f.path, new, d)},
                        }
                        for r in rows
                    ]
                )
            s = self.mail_states.get(a.id)
            s.folders = [
                x.model_copy(update={"path": _renamed(x.path, f.path, new, d)}) for x in s.folders
            ]
            for p in s.pending:
                p.folder = _renamed(p.folder, f.path, new, d)
                p.to = _renamed(p.to, f.path, new, d) if p.to else None
            self.mail_states.save(s)
            await self._list_mail_folders(a.id, session)
        self._done(f"Renamed the mail folder “{f.full}” to “{utf7.decode(new)}”", cause)
        self._mail_changed(a.id, new, "updated", cause)
        return await self._listed_folder(a.id, new)

    async def _jmap_make(
        self, session: JmapMail, s: MailState, inside: Folder | None, name: str
    ) -> str:
        name = name.strip()
        if not name:
            raise Invalid("give the folder a name")
        full = f"{inside.full}/{name}" if inside else name
        if s.folder(full) is not None:
            raise Invalid("There's a folder “{folder}” already", folder=full)
        return await session.make(name, inside)

    async def _jmap_rename(self, session: JmapMail, s: MailState, f: Folder, name: str) -> str:
        name = name.strip()
        if not name:
            raise Invalid("give the folder a name")
        full = f.full.rsplit("/", 1)[0] + "/" + name if "/" in f.full else name
        if full != f.full and s.folder(full) is not None:
            raise Invalid("There's a folder “{folder}” already", folder=full)
        if name != f.name:
            await session.rename_to(f, name)
        return full

    async def delete_folder(
        self, account: str, folder: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Delete a folder (by its path, name or role) and the messages in it, on the server.
        Returns its name and how many messages the index had in it."""
        a = self._mail_account(account)
        async with self._mail_lock(a.id), self._mail_session(a) as session:
            f = self._changeable(self.mail_states.get(a.id), folder)
            with self._db():
                held = (await self.mail.counts(a.id)).get(f.path, {}).get("messages", 0)
            await session.delete(f.path)
            await self._list_mail_folders(a.id, session)
        self._done(f"Deleted the mail folder “{f.full}” from “{a.name}”", cause)
        self._mail_changed(a.id, f.path, "deleted", cause)
        return {"deleted": f.full, "messages": held}
