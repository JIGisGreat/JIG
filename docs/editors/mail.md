# Mail editor

> Status: **Implemented** (v0.2): reading and writing.

The Mail editor shows the user's mail, from their [accounts](../communication/accounts.md). Blender has nothing like it, so this follows **Thunderbird** ([window/editor-types.md](window/editor-types.md)) in its vertical view: folders, then the messages, then the one open beside them. The model, sync and nodes are in [communication/mail/README.md](../communication/mail/README.md).

## Layout

- **Header:**
  - the **Message** menu (New Message, Reply, Reply All and Forward, or Edit Draft for a draft; Mark as Read or Unread, Flag or Remove Flag, Archive, Move to, Junk, Save Attachments…, Delete) and **View** (Folders, Sidebar, Show Pictures, Sync Now, New Folder, Area);
  - in the middle, the [search and filter](window/area-header.md#search-and-filter): text searched in the index and on the server, and the filter's From, To and Subject, Unread, Flagged and With Attachments;
  - on the right, the Folders and Sidebar toggles.

  Right-clicking a message offers the Message menu's changes for it, or for every one selected.
- **Folders (T, left):** **All Inboxes**, then each account's folders under its name: the Inbox first, the other roles after it (Drafts, Sent, Archive, Junk, Trash), then the rest by name, nested as the server nests them. Each has its unread count, and a warning when it couldn't sync.
  - Click a folder to show it; double-click (or F2) to rename it.
  - Right-click a folder for New Folder (inside it), Rename, Mark All as Read, Sync Now and Delete, which asks first.
  - **Empty Trash** on the Trash asks first. **Empty Junk** on Junk moves its messages to the Trash.
  - The Inbox can't be renamed or deleted.
  - **With no account's mail**, it says so, with **Open Accounts** for Preferences › Connections › Accounts, where Mail is turned on. New Message (C, or a contact's Write Email) then says the same rather than opening a message with no From.
- **Body:** two columns.
  - **Messages:** a row each, newest first. A row shows the sender (the recipients in Drafts and Sent), named as their contact is when they have one, and the date (the time today); then the subject, Not Synced's cloud, an attachment's clip and the flag. Unread rows are bold.
    - Only the rows in view are drawn (`VirtualList`), and the next 200 are asked for as the list scrolls near its end. So a folder of 50,000 opens as quickly as one of 50.
    - Messages are selected as every list's are ([window/area-header.md](window/area-header.md#selecting-many)), several at once for the Message menu's changes. Drag them onto a folder of the same account to move them there.
  - **The message:** the selected one's subject, then its From and To, then its text, plain (its web addresses as links) or HTML, and its attachments below. Each attachment is saved to a folder picked in the file dialog, or all at once.
    - A message shown from a contact's Activity ([contact.md](contact.md#layout)) opens in its folder, unfiltered and listed down to it, after what was being written is saved.
    - HTML is the engine's page of the message, in a frame in which nothing can run, with its own pictures in it and its links opening in a new tab ([deployment/access.md](../architecture/deployment/access.md#access)).
    - Pictures from the web wait for **Show Pictures** (the bar over the message, or View), since a picture's address tells its sender the mail was read. They don't wait when Pictures from the Web is Never Ask ([preferences/interface.md](preferences/interface.md)).
    - An unread message shown a moment is marked read.
    - Several selected show how many, with the Message menu's changes as buttons.
