# Layout, links and search

> Status: Implemented.

This page covers how a page of Preferences is laid out: its inner tabs, panels, fields, status lines and tables. Then it covers links to a page or a section, the search over every page, and Preferences on a phone.

## Layout

A page is a page-wide form ([window/forms.md](../window/forms.md#forms)). Interface is the model for the rest.

- **Inner tabs** split a page of several parts, so less shows at once. They're the design system's tabs over the page, and which sections each holds is named in `pages.ts`.
  - The tab shown is kept for each page with the Preferences that shows it (`tabs` in the area's state; for the session when it's opened on its own). It's the first until another is picked.
  - A page of one part (Database, Environment, Imports) has none.
  - While searching there are none either: every tab's panels that match are shown ([Search](#search)).
- **Sections are panels in cards**, as Blender's are panels. Each has a title and, under it, a description of what it holds. Each is open until its title is clicked to close it, apart from the others.
  - Which are closed is kept with the Preferences that shows them (`closed` in the area's state, by page and the panel's own id, since its title is translated), so they stay closed after a reload.
  - A button for the whole section (Reset All, Restore Shipped Assets, Clear Cache) sits in its header, and doesn't open or close it.
  - A section with parts has a subheading for each, with a line saying what it's for. What one choice brings (Per Editor's chosen kind) is indented under it, with a line at its left.
- **Fields** are the regular ones: each label above its field, in a column as wide as a field reads well (`PrefFields`), and a line under it saying what it does.
  - A **dropdown** is for one of several. Each option can say what it does, shown in the list and, for the chosen one, under the field. A dropdown with eight or more options has a **search** field at the top of its list, focused as it opens: typing narrows the list by name and description, and Enter picks the first.
  - A **switch** is for on and off.
  - A number field is for an amount.
  - A button that tries what the fields say (Test Connection) goes under them.
- **A thing with a state is one line** (`StatusLine`), bordered as a card is. It has a status icon, its name, a few details each after a rule, and what can be done with it on the right, as icon buttons with tooltips where they can be. What it's for, and its fields, go under the line inside the border.
  - Runtimes, the database server and the account's parts (who's signed in, the secrets, the key file, the recovery key, the password, the authenticator and the recovery codes) are each one, in place of a subheading with loose hints and buttons.
  - The account's cards, and the API tokens' New Token card (its Name and Make Token), have their buttons in the body under what they say, at its end and regular-sized, rather than on the line.
- **Sign Out** sits under the list of pages, under Account, while sign-in is on. It signs this browser out, as Account's Sign Out does; Sign Out Everywhere… stays on Account.
- **Lists are tables** (`PrefTable`, the design system's compact Table in a frame), so a row's name and what's beside it read together. They're Environment's variables, each kind on Defaults (its name heading the first column), each section of the Keymap, and File Paths' locations and log files.
  - Environment keeps compact fields in its rows, since what it shows is technical and long. It's the one page that does.
  - A table of 150 rows or more (Known Hosts' hundreds) draws a page of them at a time as it's scrolled.
- **Paths** are shown sunk, as the File Browser's is.
- **The page scrolls past its end** by half its height, so the last setting can be brought up to the middle instead of sitting at the bottom edge.

## Links

A link to Preferences names a page, or a section on one (`page/section`, the section's id).

- **Where links come from:** Edit › Preferences… opens on Interface, File › Restore Defaults… on Defaults, the command palette on a page, and a line on a page (Connections' to AI › Model Providers) goes to another.
- **What a link to a section does:** the section's tab is shown, and the section opens, is scrolled to, and its card is outlined for a moment (`resolvePref` and `tabOf`, `pages.ts`).
- **Moved pages and sections** are followed to where they went: Accounts and MCP to Connections, AI's Connections to Model Providers, and AI's Runtimes to System. A Preferences area left showing a page that moved shows where it went.

## Search

A field over the categories finds a setting on any page, as Blender's Properties editor searches its tabs. **Ctrl+F** over Preferences puts the cursor in it, and **Alt+F** clears it, as there, from inside the field too.

- **What matches.** A panel matches when every word typed is found in it, closely or fuzzily: its title, what it says it's for, its labels, hints and the values shown. That's how every list's search matches ([window/area-header.md](../window/area-header.md#search-and-filter)).
- **Tables.** A table's rows not drawn yet count too. While searching, a table shows only its rows that match, or all of them when none does but its panel matches otherwise, as the models' panels show their cards. A table with nothing that matches isn't drawn, so the Keymap's many tables cost little to search.
- **Every page in one scroll.** While searching, the body shows what matches on **every page in one scroll**, under a heading per page (its icon and name, a button). Each panel is opened, from every inner tab, without the tabs. Over each card is the place it lives, as a breadcrumb: *AI › Models*. Closing a panel there is the search's alone: what's kept closed for the page doesn't change. With nothing anywhere, it says so.
- **The categories.** Those with nothing that matches fade. A category that has matches scrolls the results to its heading; a faded one opens its page, leaving the search.
- **Going there:** clicking a card's place, a page's heading (its first match) or a link inside a found card leaves the search and goes to it as a link does ([Links](#links)). Its page and tab are shown, and the card is opened, scrolled to and outlined for a moment.
- **Coming back.** The page and tab shown don't change while searching, and stay marked in the categories. Clearing the search (×, Esc or Alt+F) comes back to them, scrolled where they were.
- **Not saved.** The search is the editor's while it's open, and isn't saved.

Only what a page shows is searched: Per Editor's settings are found for the kind chosen there.

## On a phone

On a phone ([window/phone.md](../window/phone.md)) Preferences is a tab of its own, laid out as a phone's Settings app is.

- The search and the categories fill the screen. Each category opens into its page, with **Back** in the header to return, and the page's name in the middle.
- Searching shows the results under the field, in place of the categories. Going to one leaves the search for its page.
- A model's details are the sidebar's, which slides over the page.
- Home's dashboard is chosen here, in Interface › Home, since a phone's Home only shows it.
