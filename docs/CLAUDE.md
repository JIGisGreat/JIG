# Writing the docs

The pages of `docs/` are one set. They're the source of truth for how JIG works, what the Docs editor and every editor's Docs tab show, what the JIG Docs skill gives agents, and the docs site (docs/editors/docs.md). So a page is written for someone meeting JIG for the first time and for an agent building a workflow alike: plain enough to follow, exact enough to act on. This guide isn't a page: the doc set and the site leave out every `CLAUDE.md`.

[`README.md`](README.md) is the map and its conventions (status lines, one subject in one place, references from code). This guide adds how a page is shaped, split and moved.

## A page or a folder

- **A page is one topic,** about 1,500 to 3,000 words, short enough to read whole. A topic that's shorter stays shorter; never pad one to reach the range. `node scripts/lengths.mjs` lists pages past 3,000 words (tables aside), and `npm run check` warns about one the branch made longer.
- **A long page becomes a folder** named as the page was, with a short overview, its `README.md`, and a page per topic beside it: `editors/window.md` became `editors/window/README.md`, `workspaces.md`, `area-header.md` and the rest. Split by what a reader looks for, not by the old headings' order; a page can gather sections from several places of the old one.
- **The overview** (`README.md`) says in plain words what the subject is, in a few short paragraphs, then lists its pages, each with a line saying what's on it, in the order a newcomer would read them. It holds no section of its own that a topic page could. A folder's path names its overview (Read Doc's `editors/window`, `docs/editors/window/`), and the Docs editor shows its pages under it.
- **A topic page** starts with its title (`# Area header`), its status line, and a short paragraph saying what the page covers. Then its sections. Its file is named for its topic in lower case with hyphens (`area-header.md`, `saving-and-undo.md`).
- **Departures and open questions.** In a folder, every *Departures from …* table and the open questions go together on a page of their own, `departures.md` ("Departures and open questions"), last in the overview's list: they're read together, and a design decision is found in one place. The pages that depart link to their table. A folder whose departures and questions come to a few hundred words puts them at the end of its overview instead.
- **Nesting.** A folder's page can become a folder too, with its own `README.md`; it comes under the folder's overview. Keep it to that.

## What each page keeps

- **A status line** under its title, saying what's built in words, never task or note IDs: `> Status: Implemented.`, or `> Status: Implemented: saving, updating and adding; Planned: sharing.`, with **Planned** sections headed so (README.md#status). Code paths that say where it's built may follow.
- **Every fact.** The pages are the source of truth, so a split or a rewording that loses a detail is a bug: a setting, a default, a number, a key, a menu item, a file, a reason. Before handing in a split, check every bold term, backticked name, key and number of the old page is in the new ones.
- **Links, both ways.** A section that moves keeps its heading's words where it can, so its anchor stays. Links between the pages of a folder are relative, as a page beside it is named (`saving-and-undo.md#undo`); a link to a page's top has no anchor.

## Wording

- **Plain and short.** Short sentences, one idea each. Say what happens, then why. Lead a list item with its bold name. Use lists and tables where a paragraph would hold several things side by side, and define a term the first time a page uses it.
- **Present tense** for what exists; a Planned section says what will.
- **Canadian English,** as everywhere (CLAUDE.md#canadian-english): colour, behaviour, centre, catalogue; organize, summarize.
- **Reference programs** (Blender, Miro, Todoist…) may be named in the design docs, to say what's followed and where it departs; not in the window's own words (tooltips, What's New).
- **No task or note IDs** in a page's text (E91, `c858`, F53a): they point into the private plan, which a reader of the docs hasn't. The commit keeps them. Decisions are named by their number in [DECISIONS.md](DECISIONS.md), and review answers by theirs (review Q26).

## The map

The map ([README.md](README.md)) lists every page, so a page it leaves out shows in the Docs editor's first group. A folder is listed as its overview's row, the link's words the folder's path (`editors/window/`), then a row for each of its pages straight after it, in the overview's order, each with what it covers and its status. The engine reads which overview each page comes under from its folder (`doc_set.overview`), so the Docs editor's contents show a folder's pages under its overview, folded with it, and its browser names them after it ("The window › Area header").

## Move maps

A page split or moved leaves references to it everywhere: code comments, `doc:` keys, the guides, other pages' links, tests, the skills. A **move map** says where each of its headings went, and `node scripts/doc-moves.mjs` rewrites them all.

- **One JSON file per page** in `scripts/doc-moves/`, named for it (`editors-window.json`). It maps the page itself and every one of its headings' anchors, as GitHub makes them (`scripts/links.mjs`' `headingAnchors`), to the new page, and the heading there when it isn't the page's top:

  ```json
  {
  	"docs/<page>.md": "docs/<page>/README.md",
  	"docs/<page>.md#<heading>": "docs/<page>/<topic>.md#<heading>",
  	"docs/<page>.md#<topic>": "docs/<page>/<topic>.md"
  }
  ```
- **Writing one** touches no code and no other page: write the new pages beside the old one, then the map. `node scripts/doc-moves.mjs --check` checks every map without writing: each old heading mapped, nothing named that the old page hasn't, each target page and heading there, no target that's itself moved, and every reference anywhere one the map has.
- **Applying them:** `node scripts/doc-moves.mjs` rewrites every reference in every file Git tracks or would, and in the plan when it's there: paths from the repository's root (`docs/…md#…`), relative Markdown links (and their words, where they named the old path), and `doc:` keys, their short form too (`doc:editors/window#undo`). Other short names (Read Doc's `editors/window` in a test) aren't found: grep for them. Then it deletes the old pages. It writes nothing if anything is wrong, and says what.
- **Afterwards,** run `npm run lint:engine` and re-wrap the comments a longer path pushed past 100 characters, run the tests that read the moved pages (`engine/tests/test_docs.py`, `test_show.py`, `e2e/docs.spec.ts`), reword what the rewrite left reading oddly (an example that showed an anchor now points at a page's top), and delete the map in the same commit: the commit is the record. A map whose old page is gone, on disk and in HEAD, is passed over, so running the script again is safe.
