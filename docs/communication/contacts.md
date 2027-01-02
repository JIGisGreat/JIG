# Contacts

> Status: **Implemented** in the engine (v0.2): address books, local or an [account](accounts.md)'s over CardDAV (RFC 6352), synced both ways, and a Microsoft account's through Microsoft Graph; contacts kept as vCard has them (RFC 6350), 3.0 and 4.0; `.vcf` import and export; Birthdays in the Calendar editor; backups; the contact nodes; and the Contacts editor, [editors/contacts.md](../editors/contacts.md).

Contacts are for the user, for agents asked to write to someone, and for mail, which names who a message is from and matches senders.

## Address books

Address books are kept as [calendars](calendar/calendars.md) are. Each is a file, `data/contacts/<id>.json`, key `addressbook:<id>`, with a name, colour and icon. Its contacts are records in `system`'s `contact` table, since there can be thousands and they're found by search.

- An address book is **local**, kept only in JIG, or an **account's**.
- Address books can be in projects, and backups carry them ([library/sharing/importing.md](../library/sharing/importing.md#what-only-a-backup-carries)).
- A contact with no address book named goes in the first local one. When there's none, one is made, *Contacts*.

**An account's address books** are found on its CardDAV server, or for a Microsoft account through Microsoft Graph (the default contacts as *Contacts*, then each contact folder, [accounts.md](accounts.md#microsoft-graph)). They're looked for once an hour, and when the account changes or passes Test Account, and added, as its calendars are.

- Deleting one only leaves it out of JIG (`left_out` with `what` `contacts`). It's kept on the server and not added again. Create Address Book brings it back.
- One whose account is removed goes with it.
- One the server lets only be read can't be changed in JIG.

**Syncing** is the calendars' ([calendar/syncing.md](calendar/syncing.md)), by the same loop: every fifteen minutes (its Refresh), with Sync Address Book, and a change made in JIG sent at once.

- JIG's changes go first, each PUT or DELETE with the ETag it was read at.
- Then the server's come in: those since the sync token, else by every contact's ETag compared, fetched with `addressbook-multiget`, a hundred to a request.
- A contact is at most 8 MB (`vcard.MOST_CARD`), room for a photo well over the 2 MB one shown and everything else. One bigger is left out and said in Info, with its file's name on the server, and the rest are synced. A CardDAV server's answers listing the contacts and giving them are read as they come, up to 64 MB (`caldav.MOST_ANSWER`). A multiget past it is stopped there and asked again in halves, so a contact alone past it is the one too big. A list of what's in the address book past it fails the sync, saying so, and nothing is cut short. A contact left out for its size is remembered with its ETag, and isn't fetched or said again until it changes.
- When both changed, the server's copy is kept, and JIG's change is said in Info and the contact's history.
  - Unless the server's copy has grown past 8 MB, so JIG can't take it in: a change then stays in JIG, *Not Synced*, until the server's copy is small enough again (when the two are compared as above), and a deletion is made in JIG only. Info says which.
- A contact changed in JIG is *Not Synced* (`not_synced`) until it's sent.
- New contacts go to `<uid>.vcf`, written in the vCard version the address book's server sent its own in.

## Contacts

- **What one has:**
  - a name shown (vCard's FN), and given and family names;
  - email addresses, phone numbers and postal addresses, each with a label;
  - an organization and job title;
  - a birthday and an anniversary (`YYYY-MM-DD`, or `--MM-DD` without the year), a day the calendar has: 29 February only in a leap year or without one. One that isn't is refused, and one read from a vCard isn't shown;
  - websites and notes;
  - a photo: a `data:` or web address. A picture's path or image reference is made at most 512 pixels a side and carried as one, and so is a `data:` photo given over 2 MB. A photo over 2 MB read from a vCard isn't shown, and stays in the vCard as it came: JIG's own are tens of kilobytes and servers' a few hundred, so the cap keeps contacts quick to read, list and show. The vCard itself is kept as it came, and it's carried along when the contact moves to an address book of the other vCard version (`fields.PHOTO_MAX`);
  - **groups** (vCard's CATEGORIES, so a group is kept by the contacts in it). A group's name has no commas, since CATEGORIES is a list separated by them; given as text, groups are separated by commas.

  A contact without a name shows its given and family names, else its organization, else its first email address or phone number. A change to the parts changes the name shown when the name was them joined.
- **Labels:** email addresses and postal addresses are home, work or other. Phone numbers are mobile, home, work, fax, pager or other. Any other label is the user's own, written as Apple's `X-ABLabel`, which Google and Apple read.
- **What JIG doesn't use is kept** and sent back unchanged, as an event's is. A contact's vCard is kept as it came. A change rewrites only the properties of the fields that changed, in place of the old ones, and stamps REV. So a contact nothing changed goes back byte for byte.
- **vCard 3.0 and 4.0** are both read, Apple's ways too (`X-ABDATE` anniversaries, `X-APPLE-OMIT-YEAR`), and vCard 2.1's quoted-printable. `contacts/vcard.py` unfolds the lines, `vobject` reads each, and the values are read in `contacts/vcard.py`. That's because vobject's own vCard reading cuts a value at an unescaped comma (`FN:Doe, Jane`) and loses a 4.0 `data:` photo, and its unfolding copies the line so far at each fold, which took a 3 MB photo 14 seconds. A big vCard is read in a thread, so it doesn't hold up the engine.
- **Its id** is its UID where that has no spaces and isn't taken, else one of its own. Each contact keeps a history of who changed what, as an event does.
- **Birthdays** show in the Calendar editor as a calendar of their own under Other, shown or hidden there. They show in the agenda as `birthday` items, with the contact's age when its year is known. They're worked out from the contacts rather than stored. A birthday on 29 February falls on the 28th in other years.

## Operations and nodes

The logic is the engine's (`engine/jig/contacts/`, `operations/address_books.py`, `contacts.py`, `contact_files.py`, `contact_groups.py` and `carddav.py`). Over it are the nodes in Communication › Contacts ([architecture/operations/README.md](../architecture/operations/README.md)) and the API:

- `/api/address-books`;
- `/api/contacts` (`/export` for some, `/delete`, `/move` and `/restore` for many at once), with `limit` and `offset` for a page;
- `/api/contact-order` and `/api/contacts-by-id`: what the Contacts editor lists, in order, and its contacts by id as it shows them ([editors/contacts.md](../editors/contacts.md#at-scale));
- `/api/contact-addresses`: every contact's email addresses, which Mail names senders and recipients by;
- `/api/contact-groups` (`/rename`, `/delete`);
- `/api/contact-photos/{id}`: a contact's photo as a picture (PNG, JPEG, GIF, WebP, AVIF or BMP, never SVG), sent as files' bytes are, so nothing in it runs ([deployment/access.md](../architecture/deployment/access.md#access)).

The nodes:

- **List Address Books** (each with how many contacts and its groups), **Create Address Book**, **Update Address Book**, **Delete Address Book** and **Sync Address Book**. Deleting an account's address book only leaves it out of JIG, after its changes are sent, or with Discard Unsent without them, as Delete Calendar's does ([calendar/syncing.md](calendar/syncing.md)).
  - Its contacts are deleted 2,000 at a time, however many there are; if a batch fails, those gone are put back. A calendar's events are deleted the same way.
  - A deleted local book's contacts are kept as a calendar's events are ([calendar/operations.md](calendar/operations.md)): Create Address Book with its id brings them all back with their history, after a restart too, outside the import limits below. Its counts are made once after.
- **Find Contacts** matches text against names, email addresses, phone numbers (their digits too) and organizations, closest first: the name itself, then a name starting with it, then a word that does. It also filters by a group and by address books, and gives a page: Limit (50 unless told, 0 for all) from Offset. With the text empty, it gives every contact by name, accents and case aside, so Élise is among the E's; matches as close as each other are ordered by name too. The database filters, ranks, sorts and takes the page, by what each contact keeps as it's saved: its name's order, indexed, and its name and words for a search's rank (`contacts/listing.py`). Photos are left out of what it gives, each contact marked `has_photo` when it has one. They come with **Get Contact**, or from `/api/contact-photos/{id}`, which the Contacts editor's rows and cards show.
- **Group Contacts** adds contacts to a group, takes them out of one, or both; its `previous` puts each one's groups back. **Rename Group**: renamed into a group of that name already, they join it. **Delete Group**: the contacts stay. Each works over the address books given, or all.
- **Create Contact**; **Update Contact** (fields, or `address_book` to move it), which returns `previous`, whose `vcf` puts the contact back, as Update Event's does; and **Delete Contact**, which returns the `vcf`, which Create Contact takes with the id to put it back.
- **Delete Contacts**, **Move Contacts** and **Restore Contacts** do many at once, those already gone passed over. The first two return `previous`, each changed contact's id, address book and vCard before, which Restore Contacts takes to put them back. The API takes at most 500 contacts in a request (`MOST_BY_ID`), so the Contacts editor sends more in batches, as one undo step covering those done, and says how many weren't.
- **Import Contacts** and **Export Contacts**, as `.vcf` files ([below](#vcard-files)).

### vCard files

- **Import Contacts** and **Export Contacts**, as `.vcf` files. An import matches contacts by UID, so importing again updates rather than doubles. For undo, it says what it `made` and each changed contact's `previous` vCard, and `left` counts the contacts left as they are because they changed meanwhile. The editor says Importing in the status bar until it's done. An export writes an address book, or only the contacts given, wherever they are.
- An import is at most 256 MB, as much as the engine takes in one request, and 50,000 contacts, more than an account on a service keeps, each at most 8 MB as a synced one is (`vcard.MOST_FILE`, `MOST_CARDS`, `MOST_CARD`). A file's size is checked before it's read, and its contacts are counted before they're read. One past any of them is refused, saying which and by how much, and nothing in it is taken in. A contact is named by its name, or its UID when it has none.
- An import works its records out in a thread and gives way as it goes, so the engine keeps answering (with 50,000, it's held 0.5 s at most). A contact made, changed or deleted while a file is being taken in is left as it is, said in Info.

At scale, with 2,000 contacts: a first sync takes 0.7 s, a search 0.04 s, 50 changes on the server 0.06 s, and importing them as a file 0.75 s. With 50,000, the most an import takes: a page of Find Contacts takes 7 ms (one halfway down 0.2 s), a search 0.4 s, as it reads every contact, a group's first page 12 ms, the address books with their counts 5 ms, a month's birthdays 54 ms, and the Contacts editor's whole order 0.7 s. Each address book's contacts and its groups' are counted by the database as they change (`contact_count`), so listing address books doesn't count them.

## Open questions

- **Merging duplicates**, as Google Contacts' Merge and Fix.
- **A contact's chats and tasks** shown with them. Their mail and events already are, in the Contact editor's Activity ([editors/contact.md](../editors/contact.md#layout)).
