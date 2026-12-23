# Docs

> Status: **Implemented**: the docs in the engine, with List Docs and Read Doc (`doc_set.py`, `operations/docs.py`, `nodes/system/docs.py`); the Docs editor (`src/lib/editors/docs/`); Search Docs (`doc_chunks.py`, `operations/doc_search.py`); search in the window, the editor's and the command palette's; the Docs tab and the Help menu (`DocTab.svelte`, `top-menus.svelte.ts`); and the JIG Docs skill for agents (`defaults/skills/jig-docs/`).

JIG's own documentation, built in, for the user and for agents learning how JIG works.

## The docs

JIG carries its documentation: these documents, every page of `docs/` but its guide (`docs/CLAUDE.md`), and the install guides (`install/README.md`, `install/native.md`), as the docs site has them (`scripts/release/docs.mjs`). They're the source of truth for how JIG works, exact enough for an agent building workflows. They're in English: they aren't translated ([i18n/engine.md](../architecture/i18n/engine.md#what-isnt-translated)).

- **Where they're read from.** A source tree reads the repository's. The image has them beside the engine, as a source tree does (`/app/docs`, `/app/install`). The package carries a copy, put in as it's built ([deployment/releases.md](../architecture/deployment/releases.md#the-package)). So the docs are always the running JIG's own.
- **A doc set.** The pages are a set named by their paths in it (`docs/editors/window/README.md`), read when asked for and kept until their file changes. JIG's is the only one; the user's own manuals could be another.
- **The map** ([README.md](../README.md)) gives them their groups and order. The map and the setup guides come first, with the pages before its first group, then Graph, Nodes and the rest. Each page has its title (its first heading), what it covers and its status. A page the map doesn't list comes in the first group.
- **A folder of pages.** A long page is a folder: its `README.md` an overview, and a page per topic beside it (`docs/editors/window/README.md`, `docs/editors/window/area-header.md`…). Each page comes under its folder's overview, and an overview under the folder above's, if that has one. This is given with the map as its `overview`. The map lists the overview's row, then each of its pages after it. A page of the folder the map leaves out goes after the folder's others, rather than in the first group. A folder's path names its overview (`editors/window`, `docs/editors/window/`), and so does the name of a page that became a folder (`editors/window.md`), so a saved area, a `doc:` key or a Read Doc name from before the split opens the overview; its anchor is dropped, as the headings moved to the folder's pages.
- **Headings** have GitHub's anchors, as the docs site makes them, so `docs/editors/window/workspaces.md#areas`, as the code refers to it, is the same place in the site and here.
- **Links** are given as paths in the set, with their anchor (`docs/graph/groups.md#linked-workflows`), so what's read can be followed without knowing which page it came from. Links to the web, and to what isn't in the docs, such as the plan and the code, are left as written.

## Nodes

Under Add › Utilities › System › Docs:

