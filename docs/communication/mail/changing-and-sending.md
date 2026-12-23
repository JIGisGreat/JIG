# Changing and sending

> Status: **Implemented** (v0.2). Planned: a name shown with the From address. In the engine: `engine/jig/mail/`, `operations/mail_changes.py`, `mail_folders.py`, `mail_sending.py` and `mail_triggers.py`.

This page covers what JIG does to mail: changing flags, moving and deleting messages, and managing folders; sending, replying, forwarding and drafts; the new-mail trigger; what agents may do with mail; and the operations and nodes behind all of it. How mail is found and kept in the index is on [Servers and syncing](servers-and-syncing.md).

## Changing mail

- **Flags:** read or unread, flagged or not. A message that already has the flag asked for isn't changed or counted.
- **Moving:** to any folder, named by its id, name or role.
  - **Archive** moves to the Archive folder. With no Archive, it moves to the folder with RFC 6154's `\All` (Gmail's All Mail, so the message leaves the Inbox). The message is kept in the index there, though that folder isn't synced.
  - **Junk** moves to Junk.
  - **Delete** moves to Trash. Deleting from Trash deletes for good, which the editor asks about first. With no Trash it deletes for good too: `\Deleted` and `UID EXPUNGE`, or without UIDPLUS, `EXPUNGE`, which takes every message marked deleted in the folder, as other apps do.
  - A message just moved whose new UID isn't known yet can't be changed again until its folder syncs.
- **Undo:** each change returns `previous`, the messages' folders and flags before it, which Update Messages takes to put them back. Deleting for good can't be undone.
- **Folders:**
  - Created at the top or in a parent, named as read (encoded to modified UTF-7; the delimiter is refused in a name).
  - Renamed where they are, with their messages and the folders inside, in the index too, keeping their sync state.
  - Deleted with their messages.
  - The Inbox can't be renamed or deleted.
  - The folders are listed again after each change.
