"""Accounts (docs/communication/accounts.md): the user's accounts on other services, each with
its kind, what it's used for, its servers and how it signs in, saved in `settings.json` under
`accounts`, beside the model connections, as they are.

A password or a client secret is never here: only the name of the environment variable holding
it, as a connection's key is. An OAuth account's refresh token is kept under `account_tokens`,
sealed with the account's data key as the secret variables are
(docs/architecture/sign-in/secrets.md#secrets), or plain while there's no account to seal with;
never in the environment, where programs and nodes would see it. An account's id is made once from
its first name and kept through renames."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ..messages import Said, msg
from ..sealed import Locked, Sealed, Sealing
from ..storage import read_json, write_json
from .jmap import session_url
from .mail import MailError, server

VARIABLE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# What an account can be used for.
USES = ("calendars", "contacts", "mail")


@dataclass(frozen=True)
class Kind:
    label: str
    # Signs in with OAuth (`oauth.py`), else a username and password.
    oauth: bool
    # What it can be used for, among `USES`.
    uses: tuple[str, ...]
    # Its password's usual variable's ending, after the account's id.
    hint: str
    # Its calendars and contacts are reached through Microsoft Graph, not at CalDAV and CardDAV
    # addresses.
    graph: bool = False


KINDS: dict[str, Kind] = {
    "standard": Kind(
        msg("Standard"),
        False,
        USES,
        msg(
            "Any server with CalDAV and CardDAV, IMAP and SMTP or JMAP: Nextcloud, Radicale, "
            "Baïkal, Fastmail, iCloud, Stalwart, a mail server of your own."
        ),
    ),
    "google": Kind(
        "Google", True, USES, msg("Google Calendar, Contacts and Gmail, through your own client.")
    ),
    "microsoft": Kind(
        "Microsoft",
        True,
        USES,
        msg(
            "Outlook and Microsoft 365: mail, calendars, contacts and To Do, through your own "
            "client."
        ),
        graph=True,
    ),
}


class InvalidAccount(Said, ValueError):
    pass


@dataclass(frozen=True)
class Account:
    id: str
    name: str
    kind: str
    email: str = ""
    # What it's used for, among its kind's.
    uses: tuple[str, ...] = ()
    # Each protocol's address; empty when it has none.
    caldav: str = ""
    carddav: str = ""
    # Mail's servers, as URLs: imaps:// or imap:// (STARTTLS), smtps:// or smtp:// (STARTTLS).
    imap: str = ""
    smtp: str = ""
    # Or JMAP's, used in place of both when it's given: https://host, or its session's URL.
    jmap: str = ""
    # A Standard account's username (empty for its email address) and its password's variable.
    username: str = ""
    password: str = ""
    # An OAuth account's client id, and its secret's variable where the service wants one.
    client_id: str = ""
    client_secret: str = ""
    # Its calendars on the server the user chose not to show in JIG, each `{url, name}`, with
    # `what` "tasks" for a calendar's tasks rather than its events.
    left_out: tuple[dict[str, str], ...] = ()

    @property
    def oauth(self) -> bool:
        return KINDS[self.kind].oauth

    def login(self) -> str:
        return self.username or self.email


# What `change` takes.
FIELDS = (
    "name",
    "email",
    "uses",
    "caldav",
    "carddav",
    "imap",
    "smtp",
    "jmap",
    "username",
    "password",
    "client_id",
    "client_secret",
)
TEXT = tuple(f for f in FIELDS if f != "uses")


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "account"


def variable_for(id: str, what: str) -> str:
    """The usual variable for an account's password or client secret: `WORK_PASSWORD`."""
    return f"{re.sub(r'[^A-Z0-9]+', '_', id.upper()).strip('_')}_{what}"


def _url(text: str) -> bool:
    """An address a server can be reached at: http or https, a host, and a port if any."""
    try:
        parts = urlsplit(text)
        _ = parts.port  # raises for a port that isn't one
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.hostname) and " " not in text


def _valid(a: Account) -> Account:
    kind = KINDS.get(a.kind)
    if kind is None:
        raise InvalidAccount(
            "unknown kind of account {kind}: they're {kinds}",
            kind=repr(a.kind),
            kinds=", ".join(KINDS),
        )
    if not a.name.strip():
        raise InvalidAccount("give the account a name")
    if a.email.strip() and not EMAIL.match(a.email.strip()):
        raise InvalidAccount("“{email}” isn't an email address", email=a.email)
    wrong = [u for u in a.uses if u not in kind.uses]
    if wrong:
        if not kind.uses:
            raise InvalidAccount(
                "a {label} account can't be used for anything yet", label=kind.label
            )
        raise InvalidAccount(
            "a {label} account can't be used for {wrong}: it can for {can}",
            label=kind.label,
            wrong=wrong[0],
            can=", ".join(kind.uses),
        )
    for f in ("caldav", "carddav"):
        url = getattr(a, f).strip()
        if url and kind.graph:
            # Its token is Graph's, and goes nowhere else.
            raise InvalidAccount(
                "a {label} account's calendars and contacts are reached through Microsoft Graph, "
                "not a {field} address",
                label=kind.label,
                field=f,
            )
        if url and not _url(url):
            raise InvalidAccount(
                "the {field} address is a URL, such as https://dav.example.com/", field=f
            )
    for f in ("imap", "smtp"):
        url = getattr(a, f).strip()
        if url:
            try:
                server(url, f)
            except MailError as e:
                raise InvalidAccount(str(e)) from e
    if a.jmap.strip():
        try:
            session_url(a.jmap)
        except MailError as e:
            raise InvalidAccount(str(e)) from e
    for f in ("password", "client_secret"):
        name = getattr(a, f).strip()
        if name and not VARIABLE.match(name):
            raise InvalidAccount(
                "the {field} is the name of an environment variable: letters, digits and "
                "underscores, not starting with a digit",
                field=f.replace("_", " "),
            )
    return replace(
        a,
        uses=tuple(u for u in USES if u in a.uses),
        **{f: getattr(a, f).strip() for f in TEXT},
    )


