# Mail

> Status: **Implemented** (v0.2): accounts' mail servers, found and signed in to; folders, the index, syncing with IDLE, and search; flags, moves, deleting and folders; sending and drafts; the Mail received trigger; the Mail editor; JMAP; and the index at scale. Planned: the folders' switches in Preferences, and a name shown with the From address.

JIG reads and sends the user's mail through their [accounts](../accounts.md). It speaks IMAP (RFC 9051, and IMAP4rev1's RFC 3501) for reading and SMTP submission (RFC 6409) for sending. Gmail and Microsoft 365 sign in with OAuth. JMAP (RFC 8620 and 8621) is a second way in, in place of both.

**The server is where mail lives.** JIG keeps an **index** of the messages in the folders it syncs: their headers and flags, so lists, searches and the trigger are quick. It fetches a message's body when it's opened, and keeps it in the cache. There are no folders only in JIG. What JIG keeps is a copy it can make again, so backups and packages don't carry it, and Delete Everything removes it.

The mail nodes let agents use mail as tools, behind approvals. A new-mail trigger starts workflows when mail comes. The editor that shows mail is [editors/mail.md](../../editors/mail.md).

## Its pages

- [Servers and syncing](servers-and-syncing.md): an account's mail servers, the folders and their roles, the messages in the index, how they're listed, counted and searched, the sync loop, and JMAP.
- [Changing and sending](changing-and-sending.md): flags, moves, deleting and folders, sending, replies and drafts, the new-mail trigger, agents and mail, and the operations and nodes.

Where mail departs from Thunderbird, and the questions still open, are below.

## Departures from Thunderbird

Blender has no mail, so this follows Thunderbird ([editors/mail.md](../../editors/mail.md)).

| Behaviour | Thunderbird | JIG | Why |
|---|---|---|---|
| What's kept | Every message, downloaded for use offline | The server's headers and flags, and the messages opened | Mail lives where the user's other apps see it; JIG's copy can be made again |
| Local Folders | Folders kept only on this computer | None | As above |
| Filters | Message filters per account | Automations with the Mail received trigger | Triggers are how JIG starts runs |
| Composing | HTML by default | Plain text; HTML from workflows | Nothing to make HTML from in the engine, and plain text is what agents write |

## Open questions

- **Conversations:** messages shown by thread, as Gmail does and Thunderbird can.
- **Signed and encrypted mail**, OpenPGP and S/MIME.
- **Invitations** (iMIP), with the calendar's ([calendar/](../calendar/README.md#open-questions)).
- **Marking a message's text as from outside** when a model reads it, beyond approvals.
- **An account per project** ([accounts.md](../accounts.md#open-questions)).
