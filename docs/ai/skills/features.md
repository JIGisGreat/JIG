# Skills for JIG's own features

> Status: Implemented (`engine/jig/defaults/skills/`).

These skills ship with JIG, in *Utilities*, and teach a model to use JIG's own features: widgets in a chat, JIG's docs, Layouts, themes, sites and building workflows.

## The Widgets skill

Shipped with JIG (`engine/jig/defaults/skills/widgets/`), in *Utilities*: it teaches a model to show a widget in a chat ([editors/chat/widgets.md](../../editors/chat/widgets.md)), a form to answer or a display, and lends Show Widget in Chat while it's loaded. JIG's Assistant has it, and any agent can be given it.

- **What it teaches:** the layout document as Show Widget in Chat takes it ([editors/layout-editor/layout-document.md](../../editors/layout-editor/layout-document.md)), bindings, the outputs and events that send the user's answer and how the answer reads, data sources and what they may run, and two examples, a form and a display, which an engine test shows in a chat as they are.
- **Its components** are the Layout Editor's: the part of its `SKILL.md` between the markers is made from the component descriptors ([editors/layout-editor/layout-document.md](../../editors/layout-editor/layout-document.md#component-descriptors)) by `npm run widget-skill` (`scripts/widget-skill.mjs`, which makes [the Layouts skill's](#the-layouts-skill) too), each component's type, what it is, its value and events, and its properties with their types, choices and defaults, then the Layout properties every component shares, once. `npm run check` says when it's out of date, as it does translation's template. All of it is about 7,500 tokens, read only when the skill is loaded.

## The JIG Docs skill

Shipped with JIG (`engine/jig/defaults/skills/jig-docs/`), in *Utilities*: it has a model look up how JIG works in JIG's own docs ([editors/docs.md](../../editors/docs.md)) rather than answer from what it learned in training, which knows nothing of JIG or knows it wrongly, and lends Search Docs and Read Doc while it's loaded. JIG's Assistant has it, and any agent can be given it.

- **When:** its description asks for it whenever the user asks how to do something in JIG, what a node, editor, menu, shortcut or setting does or where it is, and before building something the model isn't sure how to make. Its instructions add before naming anything of JIG's it hasn't read in the chat, and not for what isn't about JIG.
- **How:** Search Docs in the docs' own words, Read Doc when what was found stops short, following its links, and the map when nothing fits; two or three calls, then stop. Read Doc is lent with Subsections off, so it reads one section at a time, never a whole page, with the page's headings to choose the next: a long page whole ran a small model out of steps.
- **Answering:** from what was read, with JIG's names for things, saying the page and heading so the user can read more (Help › Docs), what a page calls Planned as not built yet, and a guess as a guess when the docs don't cover it.

`npm run model-tools` asks it two questions a model can't answer from training ([scripts/model-tools](../../../scripts/model-tools/README.md)).

## The Layouts skill

Shipped with JIG (`engine/jig/defaults/skills/layouts/`), in *Utilities*: it teaches a model to make, fill, change and render Layouts of fixed-size pages ([editors/layout-editor/pages.md](../../editors/layout-editor/pages.md#pages)), slides, posters and certificates, and lends List Layouts, Get Layout, Create Layout, Update Layout, Render Layout, List Themes and Load Image while it's loaded. It's a skill of its own, not the Documents skill's: a document of flowing text is Make PDF's, and a Layout's pages are placed. JIG's Assistant has it, and any agent can be given it.

- **When:** its description asks for it whenever the user wants a deck, slides, a poster, a flyer, certificates or letters filled from a list, or one of their layouts filled, rendered or changed.
- **Making:** Create Layout at a page size (slides 1280 by 720, A4, Letter), then Update Layout's Pages, every page whole, each component placed by its box, ids unique across the pages, text in pixels by the page's size, the theme's colours by name, and a Document Template for what pages share; then Render Layout, and Chromium installed from Preferences if it isn't.
- **Filling and changing:** Get Layout for its parameters, Render Layout's Parameters or Items (a mail merge, the list asked for rather than made up); a change sends every page and component back, since what's left out is deleted.
- **Its theme:** Update Layout's Theme and Side, a theme from List Themes and its light or dark side ([editors/layout-editor/pages.md](../../editors/layout-editor/pages.md#its-theme)), colours named rather than hex so the dark side reads; a new theme is the Themes skill's.
- **Looking:** a model that sees renders PNGs and looks at them with Load Image before it's done.
- **Its components** are those a page is mostly made of (Text, Shape, Image, Chart, Table and the rest, about 2,500 tokens), made from the descriptors with the Widgets skill's by `npm run widget-skill`, with only the Layout properties of how one looks, since a box is its size and place. Its example, a Document Template and two slides, is checked by an engine test against them.

`npm run model-tools` asks it for three slides as a PDF, a speaker's note on one, and certificates from a template for three people.

## The Themes skill

Shipped with JIG (`engine/jig/defaults/skills/themes/`), in *Utilities*: it teaches a model to make and change [themes](../../library/themes.md), a whole look for the window or a Layout, and lends List Themes, Get Theme, Create Theme, Update Theme and List Fonts while it's loaded. It's a skill of its own, not the Layouts skill's, since a theme for the window needs no layout tools; the Layouts skill lends List Themes to give a layout one. JIG's Assistant has it, and any agent can be given it.

- **When:** its description asks for it whenever the user wants a theme, a colour scheme or a look, or a change to one of theirs.
- **Making:** Create Theme, From a built-in theme to start near one, then Update Theme's Changes by section; palettes first, single colours only where palettes can't, each set on both sides; then where it's used, picked by the user in Preferences › Themes, since the window's theme is view state with no node.
- **What it names:** every palette, colour, token and kind of control with its parts, an engine test holding them to `keys.json`, so a key a model guesses at is one JIG knows; text kept readable on its ground, a light primary given dark text.
- **Changing:** Get Theme first and only the keys that change; a built-in theme is copied, never changed.

`npm run model-tools` asks it for a theme from a description, a copy of Slate changed, and, with the Layouts skill, two slides in Warm's dark side.

## The Sites skill

Shipped with JIG (`engine/jig/defaults/skills/sites/`), in *Utilities*: it teaches a model to run a [site](../../library/sites/README.md), a blog above all, and lends the site nodes (List and Get Site, Create and Update Site, List, Publish, Schedule, Unpublish and Move Post, New Page, Set Page's Site, Set Page's Parent, New Translation and Set Translation, Publish, Unpublish and Move Page, Set Visibility and Publish Again), Get, Create and Update Record for a post's fields, and List Layouts, while it's loaded. It says a Page is drawn in a web template, its own or the site's Page Template, its components in the template's slots, that a Page belongs to one site, a draft there until it's published, the site's post address, subpages with their Breadcrumbs, and translations, and leaves making a template to the Layouts skill, which teaches a Web Template's Slots. JIG's Assistant has it, and any agent can be given it.

- **Sharing:** what a page's head says, and the site's description, icon and share picture, which need its address to be whole.
- **Starting:** a new site is given Create Site's Starter `simple` unless the user builds its templates, so it publishes at once ([library/sites/a-site.md](../../library/sites/a-site.md#starters)); the Layouts skill says what the Simple Site's templates hold, to change them rather than make new ones.
- **When:** its description asks for it whenever the user wants a blog post, a website or a page the public can read, or a change to one, even without saying "site".
- **Posts:** a record in the site's posts table, written with the record tools and the fields JIG reads, never its status; published, scheduled with a time zone, unpublished or moved by the site's tools; a change to a published one published again, and said.
- **Pages, visibility and looks:** a Page made in the Layout Editor published at an address, what a reader can't use named; public or unlisted, and nothing private, so what's to be kept isn't published; Publish Again after a theme or template changed.
- **What it says:** the address and web address, or that the site has none yet and where the user sets it.

An engine test has a chat write a post and publish it with it.

## The Building Workflows skill

Shipped with JIG (`engine/jig/defaults/skills/building-workflows/`), in *Utilities*: it teaches a model to make and change workflows by writing their documents whole ([building-workflows.md](../building-workflows.md)), and lends List Workflows, Get Workflow, Find Node Types, Describe Node Type, Check Workflow and Save Workflow, with Search Docs and Read Doc (a section at a time, as the JIG Docs skill lends it) while it's loaded. JIG's Assistant has it, and any agent can be given it.

- **When:** its description asks for it whenever the user wants a workflow, steps for JIG to run, or a change to a saved one, even without saying "workflow".
- **Steps:** every node type found, never guessed, and described for its sockets' ids; the document written short, leaving out what Save Workflow fills in; checked until OK; saved; and the user told how to open and run it, never that it works when it hasn't run.
- **The document:** one group, its interface, nodes and links; exactly one Group Output, Group Input for parameters; one link per input but a multi-input; side effects linked toward the Group Output so they run; item lists and properties. Three worked examples (a parameter, a model and a saved file, a For Each zone) are checked, saved and, where no model is needed, run by an engine test as written.
- **Changing one:** read with Get Workflow, only what was asked changed, ids and positions kept, new nodes left to be placed; a locked workflow or one open with unsaved changes left for the user. A saved workflow is used inside another by its link key, not copied.

`npm run model-tools` asks it to make a workflow from a description and to change one the run saves.
