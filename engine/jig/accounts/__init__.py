"""Accounts on other services (docs/communication/accounts.md): `records.py` the accounts saved in
`settings.json` and their sealed refresh tokens, `oauth.py` signing in to Google and Microsoft,
`dav.py` finding servers and listing CalDAV calendars and CardDAV address books, `syncing.py` the
adapter calendars, task lists and address books are synced through, `graph.py` Microsoft Graph,
with Outlook's calendars in `graph_calendars.py` (their events as iCalendar in `graph_events.py`,
their repeats in `graph_recurrence.py`), its contacts in `graph_contacts.py` (as vCard in
`graph_cards.py`) and To Do's lists in `graph_tasks.py` (as VTODO in `graph_todo.py`), both by
`graph_delta.py`'s delta queries, `autoconfig.py` finding IMAP and SMTP servers, `mail.py`
signing in to them, `jmap.py` JMAP's session and calls, and `http.py` the HTTP client they share,
whose `TRANSPORT` tests replace."""

from . import (
    autoconfig,
    graph,
    graph_calendars,
    graph_cards,
    graph_contacts,
    graph_delta,
    graph_events,
    graph_recurrence,
    graph_tasks,
    graph_todo,
    jmap,
    mail,
    syncing,
)
from .dav import Auth, Collection, DavError, collections, discover
from .mail import MailError
from .oauth import SERVICES, OAuthError, Revoked, SignIns, Tokens
from .records import FIELDS, KINDS, USES, Account, Accounts, InvalidAccount, variable_for
from .syncing import Adapter

__all__ = [
    "FIELDS",
    "KINDS",
    "SERVICES",
    "USES",
    "Account",
    "Accounts",
    "Adapter",
    "Auth",
    "Collection",
    "DavError",
    "InvalidAccount",
    "MailError",
    "OAuthError",
    "Revoked",
    "SignIns",
    "Tokens",
    "autoconfig",
    "collections",
    "discover",
    "graph",
    "graph_calendars",
    "graph_cards",
    "graph_contacts",
    "graph_delta",
    "graph_events",
    "graph_recurrence",
    "graph_tasks",
    "graph_todo",
    "jmap",
    "mail",
    "syncing",
    "variable_for",
]
