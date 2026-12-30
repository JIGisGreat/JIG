"""Address books (docs/communication/contacts.md#address-books): a name, a colour, an icon and
where its contacts come from, local or an account's over CardDAV. One file each,
`data/contacts/<id>.json`, key `addressbook:<id>`, kept as calendars are (`Store`); their
contacts are records in the database (`records.py`)."""

from __future__ import annotations

import time
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from ..calendar.calendars import Store, new_id
from ..document import THEME_COLOUR
from ..messages import msg
from ..storage import ID_PATTERN
from .fields import VERSIONS

# How often an account's address book is synced, in minutes, unless set; and the least.
SYNC, LEAST_SYNC = 15, 5

Kind = Literal["local", "account"]
KINDS: dict[str, str] = {"local": msg("Local"), "account": msg("Account")}


class AddressBook(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = "Contacts"
    colour: str | None = Field(default=None, pattern=THEME_COLOUR)
    icon: str | None = None
    kind: Kind = "local"
    # An account's address book: the account's id, its address on the server, how often it's
    # synced (minutes), whether the server lets it be changed, the sync token it last gave, and
    # contacts deleted in JIG still to delete there (each `{href, etag, name, ref}`).
    account: str | None = None
    url: str | None = None
    refresh: int = Field(default=SYNC, ge=LEAST_SYNC)
    writable: bool = True
    sync_token: str | None = None
    deleted: list[dict[str, Any]] = Field(default_factory=list)
    # Contacts on the server left out for their size, each href's ETag then: not fetched again
    # until it changes.
    too_big: dict[str, str] = Field(default_factory=dict)
    # The vCard version its new contacts are written in: the one its server's contacts have.
    version: str = "3.0"
    # Its last sync: when, and what went wrong.
    fetched: float | None = None
    error: str | None = None
    error_said: dict[str, Any] | None = None  # its message, translated where it's shown
    created: float = Field(default_factory=time.time)
    updated: float = Field(default_factory=time.time)

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise ValueError(f"invalid address book id {v!r}")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return " ".join(v.split()) or "Contacts"

    @field_validator("colour", "icon", "url", "account", mode="before")
    @classmethod
    def _none(cls, v: Any) -> Any:
        return v.strip() or None if isinstance(v, str) else v

    @field_validator("version")
    @classmethod
    def _version(cls, v: str) -> str:
        if v not in VERSIONS:
            raise ValueError(f"a vCard's version is 3.0 or 4.0, not {v!r}")
        return v

    @property
    def key(self) -> str:
        return f"addressbook:{self.id}"

    @property
    def read_only(self) -> bool:
        """An account's address book its server lets only be read."""
        return self.kind == "account" and not self.writable

    def dump(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)


class AddressBookStore(Store[AddressBook]):
    """The address books."""

    model = AddressBook
    kinds = KINDS
    prefix = "addressbook:"
    what = "address book"
