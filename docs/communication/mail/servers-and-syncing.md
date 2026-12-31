# Servers and syncing

> Status: **Implemented** (v0.2). Planned: the folders' switches in Preferences. In the engine: `engine/jig/mail/`, `accounts/mail.py`, `accounts/jmap.py`, `accounts/autoconfig.py`.

This page covers how JIG reaches an account's mail: its servers and how they're found, the folders, the messages in the index and how they're listed, counted and searched, the loop that keeps them in step with the server, and JMAP, the second way in.

## Accounts and servers

An account used for **mail** ([accounts.md](../accounts.md#what-an-account-has)) has an IMAP address and an SMTP address, or a JMAP one in place of both.

- **Addresses are URLs**, as its CalDAV and CardDAV ones are:
  - `imaps://imap.example.com` (port 993, TLS from the start) or `imap://imap.example.com` (143, STARTTLS).
  - `smtps://smtp.example.com` (465) or `smtp://smtp.example.com` (587, STARTTLS).
  - A port given in the address wins.
  - A server that won't start TLS is refused before the password is sent. The exception is a server on the engine's own host (`localhost` or a loopback address), such as a bridge like Proton Mail Bridge. There TLS is used if it's offered, and its certificate, the bridge's own, isn't checked.
  - A JMAP address is `https://`. It's either the server's, whose session is found at `/.well-known/jmap`, or the session's own (Fastmail's `https://api.fastmail.com/jmap/session`). `http://` is allowed only on the engine's own host.
  - An account with a JMAP address uses it for mail, and its IMAP and SMTP addresses are left unused ([JMAP](#jmap)).
- **Found from the email address** when the account is added:
  - Google's and Microsoft's servers are fixed.
  - A Standard account's come from the table of services (iCloud, and Fastmail, whose JMAP address is filled in too).
  - Else from the domain's own `autoconfig.<domain>/mail/config-v1.1.xml`.
  - Else from its `/.well-known/autoconfig/` address.
  - Else from Thunderbird's ISPDB (`autoconfig.thunderbird.net`). It's asked only the domain, and learns only that, as when Thunderbird asks.
  - The first server each source lists over TLS is taken. What isn't found is left empty, and the account's card opens on it.
- **Signing in** uses the account's own sign-in:
  - A Standard account's username and password (one password for every protocol).
  - An OAuth account uses SASL's XOAUTH2, with Google's `https://mail.google.com/` scope, or Microsoft's `IMAP.AccessAsUser.All` and `SMTP.Send`.
  - Turning Mail on adds a use, so an OAuth account signs out until the user agrees to it ([accounts.md](../accounts.md#oauth)).
  - A Microsoft account's mail has a token of its own, for `outlook.office.com`. Its calendars and contacts have a separate one, for Microsoft Graph ([accounts.md](../accounts.md#microsoft-graph)).
- **Test Account** also signs in to IMAP and counts the folders, and signs in to SMTP, sending nothing. Over JMAP it counts the mailboxes. It says, for example, *Connected: 2 calendars, 1 address book and 14 folders.* Its node gives the count as Folders. The engine's side is `accounts/mail.py` (`aioimaplib` and `aiosmtplib`), `accounts/jmap.py` and `accounts/autoconfig.py`.

## Folders

An account's folders are the ones its server lists. Their names are decoded from IMAP's modified UTF-7. Each has a **role** where the server gives one (RFC 6154's special uses, else the usual names): **Inbox**, Drafts, Sent, Archive, Junk and Trash. The roles are how Archive, Delete and sending find their folder.

- **Synced folders** are the ones kept in the index. At first that's every folder except:
  - Gmail's *All Mail* and *Important*, which repeat the others.
  - Folders that hold only folders (`\Noselect`).
- **Planned:** Preferences › Connections › Accounts lists the folders under **Folders in JIG**, with a switch each, as calendars are. One switched off is still listed in the Mail editor, and synced while it's shown.
- **Kept** per account in `data/mail/<account>.json`:
  - Its folders, their roles, and which are synced.
  - Each folder's sync state: UIDVALIDITY, the highest UID and MODSEQ seen, when it was synced, and what went wrong.
  - What the server can do, and when its folders were last listed (every hour).
  - The changes still to send (Not Synced).

## Messages

A message is a record in `system`'s `mail` table (chats' messages are in `message`), indexed by folder and date. It holds what the server gives, without the body:

- its account and folder, IMAP UID and Message-ID;
- its thread (from References and In-Reply-To);
- From, To, Cc, Reply-To, Subject, Date, when it arrived, and its size;
- its flags: read, flagged, answered, draft, and the server's keywords;
- its attachments' names, types and sizes.

Its id is JIG's own, and it's kept while the message is moved in JIG. A message moved by another app comes back as a new message. Once a message's body has been read, the first 20,000 characters of its text are kept with it too, for search.

- **Its body** is fetched when it's opened or Get Message asks for it. It's fetched with `BODY.PEEK`, so it isn't marked read. It's kept in `cache/mail/`, up to 500 MB: the least lately read go first, and one that's gone is fetched again. It's read with Python's `email`, with its default policy (RFC 2047 names, charsets, MIME parts). From it come:
  - the text: the `text/plain` part, else text made from the HTML, its lines ending in `\n`;
  - the HTML part, when asked for, and whether it has any HTML and pictures from the web;
  - the attachments' names, types, sizes and content ids;
  - every header as it came.
- **Its HTML as a page** for the Mail editor's frame (`mail/page.py`):
  - its `cid:` pictures are put in it as `data:` addresses (not SVG);
  - every `<meta http-equiv>` (a refresh among them) and every `<link>` is taken out;
  - links' names aren't looked up before they're opened (`x-dns-prefetch-control`);
  - links open in a new tab without a referrer;
  - it's sent with a policy under which nothing runs and nothing loads but its own pictures and styles, and pictures from the web only when asked ([deployment/access.md](../../architecture/deployment/access.md#access)).
- **Listed** newest first.
  - The database orders by reading every message it finds. So a folder's newest are read in spans of time back from now: a week, eight weeks, a year, ten years, then all. The first page of a folder of 50,000 comes in 0.05 s.
  - The next page asks for messages before the last one's date.
  - Each span starts where the last one ended, so a filter that matches almost nothing reads the folder once: under a second for 50,000.
  - Words to match (From, To, Subject, text) keep the database from using an index at all. So they skip the spans and read the table once.
  - A thread is read through an index of its own. Address is read through an index of each message's addresses (from, to and copied), so a contact's mail reads only theirs. An index made before these is given them once.
- **Counted** by the database as messages are added, changed, moved and removed. Each folder has a `mail_count` record, its messages and unread, kept by an event on the `mail` table. So List Mail Folders takes a millisecond rather than 1.8 s for 50,000. An index made before these is counted once.
- **Search** matches the index (From, To, Subject, folder, dates, flags, attachments, thread) and the bodies already fetched. Text is asked of the server too (IMAP's `UID SEARCH TEXT`, JMAP's `text` filter), in the folder given or in each synced one, and the messages it finds are given with the index's. When the server can't be reached, the index's matches are given.

## Syncing

Syncing is a loop in the engine, as the calendars' is ([calendar/syncing.md](../calendar/syncing.md)).

- **The Inbox is watched** with IMAP IDLE, an open connection per account. It's renewed every 25 minutes, and opened again a minute after it fails. So new mail is seen in seconds. Without IDLE, the Inbox syncs each minute.
- **The other synced folders** sync every five minutes, with Sync Mail, and when a Mail editor shows them. An account's folders sync on one connection, and only one sync of an account runs at a time.
- **Each sync** asks for:
  - messages past the highest UID seen, newest first, in batches, so a first sync of a big folder fills the list from the top;
  - flags changed since the last MODSEQ (CONDSTORE and QRESYNC, RFC 7162), else every message's flags;
  - what's gone (QRESYNC's `VANISHED`, else the UIDs compared).

  A folder whose UIDVALIDITY changed is indexed again.
- **A change in JIG goes at once.** Flags go with `UID STORE`. A move goes with `UID MOVE` (RFC 6851), else `UID COPY` and expunge. The index changes once the server has. A moved message keeps its id: its new UID is the one UIDPLUS's `COPYUID` gives, else it's found by Message-ID when its folder next syncs.
- **Not Synced:** when the server can't be reached, the change is made in the index, and the message is marked *Not Synced* (`synced: false`). The change is kept in the account's file and sent as the next sync starts.
  - A change the server then refuses (its message or folder is gone) is dropped and logged, and undone in the index. The message goes back in its folder. Some changes may have gone before the refusal, so the folder's flags and the messages past the one deleted are read from the server again with its next sync (over JMAP, every folder's).
  - A folder gone from the server keeps its Not Synced messages until their changes are sent.
  - Flags have no conflicts: the last change wins, as IMAP has it.
- **What arrives is handed to aioimaplib a few kilobytes at a time.** aioimaplib takes each line one call deeper, so a big MOVE's or QRESYNC's answer, a thousand short lines in one read, would otherwise run out of stack.
- **What goes wrong** is kept on the account (it couldn't connect or sign in) or on the folder. List Mail Folders gives it, it's logged once, and it's tried again when due. A server that can't be reached is held back from the log for a while, in case every sync fails together, when the status bar says once that JIG appears to be [offline](../../editors/window/status-bar.md#offline).
- **Removing the account**, or turning its Mail off, removes its index, its bodies in the cache and its file.

## JMAP

An account with a JMAP address keeps its mail in the same index, with the same operations, nodes and editor. `mail/jmap.py` answers what the operations ask of an IMAP connection, and syncing is `operations/mail_jmap.py`'s.

- **Signing in:** the account's username and password, over HTTP Basic. A password the server refuses that way is tried once as a bearer token, so a Fastmail API token works as the password. Google and Microsoft have no JMAP.
- **Folders are mailboxes.** Each one's id is its path, so a rename keeps it. Its name is its names from the top joined by `/`, and its role is JMAP's own. All Mail and Important aren't synced, as over IMAP. A message's `uid` is its Email's id, which it keeps as it moves. An Email in two mailboxes is a message in each, as a message Gmail labels twice is over IMAP.
- **Syncing:** JMAP keeps one state for all of an account's Emails. Each sync asks what changed since that state (`Email/changes`) and applies it to every folder indexed. An Email made, changed or moved is read again, and its messages are added, changed or removed by the mailboxes it's in now.
  - A folder not yet indexed is read whole, newest first, in batches. The state is taken first, so nothing that changes meanwhile is missed.
  - When the server can't say what changed (`cannotCalculateChanges`), each folder is read whole and compared.
- **Push:** where the session has an event source, it's watched on a connection of its own, as IDLE is. The account is synced when it says Emails changed, and its folders are listed again when mailboxes did. It's opened again every 25 minutes, and a minute after it fails. Without one, the Inbox syncs each minute.
- **Changes:** keywords (`$seen`, `$flagged`, `$answered`) and mailboxes are set with `Email/set`. Deleted for good is destroyed, or taken out of the Trash where the Email is in another mailbox too. Folders are made, renamed and deleted (with their messages) by `Mailbox/set`.
- **Sending:** the message JIG made is uploaded and imported into Drafts. Then it's sent with `EmailSubmission/set`, from the identity with the account's address, its envelope To, Cc and Bcc. Once sent, it's moved to Sent (the server takes Bcc out of what it delivers). Recipients the server refuses are left out, and it's sent to the rest; they're given as Refused. Refusing them all is an error. A draft is imported into Drafts with `$draft` and `$seen`.

It's tested against `tests/jmap_server.py`, a small server that answers as RFC 8621 has it. Stalwart and Fastmail are the servers it's for.
