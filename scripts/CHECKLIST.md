# Conformance check

> Status: **Living.** Run before a task goes to the developer for review, and over a whole branch before it merges into its version. It checks a change against the patterns we've settled, so they don't drift. It points to the guides rather than repeating them: when a pattern is settled, it goes in its guide, and a line here only if it's easy to miss.

## Each task: the diff

Read `git diff` (and new files) with these questions. Fix what's in the task's scope; anything else becomes a note or a task in the plan, not more work in this session.

**Reuse ([rule 11](../CLAUDE.md#non-negotiable-graph-rules), docs/PHILOSOPHY.md#modularity)**
- Did anything new duplicate something that exists? Search for the concept's words before keeping a new component, helper, store or engine function. Two copies of similar logic become one shared one.
- Are the controls the design system's ([src/CLAUDE.md](../src/CLAUDE.md#using-the-design-system)), with a component extended when it didn't fit? No hand-made buttons, inputs, menus, tooltips (no browser `title`) or frames.
- Do the window's shared pieces do the window's jobs: `EditorToolbar` and `EditorSidebar`, `AreaHeader` menus, `DataBlockSelector`, `SearchInput` with `FilterButton` and `matches()`, `VirtualList`, `chooseFile`, `editorArea`, `PopupMenu`?

**Consistency**
- Is an action offered in the same places as its siblings? An action on a thing is in its editor's header menu, its right-click and its sidebar, and in the Resource Manager's if it's a resource (`2310`). Compare with one other editor that has the same kind of thing.
- Same words, icons and order as elsewhere for the same action (Mark as Asset, Delete, Duplicate…)?
- Forms: `compact` in panels and headers, the regular form in an editor's page-wide form?

**Where things live**
- Data logic in an engine module, with the endpoint and the node thin adapters over it, and a node for every new operation ([rule 10](../CLAUDE.md#non-negotiable-graph-rules))? Nothing in the editor that changes data without the engine.
- View state in the area (`space()`), per-area settings through `editorSettings`, view options in `editors.ts` and read with `viewFor`?
- Design tokens, not raw colours, sizes or z-indexes?
- Files that do one job each, in the folder whose guide covers them? A file that grew a second job is split.

**Behaviour**
- Blender checked for anything the docs don't cover, and a departure recorded in its doc's table?
- Undo steps, saving, keys going to the hovered area, data following `changed` ([src/CLAUDE.md](../src/CLAUDE.md#editor-conventions))?
- Docs updated, and the folder's guide too when this settles a pattern the next session should follow?
- Would a user notice it? Then it has an item, with its domain, in What's New's entry for the next build, made with it if there's none yet (`src/lib/app/whats-new/notes.ts`, docs/editors/window/commands.md#whats-new).

Report what was found and fixed in the hand-over, in a line or two.

## Each branch: before merging

The author of a change tends to stop seeing its patterns. Before a branch merges into its version, always and without asking, a reviewer with fresh context (a subagent given only this file, the guides and `git diff <version>...<branch>`, such as `v0.1...housekeeping`) runs the same questions over the whole branch, and also looks across tasks: something solved two ways in two sessions, or a pattern one task settled that an earlier one didn't follow. Findings are fixed on the branch (a commit of their own) or added to the plan, and the developer sees the list before the merge.

Once they're fixed, the branch is tried: a QA and usability pass of what it changed, in the browser against scratch engines (a new user's walk and an edge-case pass), its findings picked and fixed the same way, before the full suites and the merge. A critical fix going to `main` is reviewed the same way, against `main`.

A version merging into `main` has the release check in its phase's *Releasing* instead, since each part was reviewed on its way in: every suite, `npm run perf` and `npm run model-tools -- --release` against the last release's numbers and score ([release/README.md](release/README.md#a-release)).

## Checked by script

Where a rule can be checked mechanically, it's better as a check that fails than a line here. These checks are in `scripts/checks.mjs`, which `npm run check` runs after svelte-check:

- `browser-title`: a `title` attribute on an element in a `.svelte` file. Use the theme's tooltip instead, `data-tooltip` or a component's `tooltip` (`8aef`).
- `spelling`: a spelling that isn't Canadian, American or British, in the editor's or the engine's code, the defaults, the guides or the docs, CSS and other APIs' names masked (root `CLAUDE.md#canadian-english`). A word that is someone else's and gets flagged goes in the check's `FOREIGN` masks; one that is Canadian too, its stem in `ISE` (`promis` for promise, promised and promising).
- `i18n-…`: translation's (docs/architecture/i18n/keys.md#the-check, `scripts/i18n.mjs`): `i18n-literal` a `t()`, `tip()`, `rpt()` or `newName()` whose key isn't written out, `i18n-template` the template out of date with the editor's calls (`npm run i18n:template`; the engine's part is checked by `engine/tests/test_i18n.py`), `i18n-catalogue` a catalogue's key the template hasn't, `i18n-values` a translation whose values aren't its key's, and `i18n-unwrapped` text shown unwrapped in the editor's markup (`TRANSLATED`, all of `src/`).
- `widget-skill`: the Widgets skill's components out of date with the Layout Editor's descriptors (`npm run widget-skill`, docs/ai/skills/features.md#the-widgets-skill).
- `links`: a Markdown link in the docs, the guides, the plan or the notes, or a `docs/…md#heading` in the code, whose document or heading isn't there (`scripts/links.mjs`), and a link or path from a tracked file into the private plan, which a public clone hasn't (a guide may name it in plain text). The plan's own links are checked when it's there. Headings get the anchors GitHub gives them, a reference wrapped onto the next line is read whole, what Git ignores is skipped, and a test may name a document that's only its data.
- `themes`: what a theme sets out of step with the design system's CSS (docs/library/themes.md#what-a-theme-sets, `scripts/themes.mjs`): a role, a semantic colour or a token without its row, or with a JIG Default that isn't the CSS's, a row the CSS hasn't, a Not set pattern that matches nothing, the dark side's three blocks without a colour the light side has, and the engine's table (`engine/jig/themes/keys.json`) with a key, a JIG Default or a palette the doc and the primitives haven't.
- `undo-deletes`: a step named `t('Delete…')` that doesn't set `deletes` (a `name:` of an object without a `deletes` property, or an argument to a step helper such as `edit`, `change` or `updateLayout` with no `true` or `deletes`; `scripts/undo-steps.mjs`), since the delete sound follows the flag and not the step's name (docs/editors/window/tray.md#sounds). It reads the code, so a step with another name (Remove Widget, Cut) is flagged by hand, and a default parameter and `history.together` are left out.
- `stale-assignment`: an assignment to a property whose value is used, as an arrow's body (`() => (a.b = c)`) or in an expression (`(a.b ??= {}).c`), which can give back the plain value rather than the state's proxy, so writes to it are lost and Svelte warns `assignment_value_stale` (`scripts/stale-assignments.mjs`, H57). The check compiles each component and rune module as Vite does in development and names each assignment Svelte wraps to warn, so it finds what Svelte would warn about and no more: not an assignment through `this`, in an arrow passed straight to a component, or of a plain number or text. Put it in a statement of its own.

- `length`, a warning that doesn't fail the run: a code file, a paragraph, a table entry or a doc section the branch made longer than its limit, and a commit subject past 90 characters (aimed at about 72) (root `CLAUDE.md#length`, `scripts/lengths.mjs`); renames are followed, moved lines aren't counted, and the data tables it names and the finished rows of phases 1 to 5, kept as written, are skipped. `node scripts/lengths.mjs` lists everything past the limits.

Candidates: `toLowerCase().includes` for searching, a raw hex colour outside the tokens.
