# Running and rendering

> Status: Implemented (`engine/jig/rendering/`, `operations/layout_filling.py`).

A widget's data sources run where it's shown, each copy with its own values. A layout of fixed-size pages is rendered to a PDF or pictures by headless Chromium. This page covers both: scopes and runs, keeping passwords out of the record, Render Layout, the print page, and how a layout is filled before it's drawn.

## Running

**Scopes.** What a widget shows somewhere is kept per **scope** for the session, not saved:

- each placement on a dashboard is a scope;
- each [Widget area](the-editor.md#a-widget-area) is another, and the Layout Editor's canvas another;
- a [widget inside it](interface-and-bindings.md#a-widget-in-a-widget) has a scope inside its own, and a [Repeat](interface-and-bindings.md#one-for-each-item) one for each item;
- a widget in a chat's message has a scope per message and widget, its runs going through the chat ([chat/widgets.md](../chat/widgets.md)), an agent's only as [it could](../chat/widgets.md#what-a-widget-runs).

A scope holds its controls' values and its data sources' last runs. So every area showing the same dashboard shows the same values and runs a source once, and trying a widget in the editor doesn't change what a dashboard shows.

**Where runs go.** A placed widget's runs go through its placement (`POST /api/dashboards/{id}/placements/{placement}/run` with the `source`), so the queue and the log name the dashboard. The canvas's and a Widget area's go through the layout (`POST /api/layouts/{id}/sources/{source}/run`).

**While it runs.** While any of its sources runs, a widget is dimmed, with a spinner in its middle, wherever it's shown.

**When sources run:**

- A source runs by itself when the widget is shown, and on its timer while it's shown.
- Changing a source (when it runs, its timer, its workflow) doesn't run it, in the canvas or anywhere the widget is shown. As in the node editor, running is the user's to ask for, with Refresh or the source's Run. The new update mode takes effect the next time the widget is shown (a timer's next tick comes one interval later).
- Pressing a control runs its sources in its own scope only, never another copy of the widget.

**A password stays out of the record.** A data source input bound to a Password control is sent as `secret`. Its value is shown as `•••` wherever it turns up in the run's activity records and the log: the Group Input's, every node's it reaches, the results, the run's own inputs, and whatever is logged while its nodes run, such as the line an operation a node calls writes (Create Task's, say).

- The engine finds those inputs from the saved widget too, so an unsaved one is the only one it takes the editor's word for.
- The workflow and the widget still get the value; only what's recorded hides it.
- A password shorter than four characters isn't hidden: it would turn up by chance in the rest of the text, and is too short to keep anything from anyone.

## Rendering

**Render Layout** draws a layout of [fixed-size pages](pages.md#fixed-size-pages) to a PDF, or a PNG of each page (`POST /api/layouts/{id}/render`). It draws a Layout's [pages](pages.md#pages) in order, each over its Document Template, or another type's components as one page. It draws them as the Layout Editor does: its components, in [its theme](pages.md#its-theme) and side, at the page's size.

- **Its Parameters** are given by id or name, one not given taking its default.
- **Its data sources** run before it's drawn, once for each item of **Items** for a mail merge ([Filling](#filling)). Items needn't be linked: unlinked, or an empty list, the pages are drawn once.
- **From the Layout Editor:** its Layout menu's **Render…** (and the right-click of a layout of fixed-size pages in its browser) asks where to write it, a `.pdf` or a `.png`, and renders the layout as saved, its parameters at their defaults, a picture at Scale 2. A toast says where it went, and what from the web it left out.
- **A PDF's pages** are the layout's page size, backgrounds printed.
- **A picture** is drawn at a **Scale** (2 at first, as a screen's pixel ratio, from 0.25 to 4). Pictures of several pages are named for the file and numbered (`slides 1.png`). A page's picture has 400 million pixels at most (the largest page, 20,000 by 20,000, at Scale 1): past that, the render is refused, saying to lower Scale.
- **The file's ending.** The format replaces a `.pdf` or `.png` that File ends in (`layout.pdf` as PNG is `layout.png`), and is added to anything else (`report.v2` is `report.v2.pdf`), as Save Image's does.
- **A widget**, which has no page, isn't rendered.

### Chromium

**Chromium draws it.** It's Chrome Headless Shell from Chrome for Testing (156), the build Playwright runs.

- **Installed** from Preferences › System › Runtimes, or by Install Runtime, as llama.cpp is ([ai/models/runtime.md](../../ai/models/runtime.md#installed-from-preferences)), into `runtimes/chromium/` in the data folder. It's a zip of 104 to 126 MB, pinned and checked against its SHA-256.
- `JIG_CHROMIUM` names a Chrome or Chromium of the machine's own instead.
- **Driven** by the engine itself over the DevTools protocol (`engine/jig/rendering/`). So it needs no Node.js, which Playwright for Python would have brought (140 MB).

**Kept open.** It's started headless as a helper, stopped with the engine, kept open between renders, and stopped after a minute idle.

- It draws up to four at once, each in a private window (a browser context) that no other render has while it draws. The window is kept for the next render, so the editor's files it loaded are already in its cache.
- It runs without Chromium's sandbox, which a container rarely allows, as Playwright runs it. The pages it opens are JIG's own.

### The print page

**The print page** (`/print`, `src/routes/print/`) is the editor's own. It:

1. asks `GET /api/print` what to draw: the layout, its parameters' values, and each Document Template's;
2. draws each page (`PrintPage.svelte`): its Background, its template's components, each of its own at its place, later ones over earlier, and those without a place in a column inside its Padding, under them;
3. waits for its fonts (the [fonts added to JIG](../../library/fonts.md#where-theyre-used) among them), its pictures and its charts, drawn still (`chart-drawing.ts`, five seconds at most);
4. says on `<html>` when it's done (`data-print`), so the engine prints it.

It's opened on the engine's own address, or the dev server's while developing (`JIG_DEV_EDITOR`). **Nothing from the web is fetched**, whatever Preferences › Interface › Pictures from the Web allows: a picture (an Image's, a Thumbnail's, an Avatar's, one in Markdown or a chart), a Video, an Audio player or a Map from the web is drawn as an empty frame its size, never a *Show picture from …* button (an Avatar's frame in place of its initial), and its address goes into Render Layout's **Skipped** (`skipped` in the endpoint's answer), so a workflow can say what was left out.

A Map is named in Skipped as `Map (www.openstreetmap.org)`, its tile server in brackets, since no one address is its. A Background's picture from the web, which isn't drawn anywhere ([layout.md](layout.md#background)), is drawn as nothing here too, and named in Skipped. The print page leaves them in `window.jigSkipped` for the engine to read.

The browser is held to that too: the engine holds every request the page makes (DevTools' `Fetch`) and fails each one that isn't to the page's own origin, the engine's or the dev server's, so nothing else on it (an icon set, say) reaches the web either (`rendering/browser.py`).

**Its pass.** The print page is let in by a one-time pass, not a session: 32 random bytes, kept only as their hash, in memory, with the job it was made for. It's set as the session cookie of the render's private window, so it's sent nowhere else. It ends with its render, after ten minutes at most ([architecture/sign-in/sessions.md](../../architecture/sign-in/sessions.md#sessions)). It reads only what a page draws (`PRINTS` in `account/gate.py`), so a script on the page could read no more:

- **What it reads** (`GET` alone): its job (`/api/print`), the layouts, the themes and the fonts with their files, a picture by its reference (`/api/images/<id>`), a picture's file (`/api/files/raw`), and a site's published picture by its name (`/api/site-assets/<name>`, what [a list of posts](../../library/sites/posts.md#what-spans-pages) gives).
- **A file** is held as a run's is: never the config folder, the logs, the key file, nor JIG's data and cache beyond the pictures runs made and image resources ([architecture/sign-in/account.md](../../architecture/sign-in/account.md#operations)).
- **Anything else** is `403`: the account, the variables (a secret's value hidden besides), approvals, terminals, every change. `/api/health` gives it no folders.

The print page draws [Make PDF's charts](../../graph/charts.md#in-a-pdf) too, as SVG for Typst to place, asked for by a pass of their own.

**At scale:** a page of five components takes about 0.2 s from the built editor, most of it the page loading, and 0.5 s from the dev server: a hundred renders in 21 s as PDFs and 23 s as pictures. A layout of many pages, and a mail merge, draw their pages in one load: 200 copies of two pages made a 400-page PDF in 2.9 s from the dev server, and the 400 runs of two data sources for them took 0.3 s.

### Filling

A layout is filled as it's rendered, as the Layout Editor fills it when it's shown (`operations/layout_filling.py`).

- **Which sources run:** those that run on load or on a timer run first, through the queue, named for the layout as the canvas's runs are, and the print page draws what they gave. One run by hand isn't run, as nothing on a page presses it.
- **Their inputs:** an input takes what its binding gives: a value, a parameter's, a control's Value as it starts, or another source's output, so that source runs first (a loop runs with what's there). A widget's parameter may take a source's menu options too, which need no run.
- **Templates:** a Document Template's sources run too, with its values.
- **Failures:** one that fails fails the render, saying which.
- **In a workflow,** Render Layout lends its turn meanwhile, as Run Workflow does.

**Widgets inside it.** The widgets inside its Widget and Repeat components run theirs too, however deep, a level at a time. Each is given its parameters by what holds it, and a Repeat's once for each item. There are 200 runs at most for a copy: past them, a widget is drawn without running its own, as the log says.

**A mail merge:** Render Layout's **Items** is a list, and the pages are drawn once for each item, one after another, into the one file (or its pictures, numbered on).

- Each item sets the parameters it names, as a [Repeat's](interface-and-bindings.md#one-for-each-item) does: an object's fields by id or name, case, spaces, `_` and `-` aside; anything else its first parameter. Items go over Parameters, which every copy shares.
- Each copy's sources run with its own values, its pages are numbered by themselves (`{page}` of `{pages}`), and its Document Templates are given its values.
- A render makes 1,000 copies at most.
