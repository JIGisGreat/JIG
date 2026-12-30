# Contact editor

> Status: **Implemented** (v0.2), with Activity and opening it from an attendee or a message (`src/lib/editors/contacts/ContactEditor.svelte`, editor type `contact`).

The Contact editor shows one contact, with what the [Contacts editor](contacts.md)'s sidebar can't show. The model, sync and nodes are in [communication/contacts.md](../communication/contacts.md). Blender has nothing like it, so this follows **Google Contacts**' contact page, as the Contacts editor follows Google Contacts ([window/editor-types.md](window/editor-types.md)).

## The idea

The Contacts editor is the address book; this is one person's page, as the [Task editor](task.md) is one task's and the [Event editor](event.md) one event's. The sidebar holds a contact's fields well. It doesn't hold the person at a glance, their details in words, their notes as a document, or what JIG has of them elsewhere: the mail with them and the events they're invited to. Those are here. The fields stay in the Contacts sidebar for quick edits, and the same fields are this editor's N panel.

## Which contact it shows

It shows the **active contact**: the contact chosen last in any Contacts editor, or shown from elsewhere. It's the window's, saved with the layout (`active_contact`). **Keep This Contact Here** (the pin in the header, and View) keeps it, whatever is chosen elsewhere.

## Opening it

- **Double-click a contact** in a Contacts editor, or use **Contact › Open in Contact Editor** (or its right-click). The contact becomes active, so the workspace's Contact editors that aren't pinned show it. With none to show it, it opens in the **pop-up window**, as a task does ([task.md](task.md#opening-it)), since the user was browsing their address book.
- Selecting a contact in a Contacts editor makes it active too, which every unpinned Contact editor follows, as does clicking the one selected again.
- From the editor itself: the header's browser ([window/area-header.md](window/area-header.md#browsers): New Contact, Recent the last changed, the first 300 contacts by name, and a tab per address book) and New.
- **Open the contact**, beside an attendee or the organizer in an [Event editor](event.md#layout), or beside a sender or recipient in the Mail editor's sidebar ([mail.md](mail.md#layout)), when their address is a contact's. Who has which address is read once for every editor that asks, and again as contacts change (`contact-addresses.svelte.ts`).

## Layout

- **Header:** **Contact** (New Contact, Duplicate, Write Email, Edit Notes, Export…, Delete) and **View** (Sidebar, Keep This Contact Here, Show in Contacts, Refresh, Area). In the middle is the [data-block selector](window/area-header.md#the-data-block-selector), whose name renames the contact, with the pin beside it. On the right is the sidebar. New Contact goes in this contact's address book when it can take one, else the first that can. Show in Contacts selects it in a Contacts editor, with every address book and group shown.
- **Body,** a page-wide column like the Event editor's:
  - **The path:** its address book, under its account's name, then its groups.
  - **Who they are:** the photo large, the name shown, job title and organization, **Not Synced** while a change waits, and a lock when its address book can only be read.
  - **Select to edit:** clicking the name, the job title and organization, a group or the address book in the path, or an address, the birthday or the anniversary in Details, or Enter on it, focuses its field in the sidebar ([select to edit](window/toolbar-and-sidebar.md#select-to-edit)). An email address's or phone number's own text is a link that acts (Write Email in a Mail editor, a `tel:` call). The rest of its row, its label and the empty space, focuses its field in the sidebar, as does Enter or Space on the row; Tab reaches both the link and the row. Websites stay links.
  - **Quick actions,** for what they have: **Write Email** (a New Message to their first address in a Mail editor, [mail.md](mail.md#writing)), **Call** (their first number, as a `tel:` link the system answers) and **Website** (their first, in a new tab).
  - **Details,** folding:
    - each email address (clicked, a New Message to it), phone number (`tel:`) and address, with its label;
    - the birthday, with the age they turn next and when ("Turns 37 in 23 days, on Tue, 1 December"; without a year, only when);
    - the anniversary, with the years it marks;
    - websites.
  - **Notes,** folding, rendered as Markdown. **Edit** (or a double-click, or Contact › Edit Notes) turns them into a text field, with a microphone for [dictating](window/status-bar.md#dictation) into it. Clicking away or Ctrl+Enter saves them as one undo step, and Esc puts them back.
  - **Activity,** folding:
    - the latest eight messages from, to or copied to any of their addresses, with a send icon on those to them, and unread ones bold;
    - then their events, **Coming** (in the next year) and **Past** (in the two years before), eight each, nearest first. They're the events where the contact is organizer or attendee (a changed occurrence by its own people), a series shown once, at its nearest occurrence.

    A message opens in a Mail editor in its folder, unsearched, with it selected, after what was being written there is saved. An event opens in an Event editor ([event.md](event.md#opening-it)). Activity is read only while it's open, and again as mail syncs and events change. It's read through an index of each message's addresses and of each event's people, so a contact's mail reads only theirs, and a series comes once from the engine (`npm run perf -- activity`, with 20,000 messages and three years of events).
  - **History,** folding: every change it keeps, who made it and when.
- **Sidebar (N):** the Contacts editor's sidebar without the notes and history, which the body shows.

## Changes

Every change is one of the contact operations, so it has a node. Each is an undo step in the window's history, as the Contacts editor's are. A contact of an address book its server lets only be read is shown and not changed.

Activity is read through operations too, each with its node, so an agent can ask what JIG has of a person:

- Find Messages' **Address** ([mail/changing-and-sending.md](../communication/mail/changing-and-sending.md#operations-and-nodes)): messages from, to or copied to one of its addresses, whole.
- List Events' **Attendee** ([calendar/operations.md](../communication/calendar/operations.md)): events with one as organizer or attendee.

Find Messages' From and To weren't enough. They look for text in names and addresses, each on its own, where Activity needs either side, exactly.

## Departures from Google Contacts

| Behaviour | Google Contacts | JIG | Why |
|---|---|---|---|
| Fields | Edited on the page, in an Edit mode | In the sidebar (N), as in the Contacts editor, a field on the page clicked focusing it there; the notes in place | The fields are drawn once, the Contacts editor's, and the page stays for reading |
| Write Email | Opens Gmail's compose window | A New Message in a Mail editor | JIG's mail is its own editor |
