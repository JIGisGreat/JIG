"""Address books and their contacts (docs/communication/contacts.md): address books as files
(`books.py`), contacts as records in the database (`records.py`) kept as vCard has them, read
line by line (`vcard.py`) and to and from what JIG shows (`fields.py`)."""

from . import fields, vcard
from .books import KINDS, AddressBook, AddressBookStore
from .records import ContactStore, contact_json
from .vcard import CardError

__all__ = [
    "KINDS",
    "AddressBook",
    "AddressBookStore",
    "CardError",
    "ContactStore",
    "contact_json",
    "fields",
    "vcard",
]