class Accounts:
    def __init__(self, file: Path, sealer: Sealing):
        self.file = file
        self.sealer = sealer
        self.tokens = Sealed(file, "account_tokens", "account", sealer)
        self.items: list[Account] = []
        self.load()

    def key(self) -> bytes | None:
        return self.sealer.key

    def sealing(self) -> bool:
        return self.sealer.sealing()

    def load(self) -> None:
        self.items = []
        stored = read_json(self.file).get("accounts")
        for a in stored if isinstance(stored, list) else []:
            try:
                fixed = {"uses": tuple(a.get("uses", ())), "left_out": tuple(a.get("left_out", ()))}
                if a.get("kind") in KINDS and KINDS[a["kind"]].graph:
                    fixed |= {"caldav": "", "carddav": ""}  # typed before Graph: not used
                self.items.append(_valid(Account(**{**a, **fixed})))
            except (TypeError, AttributeError, InvalidAccount):
                continue  # one written by a later JIG, or by hand: left out, not fatal

    def _save(self) -> None:
        data = read_json(self.file)
        data["accounts"] = [
            {**asdict(a), "uses": list(a.uses), "left_out": list(a.left_out)} for a in self.items
        ]
        self.tokens.keep(data, (a.id for a in self.items))
        write_json(self.file, data)

    def reset(self) -> None:
        """None at all, as on a first start."""
        data = read_json(self.file)
        data.pop("accounts", None)
        data.pop("account_tokens", None)
        write_json(self.file, data)
        self.load()

    def get(self, id: str) -> Account:
        found = next((a for a in self.items if a.id == id), None)
        if found is None:
            raise LookupError(f"There's no account {id!r}")
        return found

    def free_id(self, name: str) -> str:
        """The id an account named `name` would be given."""
        taken = {a.id for a in self.items}
        base = slug(name)
        id, n = base, 2
        while id in taken:
            id, n = f"{base}-{n}", n + 1
        return id

    def add(self, made: Account) -> Account:
        made = _valid(replace(made, id=self.free_id(made.name)))
        self.items.append(made)
        self._save()
        return made

    def change(self, id: str, changes: Mapping[str, Any]) -> Account:
        """Set fields of an account (`FIELDS`). Its id and kind stay."""
        wrong = sorted(set(changes) - set(FIELDS))
        if wrong:
            raise InvalidAccount(
                "an account has no field {wrong}: it has {fields}",
                wrong=repr(wrong[0]),
                fields=", ".join(FIELDS),
            )
        fields = {k: ("" if v is None else v) for k, v in changes.items()}
        for k in TEXT:
            if k in fields and not isinstance(fields[k], str):
                raise InvalidAccount("{field} is text", field=k)
        if "uses" in fields:
            uses = fields["uses"]
            if not isinstance(uses, list | tuple) or not all(isinstance(u, str) for u in uses):
                raise InvalidAccount("uses is a list, among {uses}", uses=", ".join(USES))
            fields["uses"] = tuple(uses)
        now = _valid(replace(self.get(id), **fields))
        self.items = [now if a.id == id else a for a in self.items]
        self._save()
        return now

    def leave_out(self, id: str, url: str, name: str, out: bool = True, what: str = "") -> None:
        """A calendar on its server left out of JIG, or with `out` False shown again; with `what`
        "tasks", its tasks' list rather than its events'."""
        a = self.get(id)
        kept = tuple(x for x in a.left_out if (x.get("url"), x.get("what", "")) != (url, what))
        entry = {"url": url, "name": name, **({"what": what} if what else {})}
        now = replace(a, left_out=(*kept, entry) if out else kept)
        self.items = [now if x.id == id else x for x in self.items]
        self._save()

    def remove(self, id: str) -> Account:
        gone = self.get(id)
        self.items = [a for a in self.items if a.id != id]
        self._save()
        return gone

    # ── Refresh tokens ───────────────────────────────────────────────────────

    def has_token(self, id: str) -> bool:
        return self.tokens.has(id)

    def token_locked(self, id: str) -> bool:
        """Sealed, and the password hasn't opened the secrets since the engine started."""
        return self.tokens.locked(id)

    def token(self, id: str) -> str | None:
        """Its refresh token; None when it has none, or the key doesn't open it."""
        return self.tokens.get(id)

    def set_token(self, id: str, value: str) -> None:
        try:
            self.tokens.set(id, value)
        except Locked as e:
            raise InvalidAccount("The secrets are locked: sign in to JIG again first") from e

    def drop_token(self, id: str) -> None:
        self.tokens.drop(id)

    def reseal(self, old: bytes, new: bytes) -> None:
        """A new data key: every token sealed again with it. One the old key doesn't open is
        forgotten, to sign in again."""
        self.tokens.reseal(old, new)
