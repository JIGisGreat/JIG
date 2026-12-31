# Calendars

> Status: **Implemented** (v0.2).

This page covers what a calendar is, its kinds, and where calendars and their events are kept.

A calendar is a name, a colour, an icon, and where its events come from:

| Kind | Its events | Changed in JIG |
|---|---|---|
| **Local** | Kept only in JIG | Yes |
| **Subscribed** | An iCalendar address (`webcal:` or `https:`), fetched every hour unless set (`refresh`, five minutes at least) | No |
| **An account's** | One of an [account](../accounts.md)'s calendars, synced both ways over [CalDAV](syncing.md) every five minutes unless set (`refresh`) | Yes, where the server allows |

**Calendars are files and events are records.**

- **A calendar** is written by hand, so it's a file, `data/calendars/<id>.json`, key `calendar:<id>`. It holds its colour (the next of eight unless given), its new events' reminders (10 minutes before, unless set) and Remind Me Here. A subscribed calendar's file also holds its address and last fetch (its ETag, when, and what went wrong). An account's holds its account, its address on the server, whether the server lets it change, its sync token, and deletions still to send.
- **Events** pile up, a synced calendar bringing years of them, and are found by date. So they're records in `system`'s `event` table, indexed by calendar and time ([architecture/database/records.md](../../architecture/database/records.md#two-databases)).

A calendar can be in projects, as anything with a key can, and joins the window's project when it's made ([library/projects.md](../../library/projects.md)).

An event created without a calendar goes in the first local one. When there's none, one is made, named *Calendar*, as Google's own calendar is always there.