- **Save Attachments** writes a message's attachments, or those named, to a folder. Each goes under its own name, with the save nodes' Folder and If Exists ([editors/file-browser/nodes.md](../../editors/file-browser/nodes.md#saving)). It's a side effect, whose output is their paths.
  - **A name is made safe** first, as a download's is ([nodes/web.md](../../nodes/web.md)): any folders in it left out; control characters and invisible ones taken out, bidi overrides among them (so `invoice‮gpj.exe`, which shows as `invoiceexe.jpg`, is saved as `invoicegpj.exe`); what Windows refuses (`<>:"|?*`) made `_`; no dot or space at its start or end; and cut to 200 bytes, its extension kept. Nothing left is `attachment`.
  - **Two of one name** both arrive: the second is numbered (`dup.001.txt`), whatever If Exists says.
  - **One that can't be written** (If Exists is Error and it's there) doesn't stop the rest. Once they're done, it fails saying how many were saved and which wasn't.

## Sending

**Send Mail** sends through the account's SMTP server, or JMAP's submission, From the account's email address. The account is the one given, else the one of the message replied to, forwarded or the draft, else the only account with mail.

- **To, Cc and Bcc** each take:
  - addresses (`Ana <ana@example.com>`), separated by commas;
  - contacts' names, each the closest match of Find Contacts with an email address ([contacts.md](../contacts.md#operations-and-nodes)), refused when two with different addresses match as well;
  - a list: of addresses, of `{name, address}` as messages give them, or of contacts as Find Contacts gives them (linked into the text input, it arrives as its JSON).

  Bcc is in the copy kept, not in what's sent.
- **Text**, and **HTML** when given. The message is `text/plain` in UTF-8. When there's HTML, `text/html` goes beside it as `multipart/alternative`. The editor writes plain text.
- **Attachments** are files' paths, each sent under its own name. A run or an agent can't attach JIG's own files ([sign-in/account.md](../../architecture/sign-in/account.md#operations)).
- **Reply To** a message:
  - sets In-Reply-To and References, and a subject with *Re:*;
  - sends to its sender when To is empty (its Reply-To where it has one; a message of the user's own goes to whom it went to);
  - with Reply All, puts its other recipients in Cc;
  - with Quote on, quotes it below (*On 2026-11-09 09:00, Ana wrote:*, each line with `>`);
  - then marks the message answered.
- **Forward** carries a message as a `message/rfc822` attachment, or inline below Thunderbird's *-------- Forwarded Message --------* with its headers, with *Fwd:*. A message is a reply or a forward, not both.
- **A copy is kept** in the Sent folder, appended and marked read. The exception is a server that keeps one itself: Google's and Microsoft's accounts, and Gmail's and Outlook's servers. Sent is then synced, so Send Mail gives the copy's id.
  - A recipient the server refuses while it takes the rest is given as Refused. Refusing them all is an error.
  - Sent but unable to keep the copy is a warning in the log, not an error.
- **Drafts:** Save Draft appends the message to the Drafts folder (`\Draft` and read), replacing Draft, the one it was made from, and gives its id.
  - Send Mail with a Draft and nothing else sends the draft as it is, dated now. With the rest given, it sends that. Either way the draft is deleted from Drafts.
  - A draft replaced keeps its attachments, except those named in **Drop Attachments**. It keeps its In-Reply-To and References, and once it's sent, the message it replies to is marked answered.
  - A draft of another account (From changed) is deleted from that account's Drafts.
  - The Mail editor saves what's being written this way as it's typed ([editors/mail.md](../../editors/mail.md#writing)).

**Limited per hour.** A run's mail (a workflow's, an automation's or an agent's), and an API token's, reaches at most the account's limit of recipients an hour, 50 unless the user changes it; a message that would pass it is refused. The Mail editor's own, from a signed-in browser, aren't counted ([architecture/safeguards/what-goes-out.md](../../architecture/safeguards/what-goes-out.md#mail)).

The message is made with Python's `email` (`mail/compose.py`), with a Message-ID at the account's domain. A line break or other control character in the subject, a recipient's name or an attachment's name is sent as a space, since a header holds one line. Sending can't be undone. Planned: a name shown with the From address, set on the account.

## The new-mail trigger

**Mail from a machine isn't answered** (RFC 3834). Mail a run, an automation or an agent sends carries `Auto-Submitted: auto-generated` (`auto-replied` when it answers a message), so the other side's responder leaves it alone. The Mail received trigger, in turn, runs for none from the account's own address, none with an `Auto-Submitted` other than `no`, and none with a `Precedence` of `bulk`, `junk` or `list`; a skipped one is said in Info. Two automations answering each other's mail are still stopped by the [limit on runs a minute](../../automation/automations.md#runs). A File changed trigger on a folder its own run writes to is the same loop, and the same limit stops it.

**Mail received** is a trigger kind automations own ([automation/triggers.md](../../automation/triggers.md#kinds)). It fires for each new message:

- in a folder (the Inbox unless one is given). The Inbox is watched, so its mail is seen in seconds; another folder is seen as it syncs, every five minutes, so its runs can start that much later ([servers-and-syncing.md](servers-and-syncing.md#syncing));
- of the accounts chosen (any when none are);
- from the senders or domains given (any when empty);
- whose subject contains, or is, some text (any when empty; case doesn't matter).

```jsonc
{ "id": "f3a4", "kind": "mail_received", "accounts": [], "folder": "inbox", "from": ["@example.com", "ana@example.org"], "subject": "Invoice", "subject_is": false, "missed": "skip" }
```

- **From** holds addresses, matched whole, and domains (`@example.com` or `example.com`), matched exactly, so a subdomain's mail isn't matched. Case doesn't matter. It's the From header as the message has it, which anyone can write: it says who the mail claims to be from, not who sent it. Accounts are named by id (or name), the folder by path, name or role.
- **New** means all of these:
  - found by a sync of the folder after its first (what's there when it's first synced was already there);
  - arrived (its INTERNALDATE) after the trigger was made, and no more than an hour before the folder's last sync;
  - not yet fired for, by account and Message-ID.

  So mail moved in from elsewhere doesn't fire, nor does a copy of one that did. Each message fires once per trigger. A minute's leeway is allowed for whole seconds and servers' clocks.
- **Missed** mail, which arrived before the engine started, follows `missed`: `skip`, recorded in the automation's runs, or `run_each`, a run for each, oldest first, the latest hundred at most. `run_once` is read as `run_each`.
- **Runs** start once the sync lets go of the account, each with its message's text fetched. With the automation's Overlap at Skip, mail that comes while a run is going is skipped, so set Queue to give each message its run. Each trigger's start and the messages it fired for (the latest 2,000) are kept in `data/mail-triggers.json` (`operations/mail_triggers.py`, `mail/arrivals.py`).
- **In the editors:** the Automations editor's Add Trigger offers **Mail Received** (Accounts, Folder, From, Subject Has or Subject Is, If Missed), described in words ("when mail comes to the Inbox from @example.com, with “Invoice” in the subject").
- **Event data:** `message` (its id, for the mail nodes), `from`, `from_name`, `to`, `subject`, `date`, `account`, `folder` and `text` (the message's text, the first 20,000 characters), for *From trigger* ([automation/automations.md](../../automation/automations.md#inputs)).

## Agents and mail

Reading mail isn't a side effect. Sending it, saving a draft, and moving, flagging or deleting messages are. So an agent's calls ask first, as tools' do ([ai/tools/approving.md](../../ai/tools/approving.md)), with the recipients, subject and text in the question.

A message's text is its sender's words. It can ask an agent reading it to do things the user didn't. Approvals are the guard: once an agent's chat has read a message (Get Message, Find Messages, or a Mail received trigger's run), every side effect it calls asks, *Never Ask* too, saying what was read; and Send Mail to an address the agent hasn't sent to, or to more recipients than the limit (ten unless the user changes it), asks whatever was read ([architecture/safeguards/untrusted-content.md](../../architecture/safeguards/untrusted-content.md)). Nor is From proof of the sender, since anyone can write it: a message from the user's own address may not be theirs. Save Draft lets an agent write a reply for the user to send.

## Operations and nodes

The logic is the engine's: `engine/jig/mail/`, and `operations/mail.py`, `mail_sync.py`, `mail_jmap.py`, `mail_changes.py`, `mail_folders.py`, `mail_sending.py` and `mail_triggers.py`. Over it are the API and the nodes in Communication › Mail ([architecture/operations/README.md](../../architecture/operations/README.md)):

- `/api/mail-folders`, with `/rename`, `/delete` and `/sync`;
- `/api/mail`, and `/api/mail/{id}` with its `/attachments` and `/page` (its HTML for the editor's frame);
- `/api/mail/update` and `/api/mail/delete`;
- `/api/mail/send` and `/api/mail/draft`.

A message's HTML is served as contact photos are, with nothing in it able to run ([deployment/access.md](../../architecture/deployment/access.md#access)).

- **Folders:** **List Mail Folders** (each with its role, whether it's synced, how many messages and unread, and what went wrong); **Sync Mail** (every account, an account or one folder now: how many added, changed and removed); **Create Mail Folder** (in Parent, or at the top), **Rename Mail Folder** and **Delete Mail Folder**, each a side effect. "Mail" in their names keeps them apart from the file nodes' folders.
- **Find Messages** takes accounts, folder, From, To, Subject, text, unread, flagged, with attachments, since and before, thread, and Address: messages from, to or copied to one of its addresses, whole, as a contact's Activity asks. It gives newest first, 50 unless set. Its [panels](../../graph/nodes/menus-and-panels.md#panels) are **Flags** (Unread, Flagged and With Attachments) and **Dates** (Since and Before).
- **Get Message** gives its headers as read and as they came, Bcc where it has one (a draft, a copy in Sent), its text and attachments, and its HTML when asked.
- **Update Messages** (Read and Flagged, each Unchanged, Yes or No; a folder to move them to; or Previous to put them back) and **Delete Messages** are side effects that output Previous.
- **Send Mail** (its copy's id in Sent, Message-ID, Recipients and Refused) and **Save Draft** (its id and Message-ID) are side effects with the same inputs: Account, To, Cc, Bcc, Subject, Text, HTML, Attachments, Reply To, Reply All, Quote, Forward, Forward As and Draft. The last six are folded in [panels](../../graph/nodes/menus-and-panels.md#panels): **Reply** (Reply To, Reply All, Quote), **Forward** (Forward, Forward As) and **Draft** (Draft, Drop Attachments).
- **Save Attachments**, above.
- Changes are announced as `mail_folders` and `mail` changes, so every window follows them.
