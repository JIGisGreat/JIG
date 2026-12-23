"""Communication nodes: accounts on other services, calendars and their events, address books
and their contacts, and mail (docs/communication/)."""

from . import (
    accounts,
    address_books,
    calendars,
    contact_groups,
    contacts,
    events,
    mail,
    mail_changes,
    mail_sending,
)

MODULES = (
    accounts,
    calendars,
    events,
    address_books,
    contacts,
    contact_groups,
    mail,
    mail_changes,
    mail_sending,
)
