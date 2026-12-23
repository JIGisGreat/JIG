"""An account's folders and how far each is synced
(docs/communication/mail/servers-and-syncing.md#folders), kept in `data/mail/<account>.json`: what
its server lists, names decoded, each with its role (RFC 6154's special uses, else the usual names),
whether it's synced, and its sync state."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from ..storage import read_json, write_json
from . import utf7
from .imap import Value, text

ROLES = ("inbox", "drafts", "sent", "archive", "junk", "trash")
# RFC 6154's special uses; All and Important are Gmail's folders that repeat the others.
SPECIAL = {
    "\\drafts": "drafts",
    "\\sent": "sent",
    "\\archive": "archive",
    "\\junk": "junk",
    "\\trash": "trash",
    "\\all": "all",
    "\\important": "important",
}
# The usual names, for a server that gives no special uses.
NAMED = {
    "drafts": "drafts",
    "draft": "drafts",
    "sent": "sent",
    "sent items": "sent",
    "sent mail": "sent",
    "sent messages": "sent",
    "archive": "archive",
    "archives": "archive",
    "junk": "junk",
    "junk e-mail": "junk",
    "junk email": "junk",
    "spam": "junk",
    "bulk mail": "junk",
    "trash": "trash",
    "bin": "trash",
    "deleted items": "trash",
    "deleted messages": "trash",
}
# Folders listed but not synced unless the user turns them on.
UNSYNCED = ("all", "important")


class Folder(BaseModel):
    # The name as the server has it (modified UTF-7), which commands use.
    path: str
    # As the user reads it: the whole path, and its last part.
    full: str = ""
    name: str = ""
    delimiter: str = "/"
    role: str | None = None
    # RFC 6154's special use, Gmail's All Mail (`all`) among them, which Archive moves to when
    # there's no Archive folder.
    special: str | None = None
    synced: bool = True
    # A folder that holds only folders (`\Noselect`).
    selectable: bool = True
    # Its sync state: the server's UIDVALIDITY, the highest UID seen, and the highest MODSEQ
    # where the server keeps them (CONDSTORE).
    uidvalidity: int | None = None
    last_uid: int = 0
    modseq: int | None = None
    fetched: float | None = None
    error: str | None = None
    error_said: dict[str, Any] | None = None  # its message, translated where it's shown


class Pending(BaseModel):
    """A change made in JIG that couldn't be sent, Not Synced: sent with the next sync. Where
    the message is on the server (`folder`, `uid`), and what's to change: its flags, the
    folder it moves to, or deleted for good."""

    ref: str
    folder: str
    # IMAP's UID, or JMAP's Email id.
    uid: int | str
    read: bool | None = None
    flagged: bool | None = None
    to: str | None = None
    delete: bool = False


class MailState(BaseModel):
    account: str
    folders: list[Folder] = []
    pending: list[Pending] = []
    # When the server was last asked for its folders, and what it can do.
    listed: float | None = None
    capabilities: list[str] = []
    error: str | None = None
    error_said: dict[str, Any] | None = None  # its message, translated where it's shown
    # Over JMAP, the account's Email state, which a sync asks for the changes since.
    email_state: str | None = None

    def folder(self, ref: str) -> Folder | None:
        """A folder by its path, its name as read, or its role."""
        ref = ref.strip()
        for test in (
            lambda f: f.path == ref,
            lambda f: f.full == ref,
            lambda f: f.role == ref.lower(),
            lambda f: f.full.lower() == ref.lower(),
        ):
            found = next((f for f in self.folders if test(f)), None)
            if found is not None:
                return found
        return None

    def by_role(self, role: str) -> Folder | None:
        return next((f for f in self.folders if f.role == role), None)


def role_of(path: str, flags: list[str], delimiter: str) -> str | None:
    if path.upper() == "INBOX":
        return "inbox"
    for f in flags:
        if f.lower() in SPECIAL:
            return SPECIAL[f.lower()]
    last = utf7.decode(path).split(delimiter)[-1] if delimiter else utf7.decode(path)
    return NAMED.get(last.strip().lower())


def listed(rows: list[list[Value]]) -> list[Folder]:
    """Folders from a LIST response's rows, each `(flags) "delimiter" name`, with their roles;
    a role given twice is kept by the first."""
    out: list[Folder] = []
    seen: set[str] = set()
    for row in rows:
        if len(row) < 4 or row[0] != b"LIST" or not isinstance(row[1], list):
            continue
        flags = [text(f) for f in row[1] if isinstance(f, bytes)]
        delimiter = text(row[2])
        path = text(row[3])
        if not path:
            continue
        role = role_of(path, flags, delimiter)
        special = next((SPECIAL[f.lower()] for f in flags if f.lower() in SPECIAL), None)
        if role in seen:
            role = None
        if role:
            seen.add(role)
        full = "Inbox" if path.upper() == "INBOX" else utf7.decode(path)
        lowered = {f.lower() for f in flags}
        out.append(
            Folder(
                path=path,
                full=full,
                name=full.split(delimiter)[-1] if delimiter else full,
                delimiter=delimiter,
                role=role if role not in UNSYNCED else None,
                special=special,
                synced=role not in UNSYNCED,
                selectable=not ({"\\noselect", "\\nonexistent"} & lowered),
            )
        )
    out.sort(key=lambda f: (f.role != "inbox", f.role is None, f.full.lower()))
    return out


def merged(old: list[Folder], new: list[Folder]) -> list[Folder]:
    """The folders listed again: each one's sync state and the user's choice of syncing it kept
    from before, by its path."""
    was = {f.path: f for f in old}
    out = []
    for f in new:
        before = was.get(f.path)
        if before is None:
            out.append(f)
            continue
        keep = before.model_dump(
            include={"synced", "uidvalidity", "last_uid", "modseq", "fetched", "error"}
        )
        out.append(f.model_copy(update=keep))
    return out


class MailStates:
    """Each account's mail state, a file each; read when asked, as it's small."""

    def __init__(self, folder: Path):
        self.folder = folder

    def _path(self, account: str) -> Path:
        return self.folder / f"{account}.json"

    def get(self, account: str) -> MailState:
        data = read_json(self._path(account))
        try:
            return MailState.model_validate({**data, "account": account})
        except ValidationError:
            return MailState(account=account)

    def save(self, state: MailState) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        write_json(self._path(state.account), state.model_dump())

    def update_folder(self, account: str, path: str, **changes: Any) -> MailState:
        s = self.get(account)
        s.folders = [f.model_copy(update=changes) if f.path == path else f for f in s.folders]
        self.save(s)
        return s

    def accounts(self) -> list[str]:
        if not self.folder.is_dir():
            return []
        return sorted(p.stem for p in self.folder.glob("*.json"))

    def delete(self, account: str) -> None:
        self._path(account).unlink(missing_ok=True)