- **Sidebar (N, right):** what's known of the message:
  - From, To, Cc and Reply-To, each with its contact (Open the contact, in a [Contact editor](contact.md#opening-it)) or Add to Contacts;
  - the date, the account and folder, size and flags;
  - its attachments, with Save;
  - the thread's other messages in the index, each opened with a click;
  - **Headers**, every header as it came.
- **Syncing:** opening the editor, or showing another folder, quietly syncs that folder (for All Inboxes, each account's Inbox). View › Sync Now syncs the account shown, or every one. New mail shows as it comes.

## Writing

**New Message** (C), **Reply** (R), **Reply All** (Shift+R) and **Forward** (F) open what's being written in the body's message column, in place of the message, until it's sent, discarded or closed. A contact's **Write Email** ([contact.md](contact.md#layout)) starts a New Message to them in the workspace's Mail editor, or one swapped in or popped up.

- **The fields:** **From** (an account's address, when there's more than one with mail), **To**, then **Cc** and **Bcc** once asked for, **Subject**, the **text**, plain, and **Attachments**. To, Cc and Bcc suggest contacts for the name or address typed after the last comma. Attachments are picked in the file dialog (Attach…) or dragged from a File Browser, and each is taken off with its ×.
- **A reply or a forward is made by the engine,** as Save Draft makes one ([communication/mail/changing-and-sending.md](../communication/mail/changing-and-sending.md#sending)). A reply has its recipients, a *Re:* subject and the quote below (*On 2026-11-09 09:00, Ana wrote:*), with the text starting above it. A forward has the message attached and *Fwd:*. It's saved to Drafts at once, and opened from there.
- **Saved to Drafts as it's typed**, two seconds after the last change. Ctrl+S saves at once, and so does closing the area. Each save replaces the draft before it, keeping its attachments and its place in the thread. The bar says Saving… and Saved in Drafts.
  - A draft saved but not found in Drafts after (the folder couldn't be synced) isn't saved again until Ctrl+S or closing, since saving would add another rather than replace it.
  - The area keeps which draft it's writing, so the draft opens again with the area.
  - A draft selected in Drafts shows *This is a draft* with **Edit**. Double-click or Enter goes on writing it too.
- **Send** (Ctrl+Enter) sends it and deletes the draft. The message replied to is marked answered, a reopened draft's too. Sending can't be undone.
- **Discard** sends the draft to the Trash, an undo step as any delete there. **Close** (×) keeps it in Drafts.
- **Changing From** moves the draft to that account's Drafts.

Changes to messages are undo steps in the window's history ([window/saving-and-undo.md](window/saving-and-undo.md#undo)):

- Update Messages' `previous` puts their folders and flags back, a move or a delete to the Trash among them.
- A folder made is deleted again, and one renamed is named back.
- Deleting from the Trash, emptying it and deleting a folder ask first, and can't be undone.
- A message marked read because it was shown isn't a step, since a step for every message read would bury the user's own. M marks it unread again.

## Keys

| Key | Does |
|---|---|
| C | New Message |
| R / Shift+R | Reply / Reply All |
| F | Forward |
| Enter, double-click | Edit the draft selected |
| J / K, Down / Up | The next / previous message |
| M | Mark as Read or Unread |
| S | Flag |
| E | Archive |
| X / Delete | Delete what's selected |
| / | Search |
| A / Alt+A | Select all / none |
| T / N | The folders / the sidebar |
| Ctrl+Enter (writing) | Send |
| Ctrl+S (writing) | Save the draft now |

## Nodes

Every action here is one of the mail operations, so it has a node ([communication/mail/changing-and-sending.md](../communication/mail/changing-and-sending.md#operations-and-nodes)).

## Departures from Thunderbird

| Behaviour | Thunderbird | JIG | Why |
|---|---|---|---|
| A message's headers | Above it, in the message pane | The sidebar (N), the body keeping the text | The editor plan's sidebar is what's known of the selected thing |
| Remote content | Blocked, allowed per message or per sender | Show Pictures per message, or Pictures from the Web's Never Ask for every one | One setting for pictures from the web across JIG |
| Writing | A window of its own | In the body, in place of the message | JIG's editors are areas, not windows |
| Discarding a saved draft | Deleted | To the Trash, an undo step | Nothing of the user's is deleted for good without asking |
| Archive / Mark as Read | A / M | E / M | A selects all, as in every editor; E is Gmail's |
| Next message | F / B | J / K | As every JIG list moves |
| Filters | Message filters | Automations with the Mail received trigger | Triggers are how JIG starts runs |