- **List Docs** (`docs.list`): → Groups, the map's groups with their pages; Pages, every page in one list, each with its group and the overview it comes under; Count.
- **Read Doc** (`docs.read`): Page, Heading, Subsections → Text, Title, Path, Headings. A page as Markdown, or the section under one heading, down to the next heading as high. Page is its path, with or without `docs/` and `.md`, or a folder's for its overview, an anchor after it naming the heading as the docs link to each other; empty is the map. Heading is its anchor or its words, in any case. Headings are the page's or the section's, each with its depth, words and anchor. With **Subsections** off, it gives only the section's own text, down to the next heading of any depth, as Search Docs finds it, and for the page alone only its opening; Headings are then the whole page's, to choose the next. The JIG Docs skill lends it so, as a model reading a long page whole runs out of room.
- **Search Docs** (`docs.search`): Query, By (Words, Meaning, Both; Both by default), Limit (5) → Found, the sections found ([below](#search)).

They're read-only, the same for every user, so nothing is logged or announced. Their endpoints are `GET /api/docs/map`, `GET /api/docs/page?path=&heading=&subsections=` and `GET /api/docs/search?query=&by=&limit=&within=&download=` (`/api/docs` itself is FastAPI's page of the API, served only while developing: [architecture/api.md](../architecture/api.md)).

## The Docs editor

An editor type, **Docs**, laid out as the Blender Manual's site is: the contents down the left, the page in the middle, and the page's own headings down the right.

- **The header:**
  - Back and Forward (Alt+Left, Alt+Right), as the File Browser's;
  - the page's title in a [data-block selector](window/area-header.md#the-data-block-selector), whose browser is every page in the map's groups, a folder's pages named after its overview (*The window › Area header*), found by its title or path;
  - the [search](#search-in-the-window) beside it;
  - the Contents and Sidebar buttons.

  **View** has Back, Forward, The Map, Contents (T), Sidebar (N), Refresh (the docs read again, for a source tree whose docs are being written) and Area.
- **The contents** (T): every page under its group's heading, as the map orders them, the first group named Getting Started, and a folder's pages under its overview. A group folds by its heading (clicked, or Left and Right), and an overview folds with its pages. A page's tooltip is what it covers. Clicking a page, or Enter on it, shows it from its top. The page shown is marked, or its group while folded. It is the design system's outline, as the Text Editor's and the Document Viewer's are, moved through with the arrow keys.
- **The page** is its Markdown, rendered as the docs site renders it: GitHub's flavour, a line break in the text not one on the page, each heading with its GitHub anchor. A line is kept to a length that reads well. A link to another page, or to a heading, is followed here, to that heading, by a click or Enter. It never opens a new tab, where it would open the window. A link to the web opens in a new tab. One to what isn't in the docs (the plan, the code) is its words alone, as on the docs site.
- **On This Page** (N), the sidebar's tab: the page's headings under its title, each under the one it's in, the one being read marked as the page scrolls and kept in sight. A heading with others under it folds. Clicking one, or Enter on it, goes there. It is the same outline as the contents.
- **Its place** is the area's: the page and the heading being read, kept with the layout, so the area opens where it was left. Going somewhere, by a link, the contents, the browser or a heading, is a step Back returns from, fifty kept. An exported workspace keeps the page and leaves the history and the search out ([library/sharing/exporting.md](../library/sharing/exporting.md#what-exports-leave-out)).
- **Show** opens a page in it, at a heading when an anchor follows (`doc:docs/editors/window/forms.md#tooltips`, [architecture/operations/window.md](../architecture/operations/window.md#show)): in the workspace's Docs editor, else one opened as Preferences › Interface › Open Editors says.

The docs aren't translated, so the page, its titles and headings are shown as they are; the editor's own words are.

### Departures from the Blender Manual

| What | The Blender Manual | JIG | Why |
|---|---|---|---|
| Where it's read | A website | An editor in an area, beside what it describes | So the docs are read while working, and an agent's Show can open them |
| Back and Forward | The browser's | The area's own, as the File Browser's | An area isn't a browser tab |
| Versions and languages | A selector for each | Neither | The docs are the running JIG's, in English |

## Search

Search Docs finds **sections**: each heading's own text, down to the next heading of any depth, so none repeats another's, and the text before a page's first heading under its title. Each section found has an `id` (its page and anchor, `docs/graph/groups.md#linked-workflows`, as Show takes it after `doc:`), its `page`, the page's `title`, its `heading` (the anchor, empty for the text before the first) and `name` (its words), its `text` as Markdown, and its `distance` when found by meaning.

- **By words:** sections with every word of the query (its first 32 different ones) in their text, their heading or their page's title, ranked by BM25 as search engines rank, a word in the heading counting for more than one in the text, and ties in the map's order. English's commonest words (*the*, *a*, *of*, *how*…) are left out, since they say nothing of what a section is about and are found inside others (*the* in *Themes*); a query of nothing else finds nothing by words. Read from the pages themselves, so it works before anything is embedded.
- **By meaning:** the sections whose chunks are nearest the query's, embedded with the embedding model an empty field uses, downloading JIG's own if it must; `within` keeps those at most that cosine distance, and without `download` it isn't downloaded, as the Chats editor's search does ([ai/context.md](../ai/context.md#search-by-meaning)). **Both** joins the two by reciprocal rank, so a section found both ways comes first.
- **Embedded while idle,** after chats ([ai/context.md](../ai/context.md#search-by-meaning)), a page at a time while no run or turn is going, once the embedding model is there. Each section is split into chunks as Split into Chunks makes them by default, and each chunk is embedded under its page's title and heading (`Forms and tooltips › Tooltips`). They're `doc_page` and `doc_chunk` records in `system` ([architecture/database/records.md](../architecture/database/records.md#two-databases)): a page's text hash and model, and its chunks with their section's anchor and vector. A page whose text or model changes is embedded again, and one gone is forgotten. Changes are looked for within a minute, so a source tree's docs follow as they're written. Embedding every page (about 1,100 chunks when timed) takes about four minutes with JIG's own model on the CPU; a search takes about 50 ms by words and 110 by meaning.

### Search in the window

- **The Docs editor's header** searches the docs' sections once typing settles, as the Chats list's searches chats ([chat/chats-list.md](chat/chats-list.md)). While it has words, the body lists the sections found, in place of the page. Those found by words come first, best first. Those found by meaning come after them, once the embedding model answers, as near as the Chats editor's must be, and without downloading JIG's own. Each is its page's title and its heading's words, with a few of its words from a little before the first of the query's found. Clicking one goes there, a step Back returns from, and clears the search.
- **The command palette** finds pages: they're a kind of Find Anything's, `doc` ([architecture/operations/window.md](../architecture/operations/window.md#find-anything)), by their title and what the map says they cover, the same in every project. Picking one shows it in a Docs editor, as Show does, and `doc:` narrows the palette to them.

## Help

Each editor type names its document (`doc` in `editors.ts`): its page, with the heading it starts at when it shares one (the Docs editor's `docs/editors/docs.md#the-docs-editor`). Agents have the docs through the **JIG Docs** skill, which JIG's Assistant has: it says when to look something up before answering how JIG works, and lends Search Docs and Read Doc while it's loaded ([ai/skills/features.md](../ai/skills/features.md#the-jig-docs-skill)).

### The Docs tab

Every editor's sidebar has a **Docs** tab, between the editor's own tabs and Editor Settings ([window/toolbar-and-sidebar.md](window/toolbar-and-sidebar.md)): the editor's document, rendered as the Docs editor renders a page, at its heading. A link to a heading of the page goes there in the tab; a link to another page shows it in a Docs editor, as Show does. **Open in Docs Editor**, kept at the tab's top, shows the page in one at the heading being read. Whether the tab is the one shown is the area's, kept with the layout as Editor Settings' is (`docs`).

### The Help menu

The top bar's **Help**, after Edit, as Blender's ([window/commands.md](window/commands.md#top-bar-menus)):

- **Docs:** the map, in the workspace's Docs editor, else one opened as Preferences › Interface › Open Editors says.
- **Docs for This Editor:** the document of the editor under the pointer, or the one used last while the pointer is over the top bar, as the command palette's area is; there too. Off while no area has been under the pointer.
- **What's New** ([window/commands.md](window/commands.md#whats-new)), where Blender has its Release Notes.
