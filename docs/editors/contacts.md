# Contacts editor

> Status: **Implemented** (v0.2; grouped and as cards, v0.7).

The Contacts editor shows the user's address books and contacts. Blender has nothing like it, so this follows **Google Contacts** ([window/editor-types.md](window/editor-types.md)). The model, sync and nodes are in [communication/contacts.md](../communication/contacts.md). One contact's page is the [Contact editor](contact.md).

## Layout

- **Header:**
  - the **Contact** menu (New Contact, Open in Contact Editor, Duplicate, Add to Group, Remove from the group shown, Move to, Export…, Delete, Import…) and **View** (Address Books, Sidebar, As a List, As Cards, Group By, Sync Now, New Address Book, Area), then New;
  - in the middle, the [search and filter](window/area-header.md#search-and-filter): the search looks in names, email addresses, phone numbers and organizations, closest first, and the filter picks an address book or a group;
  - on the right, List and Cards, then the Address Books and Sidebar toggles.
- **Address books (T, left):** All Contacts, **My Address Books**, then each account's under its name, then **Groups**: those of the address books shown, each with its count.
  - Click one to show it; double-click it to rename it.
  - Right-click an address book for New Address Book, Rename, Icon…, Sync Now, Import…, Export…, Add to and Remove from (a project or collection) and Delete. For an account's, Delete is **Remove from JIG**: it's kept on its server, and its changes not yet sent go first, or it asks before they're lost.
  - Right-click a group for New Group…, Rename and Delete Group, whose contacts stay.
  - In a project, All Projects shows address books outside it too.
  - An address book that couldn't sync shows a warning, and one its server lets only be read shows a lock.
- **Contacts (middle):** a row each, or a card ([below](#grouped-and-as-cards)), by the name shown. A row has the photo or the name's first letter, the name, first email address, first phone number and organization, and Not Synced marked. Only the rows in view are drawn (`VirtualList`).
  - Contacts are selected as every list's are ([window/area-header.md](window/area-header.md#selecting-many)), several at once for Duplicate, Add to Group, Move to, Export… and Delete.
  - Drag a contact, with the others selected, onto a group to add them to it, or onto an address book to move them there.
  - The contact chosen is the window's active contact, which unpinned [Contact editors](contact.md) show. Double-click one, or use Open in Contact Editor, to show it in one, in the pop-up when the workspace has none.
- **Sidebar (N, right):** the selected contact's fields, each changed in place:
  - the photo: Add Photo picks a picture, made small to carry in the vCard;
  - the name shown, and its given and family parts. The name shown follows the parts when it was them joined;
  - email addresses, phone numbers and addresses, each with its label (Home, Work, Other, Mobile, Fax, Pager, or Custom… for one of the user's own), and more added at the end;
  - organization and job title;
  - birthday and anniversary: typed (`--MM-DD` without the year), or picked;
  - websites, groups and notes;
  - the address book it's in (changing it moves the contact);
  - then its history.
- **Syncing:** opening the editor quietly syncs the accounts' address books it shows. View › Sync Now syncs them again.

## Grouped and as cards

The contacts are in sections, chosen by **Group By** in View:

- **First Letter** (the default): the name shown's first letter, its accent aside, with digits and signs under #.
- **Organization**: case and spaces aside, those without one last.
- **Address Book**: while All Contacts is shown, in the panel's order.
- **None**.

Each heading names its section and counts it, and clicking it closes or opens it. Up and Down skip a closed section's contacts. Search lists the closest first, so it shows no sections.

**Cards**, beside List at the header's right, shows a card for each contact, as many across as fit. A card has the photo or the name's first letter, the name, job title and organization, the first email address and phone number, and **Open**, which shows it in a Contact editor. Cards are selected, opened, dragged and right-clicked as rows are, and Left, Right, Up and Down move between them.

A card has a background of the design system's surface colour, so it reads over a background image or effect, in light and dark. The view option **Card Backgrounds** (View › Card Backgrounds, on by default, kept per area) turns it off; the cards are then transparent, with only their border.

Display, Group By and Card Backgrounds are the area's [view options](window/toolbar-and-sidebar.md#view-options) (`display`, `group`, `backgrounds`). List and Cards both draw only what's in view, the cards a row at a time, so thousands stay quick (`contact-sections.ts`).

## At scale

An address book can hold 50,000 contacts, so the editor never asks for them all:

- **The order:** for what's shown (the address books, group and search), the engine gives every contact's id, name, organization and address book, in the order listed (`/api/contact-order`). The sections, selection, Up and Down and Select All work from it.
- **The contacts themselves** are asked for by id, a hundred at a time, as their rows or cards come into view (`/api/contacts-by-id`). Until then a row shows the name and organization.
- **The first page** of a new view is asked for before the order and drawn as soon as it comes, when the order starts with it (no sections, or by first letter). A search asks only for its order.
- **After a change** the order is asked for again, and the contacts in view with it; the rest are asked for again as they're shown. The list stays where it was scrolled: it brings the contact shown into view only when another is chosen, its name changes, or how the contacts are shown does.
- **Many at once:** Delete and Move to send 500 contacts to a request, and Duplicate makes six at a time, since a browser refuses thousands of requests made together.

At 50,000 contacts, the editor draws its first rows in 0.2 s and has the whole order in 0.9 s. A search takes 0.7 s, a group 0.5 s, and scrolling to the end 0.3 s (`npm run perf -- contacts`).

Contacts are records, saved as they change. Each change is an undo step in the window's history ([window/saving-and-undo.md](window/saving-and-undo.md#undo)):

- Update Contact's `previous` puts a contact back.
- A delete or a move is undone by Restore Contacts, from the vCards it returned.
- Deleting a local address book is undone by making it again with its id, which brings its contacts back, after the engine has restarted too ([communication/contacts.md](../communication/contacts.md#operations-and-nodes)); a failure is said. A big one's deletion takes seconds, its row dimmed with a spinner until it's gone, as a calendar's is.
- A group's change is undone by Group Contacts' `previous`.
- An import says how many contacts it added and updated, and is undone by deleting what it made and putting back what it changed.

**Groups** are vCard's CATEGORIES, kept by the contacts in them, so a group with no contacts is gone. **New Group** names one for the contacts selected (from the panel, its right-click, or Add to Group › New Group…), and the name is typed in the panel.

## Keys

| Key | Does |
|---|---|
| C | A new contact, in the address book and group shown |
| Double-click | Show the contact in a Contact editor |
| J / K, Down / Up | The next / previous contact; as Cards, Down / Up the card a row below / above, Left / Right the previous / next |
| / | Search |
| Ctrl+D | Duplicate what's selected |
| X / Delete | Delete what's selected |
| A / Alt+A | Select all / none |
| T / N | The address books / the sidebar |
| F2 (in the panel) | Rename the address book or group |

## Nodes

Every action here is one of the contact operations, so it has a node ([communication/contacts.md](../communication/contacts.md#operations-and-nodes)).

## Departures from Google Contacts

| Behaviour | Google Contacts | JIG | Why |
|---|---|---|---|
| A contact's details | A page of its own | The sidebar (N), changed in place | As the Tasks editor's |
| Grouping | Labels | Groups | What CardDAV apps (Apple's, Thunderbird, Nextcloud) call vCard's CATEGORIES, which sync |
| An empty group | Kept | Gone with its last contact; New Group asks for its contacts first | A group is only the CATEGORIES of the contacts in it |
| The list's sections | One list, sorted by first or last name | By first letter, organization or address book, or none, each section closing | An organization's people or one account's address book together are what a large list is looked through by |
| Cards | None: a list only | Cards beside the list, a card each with Open | Pictures and a person's main details at a glance |
| Where contacts are kept | Google's servers | In JIG, or an account's server over CardDAV | Local first; the user chooses the server |
